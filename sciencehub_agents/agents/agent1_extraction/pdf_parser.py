"""
ScienceHub ALECSO - Agent 1 : Parser PDF
PyMuPDF (natif) + fallback Tesseract OCR
"""

from __future__ import annotations
import re
import time
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional

from loguru import logger

try:
    import fitz  # PyMuPDF
    PYMUPDF_OK = True
except ImportError:
    PYMUPDF_OK = False
    logger.warning("PyMuPDF absent → pip install PyMuPDF")

try:
    import pytesseract
    from PIL import Image
    OCR_OK = True
except ImportError:
    OCR_OK = False
    logger.warning("pytesseract/Pillow absents → OCR désactivé")


class ParseStrategy(str, Enum):
    NATIVE  = "native"
    OCR     = "ocr"
    SKIPPED = "skipped"
    FAILED  = "failed"


@dataclass
class PDFResult:
    pdf_path: str
    text: str
    strategy: ParseStrategy
    pages_parsed: int
    total_pages: int
    duration_ms: int
    error: Optional[str] = None

    @property
    def success(self) -> bool:
        return self.strategy not in (ParseStrategy.SKIPPED, ParseStrategy.FAILED)

    @property
    def text_length(self) -> int:
        return len(self.text)


class PDFParser:
    """
    Extraction texte depuis PDFs.
    Stratégie : PyMuPDF natif → OCR Tesseract si texte insuffisant.
    """

    def __init__(self, config: dict):
        pdf_cfg = config.get("pdf", {})
        self.base_dir         = Path(pdf_cfg.get("base_dir", "./data/pdfs"))
        self.ocr_enabled      = pdf_cfg.get("ocr_enabled", True) and OCR_OK
        self.ocr_max_pages    = pdf_cfg.get("ocr_max_pages", 20)
        self.min_text_len     = pdf_cfg.get("min_text_length", 100)
        self.ocr_threshold    = pdf_cfg.get("fallback_to_ocr_threshold", 50)
        self.tesseract_lang   = pdf_cfg.get("tesseract_lang", "eng+ara")

    def resolve_path(self, pdf_path: Optional[str]) -> Optional[Path]:
        if not pdf_path:
            return None
        p = Path(pdf_path)
        if p.is_absolute() and p.exists():
            return p
        for candidate in [self.base_dir / p, self.base_dir / p.name]:
            if candidate.exists():
                return candidate
        return None

    def _native_extract(self, path: Path) -> tuple[str, int, int]:
        doc = fitz.open(str(path))
        total = len(doc)
        texts = [doc[i].get_text("text") for i in range(total) if doc[i].get_text("text").strip()]
        doc.close()
        return "\n\n".join(texts), len(texts), total

    def _ocr_extract(self, path: Path) -> tuple[str, int, int]:
        doc = fitz.open(str(path))
        total = len(doc)
        limit = min(total, self.ocr_max_pages)
        texts = []
        for i in range(limit):
            pix = doc[i].get_pixmap(matrix=fitz.Matrix(300/72, 300/72))
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            page_text = pytesseract.image_to_string(img, lang=self.tesseract_lang, config="--psm 6")
            if page_text.strip():
                texts.append(page_text)
        doc.close()
        return "\n\n".join(texts), len(texts), total

    @staticmethod
    def _clean(text: str) -> str:
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
        text = re.sub(r' {3,}', '  ', text)
        text = re.sub(r'\n{4,}', '\n\n\n', text)
        return text.strip()

    def parse(self, pdf_path: Optional[str]) -> PDFResult:
        t0 = time.monotonic()

        resolved = self.resolve_path(pdf_path)
        if not resolved:
            return PDFResult(str(pdf_path or ""), "", ParseStrategy.SKIPPED, 0, 0, 0,
                             "Fichier introuvable")

        if not PYMUPDF_OK:
            return PDFResult(str(resolved), "", ParseStrategy.FAILED, 0, 0, 0,
                             "PyMuPDF non disponible")

        try:
            text, parsed, total = self._native_extract(resolved)
            strategy = ParseStrategy.NATIVE

            if len(text.strip()) < self.ocr_threshold and self.ocr_enabled:
                if total <= self.ocr_max_pages:
                    logger.debug(f"OCR fallback : {resolved.name}")
                    text, parsed, total = self._ocr_extract(resolved)
                    strategy = ParseStrategy.OCR

            text = self._clean(text)
            ms = int((time.monotonic() - t0) * 1000)
            return PDFResult(str(resolved), text, strategy, parsed, total, ms)

        except Exception as e:
            ms = int((time.monotonic() - t0) * 1000)
            logger.error(f"PDF {resolved.name} : {e}")
            return PDFResult(str(resolved), "", ParseStrategy.FAILED, 0, 0, ms, str(e))