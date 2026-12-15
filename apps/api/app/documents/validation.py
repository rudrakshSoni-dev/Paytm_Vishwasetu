"""Upload validation: size limit and MIME sniffing from content, never from the filename."""

import re

ALLOWED_MIME = {"application/pdf", "image/png", "image/jpeg", "image/webp"}

_SIGNATURES: tuple[tuple[bytes, int, str], ...] = (
    (b"%PDF-", 0, "application/pdf"),
    (b"\x89PNG\r\n\x1a\n", 0, "image/png"),
    (b"\xff\xd8\xff", 0, "image/jpeg"),
)


class UploadError(ValueError):
    """Raised for uploads we refuse to process (maps to HTTP 400/413/415)."""

    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.status_code = status_code


def sniff_signature(data: bytes) -> str | None:
    for sig, offset, mime in _SIGNATURES:
        if data[offset : offset + len(sig)] == sig:
            return mime
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def sniff_mime(data: bytes) -> str | None:
    try:
        import magic

        mime = magic.from_buffer(data[:8192], mime=True)
        if mime in ALLOWED_MIME:
            return mime
        # libmagic occasionally reports generic types; trust explicit signatures over it.
        return sniff_signature(data) or mime
    except Exception:  # libmagic missing or broken
        return sniff_signature(data)


def safe_filename(name: str | None) -> str:
    base = (name or "document").replace("\\", "/").rsplit("/", 1)[-1]
    base = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._") or "document"
    return base[:120]


def validate_upload(data: bytes, max_mb: int) -> str:
    """Return the sniffed MIME type or raise UploadError."""
    if not data:
        raise UploadError("The file is empty.")
    if len(data) > max_mb * 1024 * 1024:
        raise UploadError(f"The file is larger than {max_mb} MB.", status_code=413)
    mime = sniff_mime(data)
    if mime not in ALLOWED_MIME:
        raise UploadError(
            "Unsupported file type. Upload a PDF, PNG, JPEG or WEBP.", status_code=415
        )
    return mime  # type: ignore[return-value]
