"""Guardado de negocios. Cada negocio es un archivo JSON llamado <ID>.json.

- LocalStorage: carpeta en disco (para pruebas y desarrollo).
- DriveStorage: carpeta de Google Drive, usando una cuenta de servicio.
  Requiere la carpeta compartida con el correo de la cuenta de servicio como editora.
"""
import io
import json
import os
import re
import secrets
from datetime import datetime, timezone

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # sin 0, O, 1, I para evitar confusiones
ID_RE = re.compile(r"^KOL-[A-Z0-9]{6}$")


def new_id() -> str:
    return "KOL-" + "".join(secrets.choice(ALPHABET) for _ in range(6))


def normalize_id(text: str) -> str:
    t = (text or "").strip().upper().replace(" ", "")
    if t and not t.startswith("KOL-") and len(t) == 6:
        t = "KOL-" + t
    return t


def valid_id(text: str) -> bool:
    return bool(ID_RE.match(normalize_id(text)))


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def empty_business(bid: str) -> dict:
    return {"id": bid, "created": now(), "updated": now(), "answers": {},
            "brand": {"colors": [], "logo_b64": None, "logo_name": None}}


class LocalStorage:
    def __init__(self, folder: str = "data"):
        self.folder = folder
        os.makedirs(folder, exist_ok=True)

    def _path(self, bid):
        return os.path.join(self.folder, f"{bid}.json")

    def exists(self, bid) -> bool:
        return os.path.exists(self._path(bid))

    def load(self, bid):
        if not self.exists(bid):
            return None
        with open(self._path(bid), encoding="utf-8") as f:
            return json.load(f)

    def save(self, biz: dict) -> None:
        biz["updated"] = now()
        tmp = self._path(biz["id"]) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(biz, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self._path(biz["id"]))

    def list_all(self) -> list:
        out = []
        for name in sorted(os.listdir(self.folder)):
            if name.endswith(".json"):
                b = self.load(name[:-5])
                if b:
                    out.append({"id": b["id"], "nombre": b.get("answers", {}).get("nombre_negocio", ""), "updated": b.get("updated", "")})
        return out


class DriveStorage:
    """Guarda los JSON en una carpeta de Drive. Sin probar contra Drive real todavía."""

    def __init__(self, folder_id: str, service_account_info: dict):
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        creds = service_account.Credentials.from_service_account_info(
            service_account_info, scopes=["https://www.googleapis.com/auth/drive"])
        self.svc = build("drive", "v3", credentials=creds, cache_discovery=False)
        self.folder_id = folder_id

    def _find(self, bid):
        q = f"name = '{bid}.json' and '{self.folder_id}' in parents and trashed = false"
        r = self.svc.files().list(q=q, fields="files(id)", pageSize=1, supportsAllDrives=True,
                                  includeItemsFromAllDrives=True).execute()
        files = r.get("files", [])
        return files[0]["id"] if files else None

    def exists(self, bid) -> bool:
        return self._find(bid) is not None

    def load(self, bid):
        from googleapiclient.http import MediaIoBaseDownload
        fid = self._find(bid)
        if not fid:
            return None
        buf = io.BytesIO()
        dl = MediaIoBaseDownload(buf, self.svc.files().get_media(fileId=fid, supportsAllDrives=True))
        done = False
        while not done:
            _, done = dl.next_chunk()
        return json.loads(buf.getvalue().decode("utf-8"))

    def save(self, biz: dict) -> None:
        from googleapiclient.http import MediaIoBaseUpload
        biz["updated"] = now()
        data = json.dumps(biz, ensure_ascii=False, indent=2).encode("utf-8")
        media = MediaIoBaseUpload(io.BytesIO(data), mimetype="application/json", resumable=False)
        fid = self._find(biz["id"])
        if fid:
            self.svc.files().update(fileId=fid, media_body=media, supportsAllDrives=True).execute()
        else:
            meta = {"name": f"{biz['id']}.json", "parents": [self.folder_id]}
            self.svc.files().create(body=meta, media_body=media, fields="id", supportsAllDrives=True).execute()

    def list_all(self) -> list:
        q = f"'{self.folder_id}' in parents and trashed = false and name contains '.json'"
        r = self.svc.files().list(q=q, fields="files(name,modifiedTime)", pageSize=200, supportsAllDrives=True,
                                  includeItemsFromAllDrives=True).execute()
        return [{"id": f["name"][:-5], "nombre": "", "updated": f.get("modifiedTime", "")} for f in r.get("files", [])]


def get_storage(secrets_like=None, local_folder="data"):
    """Elige Drive si hay credenciales configuradas; si no, guarda en disco."""
    s = secrets_like or {}
    info = s.get("GOOGLE_SERVICE_ACCOUNT") or os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    folder = s.get("DRIVE_FOLDER_ID") or os.environ.get("DRIVE_FOLDER_ID")
    if info and folder:
        if isinstance(info, str):
            info = json.loads(info)
        return DriveStorage(folder, dict(info))
    return LocalStorage(local_folder)
