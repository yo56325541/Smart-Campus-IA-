"""Enregistrement des fichiers déposés (SA-42) : nom sûr, taille et type contrôlés, empreinte SHA-256."""
from __future__ import annotations

import hashlib
import os
import re
import unicodedata
import uuid
from dataclasses import dataclass
from pathlib import Path

from .config import settings

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".html", ".htm", ".txt", ".md", ".png", ".jpg", ".jpeg"}
MIME_BY_EXT = {
    ".pdf": "application/pdf", ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".html": "text/html", ".htm": "text/html", ".txt": "text/plain", ".md": "text/markdown",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
}


class StorageError(ValueError):
    pass


@dataclass
class StoredFile:
    path: str            # relatif à STORAGE_DIR (jamais absolu dans la base)
    filename: str
    mime_type: str
    size: int
    sha256: str


def storage_root() -> Path:
    root = Path(settings.storage_dir)
    if not root.is_absolute():
        root = Path(__file__).resolve().parent.parent / root
    root.mkdir(parents=True, exist_ok=True)
    return root


def safe_filename(name: str) -> str:
    base = os.path.basename((name or "").replace("\\", "/"))
    base = unicodedata.normalize("NFKD", base).encode("ascii", "ignore").decode()
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._") or "fichier"
    return base[:120]


def save_upload(data: bytes, filename: str, folder: str) -> StoredFile:
    name = safe_filename(filename)
    ext = name[name.rfind("."):].lower() if "." in name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise StorageError(f"Type de fichier non autorisé ({ext or 'sans extension'}). "
                           f"Formats acceptés : {', '.join(sorted(ALLOWED_EXTENSIONS))}.")
    if not data:
        raise StorageError("Le fichier est vide.")
    if len(data) > settings.upload_max_bytes:
        raise StorageError(f"Fichier trop volumineux (max. {settings.upload_max_bytes // (1024 * 1024)} Mo).")
    if ext == ".pdf" and not data.startswith(b"%PDF-"):
        raise StorageError("Le contenu ne correspond pas à un PDF.")
    folder = safe_filename(folder) if folder else "divers"
    rel = Path(folder) / f"{uuid.uuid4().hex[:12]}_{name}"
    target = storage_root() / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return StoredFile(rel.as_posix(), name, MIME_BY_EXT.get(ext, "application/octet-stream"), len(data),
                      hashlib.sha256(data).hexdigest())


def absolute_path(rel: str) -> Path:
    root = storage_root().resolve()
    target = (root / rel).resolve()
    if root not in target.parents and target != root:
        raise StorageError("Chemin de fichier invalide.")
    return target
