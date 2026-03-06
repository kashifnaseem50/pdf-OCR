from __future__ import annotations

import asyncio
import logging
import time
from typing import Optional

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import JSONResponse

from app.html_builder import build_full_html
from app.ocr_pipeline import OCRPipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB

app = FastAPI(
    title="PDF OCR to HTML",
    description="Upload a scanned PDF and get back structured HTML/Markdown/JSON produced by Chandra OCR.",
    version="2.0.0",
)

pipeline = OCRPipeline()


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/ocr")
async def ocr_endpoint(
    file: UploadFile = File(...),
    page_range: Optional[str] = Query(
        None,
        description="Pages to process, e.g. '0', '0,3-5', '2-10'. Omit to process all.",
    ),
    output_format: str = Query(
        "html",
        description="Output format: 'html', 'markdown', or 'json'.",
    ),
):
    if output_format not in ("html", "markdown", "json"):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported output_format '{output_format}'. Use 'html', 'markdown', or 'json'.",
        )

    if file.content_type not in (
        "application/pdf",
        "image/png",
        "image/jpeg",
        "image/tiff",
        "image/webp",
    ):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{file.content_type}'. Upload a PDF or image.",
        )

    raw = await file.read()
    if len(raw) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File exceeds 50 MB limit.")

    is_pdf = file.content_type == "application/pdf"

    loop = asyncio.get_running_loop()
    try:
        result = await loop.run_in_executor(
            None,
            _run_pipeline,
            raw,
            is_pdf,
            page_range,
            output_format,
            file.filename or "upload",
        )
    except Exception:
        logger.exception("Pipeline failed")
        raise HTTPException(status_code=500, detail="OCR processing failed.")

    return JSONResponse(content=result)


def _run_pipeline(
    raw: bytes,
    is_pdf: bool,
    page_range: Optional[str],
    output_format: str,
    filename: str,
) -> dict:
    t0 = time.perf_counter()

    if is_pdf:
        pages_with_idx, total_pages = pipeline.pdf_to_images(raw, page_range)
        indices = [idx for idx, _ in pages_with_idx]
        images = [img for _, img in pages_with_idx]
    else:
        from PIL import Image
        import io

        img = Image.open(io.BytesIO(raw)).convert("RGB")
        images = [img]
        indices = [0]
        total_pages = 1

    page_results = pipeline.process(images, page_indices=indices)

    pages_out = []
    for pr in page_results:
        page_data: dict = {"page": pr.page_number}
        if output_format == "html":
            page_data["html"] = pr.html
        elif output_format == "markdown":
            page_data["markdown"] = pr.markdown
        else:
            page_data["chunks"] = pr.chunks
            page_data["raw"] = pr.raw
        pages_out.append(page_data)

    elapsed = round(time.perf_counter() - t0, 2)
    logger.info("Processed %s – %d page(s) in %.2fs", filename, len(images), elapsed)

    result: dict = {
        "filename": filename,
        "total_pages": total_pages,
        "output_format": output_format,
        "pages": pages_out,
        "processing_time_s": elapsed,
    }

    if output_format == "html":
        result["full_html"] = build_full_html(page_results, title=filename)

    return result
