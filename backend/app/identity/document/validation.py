"""Validação de ficheiros enviados: o tipo real é detetado pelos bytes, nunca pelo nome/Content-Type do cliente."""
from app.core.config import Settings
from app.core.exceptions import UnprocessableError

JPEG_SOF = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def sniff_content_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


def _png_dims(data: bytes):
    if len(data) < 24 or data[12:16] != b"IHDR":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def _jpeg_dims(data: bytes):
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker == 0xFF:
            i += 1
            continue
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        seglen = int.from_bytes(data[i + 2:i + 4], "big")
        if marker in JPEG_SOF:
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + max(seglen, 2)
    return None


def validate_image(data: bytes, settings: Settings) -> tuple[str, tuple[int, int]]:
    if len(data) == 0:
        raise UnprocessableError("Ficheiro vazio.", code="EMPTY_FILE")
    if len(data) > settings.max_upload_bytes:
        raise UnprocessableError("Ficheiro demasiado grande.", code="FILE_TOO_LARGE")
    ctype = sniff_content_type(data)
    if ctype is None:
        raise UnprocessableError("Formato não suportado (apenas JPEG ou PNG).", code="UNSUPPORTED_FILE_TYPE")
    dims = _png_dims(data) if ctype == "image/png" else _jpeg_dims(data)
    if dims is None:
        raise UnprocessableError("Imagem corrompida.", code="CORRUPT_IMAGE")
    if min(dims) < settings.identity_min_image_side:
        raise UnprocessableError("Imagem com resolução insuficiente.", code="IMAGE_TOO_SMALL",
                                 details={"min_side_px": settings.identity_min_image_side})
    return ctype, dims
