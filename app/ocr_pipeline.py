from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import Image

logger = logging.getLogger(__name__)


@dataclass
class PageResult:
    page_number: int
    markdown: str = ""
    html: str = ""
    raw: str = ""
    chunks: dict = field(default_factory=dict)
    images: dict = field(default_factory=dict)
    token_count: int = 0
    error: bool = False


class OCRPipeline:
    """Singleton that lazily loads the Chandra model and runs full-page OCR."""

    _instance: Optional["OCRPipeline"] = None

    def __new__(cls) -> "OCRPipeline":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def _initialize(self) -> None:
        if self._initialized:
            return

        from chandra.model import InferenceManager

        logger.info("Loading Chandra model …")
        self.manager = InferenceManager(method="hf")
        self._initialized = True
        logger.info("Chandra model loaded.")

    # ------------------------------------------------------------------
    # PDF helpers
    # ------------------------------------------------------------------

    @staticmethod
    def pdf_to_images(
        pdf_bytes: bytes,
        page_range: Optional[str] = None,
        dpi: int = 192,
    ) -> Tuple[List[Tuple[int, Image.Image]], int]:
        """Render selected PDF pages to PIL images.

        Returns (list of (page_index, image), total_page_count).
        """
        pdf = pdfium.PdfDocument(pdf_bytes)
        pdf.init_forms()
        total_pages = len(pdf)
        indices = _parse_page_range(page_range, total_pages)
        min_dim = 1024

        results: List[Tuple[int, Image.Image]] = []
        for idx in indices:
            page = pdf[idx]
            _flatten(page)
            page = pdf[idx]

            min_page_dim = min(page.get_width(), page.get_height())
            scale_dpi = max((min_dim / min_page_dim) * 72, dpi)

            image = page.render(scale=scale_dpi / 72).to_pil().convert("RGB")
            results.append((idx, image))

        pdf.close()
        return results, total_pages

    # ------------------------------------------------------------------
    # Main processing entry-point
    # ------------------------------------------------------------------

    def process(
        self,
        images: List[Image.Image],
        page_indices: Optional[List[int]] = None,
    ) -> List[PageResult]:
        self._initialize()

        from chandra.model.schema import BatchInputItem

        if page_indices is None:
            page_indices = list(range(len(images)))

        batch = [BatchInputItem(image=img) for img in images]
        results = self.manager.generate(batch)

        page_results: List[PageResult] = []
        for page_idx, output in zip(page_indices, results):
            page_results.append(
                PageResult(
                    page_number=page_idx,
                    markdown=output.markdown,
                    html=output.html,
                    raw=output.raw,
                    chunks=output.chunks,
                    images=output.images,
                    token_count=output.token_count,
                    error=output.error,
                )
            )

        return page_results


# ======================================================================
# Pure helpers (module-level)
# ======================================================================

def _flatten(page, flag=pdfium_c.FLAT_NORMALDISPLAY):
    rc = pdfium_c.FPDFPage_Flatten(page, flag)
    if rc == pdfium_c.FLATTEN_FAIL:
        logger.warning("Failed to flatten annotations on page %s", page)


def _parse_page_range(page_range: Optional[str], total: int) -> List[int]:
    if not page_range:
        return list(range(total))

    indices: set[int] = set()
    for part in page_range.split(","):
        part = part.strip()
        if "-" in part:
            lo, hi = part.split("-", 1)
            lo_i = max(int(lo), 0)
            hi_i = min(int(hi), total - 1)
            indices.update(range(lo_i, hi_i + 1))
        else:
            idx = int(part)
            if 0 <= idx < total:
                indices.add(idx)
    return sorted(indices)
