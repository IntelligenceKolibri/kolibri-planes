"""Respaldo manual: descargar y restaurar negocios como archivos .json o .zip.

Cada negocio se respalda con el mismo formato con que se guarda (ver storage.py).
Sirve para no perder datos si el guardado en Drive aún no está conectado.
"""
import io
import json
import zipfile

from .storage import normalize_id, valid_id

MAX_BYTES = 8 * 1024 * 1024  # tope de un archivo de respaldo (incluye el logotipo en base64)


class BackupError(ValueError):
    """El archivo de respaldo no se puede usar."""


def business_to_bytes(biz: dict) -> bytes:
    return json.dumps(biz, ensure_ascii=False, indent=2).encode("utf-8")


def all_to_zip(businesses: list) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for biz in businesses:
            z.writestr(f"{biz['id']}.json", business_to_bytes(biz))
    return buf.getvalue()


def parse_business(data: bytes) -> dict:
    """Lee un .json de respaldo y lo valida. Devuelve el negocio listo para guardar."""
    if len(data) > MAX_BYTES:
        raise BackupError("El archivo es demasiado grande.")
    try:
        biz = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise BackupError("El archivo no es un respaldo válido (no se puede leer).")
    if not isinstance(biz, dict):
        raise BackupError("El archivo no es un respaldo de Kolibri.")
    bid = normalize_id(str(biz.get("id", "")))
    if not valid_id(bid):
        raise BackupError("El respaldo no trae un ID de negocio válido.")
    answers = biz.get("answers", {})
    if not isinstance(answers, dict):
        raise BackupError("Las respuestas del respaldo no tienen el formato correcto.")
    brand = biz.get("brand") or {}
    if not isinstance(brand, dict):
        raise BackupError("La marca del respaldo no tiene el formato correcto.")
    colors = brand.get("colors") or []
    if not isinstance(colors, list) or not all(isinstance(c, str) for c in colors):
        raise BackupError("Los colores del respaldo no tienen el formato correcto.")
    biz["id"] = bid
    biz["answers"] = answers
    biz["brand"] = {"colors": colors, "logo_b64": brand.get("logo_b64"), "logo_name": brand.get("logo_name")}
    return biz


def parse_zip(data: bytes) -> list:
    """Lee un .zip con varios respaldos. Devuelve la lista de negocios válidos; ignora lo que no sirve."""
    if len(data) > MAX_BYTES * 4:
        raise BackupError("El archivo es demasiado grande.")
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise BackupError("El archivo no es un .zip válido.")
    out = []
    for info in z.infolist():
        if not info.filename.lower().endswith(".json") or info.file_size > MAX_BYTES:
            continue
        try:
            out.append(parse_business(z.read(info)))
        except BackupError:
            continue
    if not out:
        raise BackupError("El .zip no trae respaldos válidos.")
    return out


def restore_into(current: dict, backup: dict) -> dict:
    """Pone el contenido de un respaldo dentro del negocio abierto, conservando su ID."""
    merged = dict(current)
    merged["answers"] = backup["answers"]
    merged["brand"] = backup["brand"]
    merged["created"] = current.get("created") or backup.get("created")
    return merged
