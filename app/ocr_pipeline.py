from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

import pypdfium2 as pdfium
from PIL import Image

logger = logging.getLogger(__name__)


@dataclass
class TableData:
    cells: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    cols: list = field(default_factory=list)


@dataclass
class LayoutBlock:
    label: str
    position: int
    bbox: List[float]
    text: str = ""
    table_data: Optional[TableData] = None


@dataclass
class PageResult:
    page_number: int
    blocks: List[LayoutBlock] = field(default_factory=list)
    image_bbox: List[float] = field(default_factory=lambda: [0, 0, 0, 0])


class OCRPipeline:
    """Singleton that lazily loads Surya predictors and orchestrates the full
    detection -> layout -> OCR -> table-recognition pipeline."""

    _instance: Optional["OCRPipeline"] = None

    def __new__(cls) -> "OCRPipeline":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def _initialize(self) -> None:
        if self._initialized:
            return

        from surya.detection import DetectionPredictor
        from surya.foundation import FoundationPredictor
        from surya.layout import LayoutPredictor
        from surya.recognition import RecognitionPredictor
        from surya.settings import settings
        from surya.table_rec import TableRecPredictor

        logger.info("Loading detection model …")
        self.det_predictor = DetectionPredictor()

        logger.info("Loading OCR foundation model …")
        ocr_foundation = FoundationPredictor()
        self.rec_predictor = RecognitionPredictor(ocr_foundation)

        logger.info("Loading layout model …")
        layout_foundation = FoundationPredictor(
            checkpoint=settings.LAYOUT_MODEL_CHECKPOINT
        )
        self.layout_predictor = LayoutPredictor(layout_foundation)

        logger.info("Loading table-recognition model …")
        self.table_rec_predictor = TableRecPredictor()

        self._initialized = True
        logger.info("All models loaded.")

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
        total_pages = len(pdf)
        indices = _parse_page_range(page_range, total_pages)
        scale = dpi / 72

        results: List[Tuple[int, Image.Image]] = []
        for idx in indices:
            page = pdf[idx]
            bitmap = page.render(scale=scale)
            image = bitmap.to_pil()
            if image.mode != "RGB":
                image = image.convert("RGB")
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

        if page_indices is None:
            page_indices = list(range(len(images)))

        layout_results = self.layout_predictor(images)
        ocr_results = self.rec_predictor(
            images, det_predictor=self.det_predictor, sort_lines=True
        )

        page_results: List[PageResult] = []
        for img, page_idx, layout_res, ocr_res in zip(
            images, page_indices, layout_results, ocr_results
        ):
            sorted_boxes = sorted(layout_res.bboxes, key=lambda b: b.position)

            blocks: List[LayoutBlock] = []
            for lbox in sorted_boxes:
                block = LayoutBlock(
                    label=lbox.label,
                    position=lbox.position,
                    bbox=lbox.bbox,
                )

                if lbox.label == "Table":
                    block.table_data = self._process_table(img, lbox, ocr_res)
                else:
                    matched = _match_text_lines(lbox.bbox, ocr_res.text_lines)
                    block.text = "\n".join(matched)

                blocks.append(block)

            page_results.append(
                PageResult(
                    page_number=page_idx,
                    blocks=blocks,
                    image_bbox=layout_res.image_bbox,
                )
            )

        return page_results

    # ------------------------------------------------------------------
    # Table handling
    # ------------------------------------------------------------------

    def _process_table(self, image: Image.Image, layout_box, ocr_result) -> TableData:
        bbox = layout_box.bbox
        x1, y1, x2, y2 = int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])
        cropped = image.crop((x1, y1, x2, y2))

        table_results = self.table_rec_predictor([cropped])
        if not table_results:
            return TableData()

        table_result = table_results[0]

        for cell in table_result.cells:
            cell_page_bbox = [
                cell.bbox[0] + x1,
                cell.bbox[1] + y1,
                cell.bbox[2] + x1,
                cell.bbox[3] + y1,
            ]
            lines = _match_text_lines(cell_page_bbox, ocr_result.text_lines)
            cell.text_lines = [{"text": t} for t in lines]

        return TableData(
            cells=table_result.cells,
            rows=table_result.rows,
            cols=table_result.cols,
        )


# ======================================================================
# Pure helpers (module-level)
# ======================================================================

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


def _match_text_lines(
    bbox: List[float], text_lines: list
) -> List[str]:
    """Return text of lines whose centre falls inside *bbox*."""
    x1, y1, x2, y2 = bbox
    matched: List[str] = []
    for line in text_lines:
        lb = line.bbox
        cx = (lb[0] + lb[2]) / 2
        cy = (lb[1] + lb[3]) / 2
        if x1 <= cx <= x2 and y1 <= cy <= y2 and line.text.strip():
            matched.append(line.text.strip())
    return matched
