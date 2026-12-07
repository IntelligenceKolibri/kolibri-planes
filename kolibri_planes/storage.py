"""Guardado de negocios. Cada negocio es un archivo JSON llamado <ID>.json.

- LocalStorage: carpeta en disco (para pruebas y desarrollo).
- DriveStorage: carpeta de Google Drive, con tu cuenta de Google (OAuth) o una cuenta de servicio.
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


FOLDER_NAME = "Kolibri Planes - Negocios"
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive.file"


class DriveStorage:
    """Guarda los JSON en una carpeta de Drive. Sin probar contra Drive real todavía.

    Dos formas de autenticarse:
    - OAuth con tu propia cuenta (recomendada): los archivos son tuyos y usan tu espacio.
      Con el permiso drive.file la app solo ve lo que ella misma crea.
    - Cuenta de servicio: solo funciona con unidades compartidas (Workspace); en un Drive personal
      Google rechaza crear archivos porque la cuenta de servicio no tiene espacio propio.
    """

    def __init__(self, creds, folder_id=None):
        import threading
        self._creds = creds
        self._ids = {}  # id de archivo por negocio: ahorra una consulta en cada guardado
        self._local = threading.local()  # el cliente HTTP de Google no es seguro entre hilos; uno por hilo
        self.folder_id = folder_id or self._ensure_folder()

    @property
    def svc(self):
        if getattr(self._local, "svc", None) is None:
            from googleapiclient.discovery import build
            self._local.svc = build("drive", "v3", credentials=self._creds, cache_discovery=False)
        return self._local.svc

    @classmethod
    def from_oauth(cls, info: dict, folder_id=None):
        from google.oauth2.credentials import Credentials
        info = {k: str(v).strip().strip('"').strip() for k, v in info.items()}
        creds = Credentials(None, refresh_token=info["refresh_token"], client_id=info["client_id"],
                            client_secret=info["client_secret"], token_uri="https://oauth2.googleapis.com/token",
                            scopes=[DRIVE_SCOPE])
        return cls(creds, folder_id)

    @classmethod
    def from_service_account(cls, info: dict, folder_id):
        from google.oauth2 import service_account
        creds = service_account.Credentials.from_service_account_info(
            info, scopes=["https://www.googleapis.com/auth/drive"])
        return cls(creds, folder_id)

    def _ensure_folder(self) -> str:
        q = (f"name = '{FOLDER_NAME}' and mimeType = 'application/vnd.google-apps.folder' "
             "and trashed = false")
        r = self.svc.files().list(q=q, fields="files(id)", pageSize=1).execute(num_retries=3)
        files = r.get("files", [])
        if files:
            return files[0]["id"]
        meta = {"name": FOLDER_NAME, "mimeType": "application/vnd.google-apps.folder"}
        return self.svc.files().create(body=meta, fields="id").execute(num_retries=3)["id"]

    def _find(self, bid):
        if bid in self._ids:
            return self._ids[bid]
        q = f"name = '{bid}.json' and '{self.folder_id}' in parents and trashed = false"
        r = self.svc.files().list(q=q, fields="files(id)", pageSize=1, supportsAllDrives=True,
                                  includeItemsFromAllDrives=True).execute(num_retries=3)
        files = r.get("files", [])
        if files:
            self._ids[bid] = files[0]["id"]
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
            self.svc.files().update(fileId=fid, media_body=media, supportsAllDrives=True).execute(num_retries=3)
        else:
            meta = {"name": f"{biz['id']}.json", "parents": [self.folder_id]}
            self._ids[biz["id"]] = self.svc.files().create(
                body=meta, media_body=media, fields="id", supportsAllDrives=True).execute(num_retries=3)["id"]

    def list_all(self) -> list:
        q = f"'{self.folder_id}' in parents and trashed = false and name contains '.json'"
        r = self.svc.files().list(q=q, fields="files(name,modifiedTime)", pageSize=200, supportsAllDrives=True,
                                  includeItemsFromAllDrives=True).execute(num_retries=3)
        return [{"id": f["name"][:-5], "nombre": "", "updated": f.get("modifiedTime", "")} for f in r.get("files", [])]


def _as_dict(x):
    if isinstance(x, str):
        return json.loads(x)
    return dict(x)


def get_storage(secrets_like=None, local_folder="data"):
    """Elige Drive (OAuth o cuenta de servicio) si hay credenciales; si no, guarda en disco."""
    s = secrets_like or {}
    folder = s.get("DRIVE_FOLDER_ID") or os.environ.get("DRIVE_FOLDER_ID")
    oauth = s.get("GOOGLE_OAUTH")
    if oauth:
        return DriveStorage.from_oauth(_as_dict(oauth), folder)
    info = s.get("GOOGLE_SERVICE_ACCOUNT") or os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if info and folder:
        return DriveStorage.from_service_account(_as_dict(info), folder)
    return LocalStorage(local_folder)
