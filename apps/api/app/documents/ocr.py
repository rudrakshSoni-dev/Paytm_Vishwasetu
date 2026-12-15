"""OCR layer: text-layer PDFs via pdfplumber, scans/images via Tesseract (eng+hin).

Word boxes are normalised to 0..1 page coordinates so the UI can highlight provenance.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from functools import lru_cache

MIN_TEXT_CHARS_PER_PAGE = 40
RASTER_DPI = 200


@dataclass
class OcrWord:
    text: str
    page: int  # 1-based
    x0: float
    y0: float
    x1: float
    y1: float
    conf: float = 1.0


@dataclass
class OcrPage:
    number: int
    text: str
    words: list[OcrWord] = field(default_factory=list)


@dataclass
class OcrResult:
    method: str  # pdf_text | tesseract | vision | none
    pages: list[OcrPage]
    confidence: float | None  # 0..100
    page_count: int
    images: list[bytes] = field(default_factory=list)  # PNG renders, for the vision fallback

    @property
    def text(self) -> str:
        return "\n\n".join(f"=== Page {p.number} ===\n{p.text}" for p in self.pages)

    @property
    def plain_text(self) -> str:
        return "\n".join(p.text for p in self.pages)

    @property
    def has_text(self) -> bool:
        return sum(len(p.text.strip()) for p in self.pages) >= MIN_TEXT_CHARS_PER_PAGE


class OcrUnavailableError(RuntimeError):
    pass


@lru_cache
def tesseract_available() -> bool:
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


@lru_cache
def tesseract_lang() -> str:
    try:
        import pytesseract

        langs = set(pytesseract.get_languages(config=""))
        return "eng+hin" if "hin" in langs else "eng"
    except Exception:
        return "eng"


# --------------------------------------------------------------------------- PDFs


def pdf_text_layer(data: bytes) -> OcrResult:
    import pdfplumber

    pages: list[OcrPage] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            w, h = float(page.width), float(page.height)
            text = page.extract_text() or ""
            words = [
                OcrWord(
                    text=wd["text"],
                    page=i,
                    x0=wd["x0"] / w,
                    y0=wd["top"] / h,
                    x1=wd["x1"] / w,
                    y1=wd["bottom"] / h,
                )
                for wd in page.extract_words(keep_blank_chars=False, use_text_flow=True)
            ]
            pages.append(OcrPage(number=i, text=text, words=words))
    return OcrResult(method="pdf_text", pages=pages, confidence=100.0, page_count=len(pages))


def render_pdf_pages(data: bytes, dpi: int = RASTER_DPI, max_pages: int = 8) -> list[bytes]:
    import fitz  # PyMuPDF

    out: list[bytes] = []
    with fitz.open(stream=data, filetype="pdf") as doc:
        for page in list(doc)[:max_pages]:
            out.append(page.get_pixmap(dpi=dpi).tobytes("png"))
    return out


def pdf_page_count(data: bytes) -> int:
    import fitz

    with fitz.open(stream=data, filetype="pdf") as doc:
        return doc.page_count


# --------------------------------------------------------------------------- images


def preprocess(image_bytes: bytes):  # type: ignore[no-untyped-def]
    """Grayscale → deskew (minAreaRect on ink pixels) → adaptive threshold. Returns a PIL image."""
    import cv2
    import numpy as np
    from PIL import Image

    pil = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    gray = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2GRAY)

    inverted = cv2.bitwise_not(gray)
    _, ink = cv2.threshold(inverted, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    coords = np.column_stack(np.where(ink > 0))
    if len(coords) > 50:
        angle = cv2.minAreaRect(coords.astype(np.float32))[-1]
        # OpenCV ≥4.5 reports angles in (0, 90]; map to the smallest correction.
        if angle > 45:
            angle -= 90
        if 0.3 < abs(angle) < 15:
            h, w = gray.shape
            m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
            gray = cv2.warpAffine(
                gray, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
            )

    binary = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15
    )
    return Image.fromarray(binary)


def tesseract_image(image_bytes: bytes, page_number: int = 1) -> OcrPage:
    import pytesseract

    img = preprocess(image_bytes)
    w, h = img.size
    data = pytesseract.image_to_data(
        img, lang=tesseract_lang(), output_type=pytesseract.Output.DICT
    )
    words: list[OcrWord] = []
    lines: dict[tuple[int, int, int], list[str]] = {}
    for i, raw in enumerate(data["text"]):
        text = (raw or "").strip()
        conf = float(data["conf"][i])
        if not text or conf < 0:
            continue
        x, y, bw, bh = data["left"][i], data["top"][i], data["width"][i], data["height"][i]
        words.append(
            OcrWord(text, page_number, x / w, y / h, (x + bw) / w, (y + bh) / h, conf / 100)
        )
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        lines.setdefault(key, []).append(text)
    text = "\n".join(" ".join(ws) for _, ws in sorted(lines.items()))
    return OcrPage(number=page_number, text=text, words=words)


def _mean_conf(pages: list[OcrPage]) -> float | None:
    confs = [w.conf for p in pages for w in p.words]
    return round(sum(confs) / len(confs) * 100, 2) if confs else None


def run_ocr(data: bytes, mime: str) -> OcrResult:
    """Best local OCR; method "none" (with page renders) when no local engine can read it."""
    if mime == "application/pdf":
        result = pdf_text_layer(data)
        if result.has_text:
            return result
        images = render_pdf_pages(data)
        page_count = result.page_count
    else:
        images = [data]
        page_count = 1

    if tesseract_available():
        pages = [tesseract_image(img, i) for i, img in enumerate(images, start=1)]
        return OcrResult(
            method="tesseract",
            pages=pages,
            confidence=_mean_conf(pages),
            page_count=page_count,
            images=images,
        )
    return OcrResult(method="none", pages=[], confidence=None, page_count=page_count, images=images)
