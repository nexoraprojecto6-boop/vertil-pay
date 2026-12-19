"""Armazenamento cifrado de ficheiros de identidade (separado dos dados da aplicação)."""
import re
import uuid
from pathlib import Path

from app.core.security import Cipher

_KEY_RE = re.compile(r"^[0-9a-f]{32}$")


class EncryptedFileStore:
    def __init__(self, base_dir: str, cipher: Cipher):
        self.base = Path(base_dir).resolve()
        self.base.mkdir(parents=True, exist_ok=True)
        self.cipher = cipher

    def _path(self, key: str) -> Path:
        if not _KEY_RE.match(key):  # previne path traversal: só chaves geradas por nós
            raise ValueError("storage key inválida")
        path = (self.base / key).resolve()
        if path.parent != self.base:
            raise ValueError("storage key inválida")
        return path

    def save(self, data: bytes) -> str:
        key = uuid.uuid4().hex
        self._path(key).write_bytes(self.cipher.encrypt(data))
        return key

    def read(self, key: str) -> bytes:
        return self.cipher.decrypt(self._path(key).read_bytes())

    def delete(self, key: str) -> bool:
        path = self._path(key)
        if path.exists():
            path.unlink()
            return True
        return False
