# PDF OCR to Structured HTML

A containerized REST API that extracts text from scanned PDFs using
[Surya OCR](https://github.com/datalab-to/surya) and returns fully structured
semantic HTML — with proper headings, paragraphs, lists, tables (including
colspan/rowspan), reading order, and more.

## Quick start (Docker Compose)

```bash
docker compose up --build
```

The API will be available at **http://localhost:8000**.

> First build takes a while — it downloads PyTorch, Surya, and all four model
> weight bundles (~4-6 GB). Subsequent builds use the Docker cache.

## Usage

### Health check

```bash
curl http://localhost:8000/health
```

### OCR a PDF

```bash
curl -X POST http://localhost:8000/api/ocr \
  -F "file=@document.pdf" \
  -o result.json
```

### OCR specific pages

```bash
curl -X POST "http://localhost:8000/api/ocr?page_range=0,2-5" \
  -F "file=@document.pdf"
```

### OCR an image

```bash
curl -X POST http://localhost:8000/api/ocr \
  -F "file=@scan.png"
```

### Response format

```jsonc
{
  "filename": "document.pdf",
  "total_pages": 12,
  "pages": [
    {
      "page": 0,
      "html": "<h2>Introduction</h2>\n<p>Text content...</p>\n<table>...</table>"
    }
  ],
  "full_html": "<!DOCTYPE html>...",   // complete standalone HTML document
  "processing_time_s": 4.21
}
```

Each page's `html` contains semantic elements mapped from Surya's layout
analysis:

| Surya label        | HTML output                         |
|--------------------|-------------------------------------|
| Section-header     | `<h2>`                              |
| Text               | `<p>`                               |
| List-item          | `<li>` (grouped in `<ul>`)          |
| Table              | `<table>` with `<th>/<td>`, spans   |
| Formula            | `<div class="formula">`             |
| Picture / Figure   | `<figure>`                          |
| Caption            | `<figcaption>`                      |
| Page-header        | `<header>`                          |
| Page-footer        | `<footer>`                          |
| Footnote           | `<aside class="footnote">`          |
| Table-of-contents  | `<nav class="toc">`                 |
| Form               | `<div class="form">`                |
| Handwriting        | `<p>`                               |

## GPU support

For NVIDIA GPU acceleration, use the GPU compose file:

```bash
docker compose -f docker-compose.gpu.yml up --build
```

Requirements:
- NVIDIA GPU with CUDA support
- [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)

## Configuration

All Surya settings can be overridden via environment variables in
`docker-compose.yml`:

| Variable                | Default (CPU) | Description                        |
|-------------------------|---------------|------------------------------------|
| `TORCH_DEVICE`          | `cpu`         | `cpu`, `cuda`, or `mps`           |
| `DETECTOR_BATCH_SIZE`   | `4`           | Text-detection batch size          |
| `RECOGNITION_BATCH_SIZE`| `32`          | OCR batch size                     |
| `LAYOUT_BATCH_SIZE`     | `4`           | Layout-analysis batch size         |
| `TABLE_REC_BATCH_SIZE`  | `4`           | Table-recognition batch size       |

**Memory:** The container loads four models into RAM. Expect ~8-10 GB usage on
CPU. The compose file sets a 12 GB memory limit — increase it if you process
very large documents.

## Local development (no Docker)

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
uvicorn app.main:app --reload
```

## Project structure

```
app/
  main.py            FastAPI application and /api/ocr endpoint
  ocr_pipeline.py    Singleton Surya pipeline (detect → layout → OCR → table-rec)
  html_builder.py    Converts pipeline output to semantic HTML
Dockerfile           CPU image
Dockerfile.gpu       CUDA-enabled image
docker-compose.yml   CPU compose
docker-compose.gpu.yml  GPU compose
download_models.py   Pre-downloads model weights during Docker build
requirements.txt     Python dependencies
```

## License

Code in this repository is provided as-is. Surya OCR model weights are
licensed under a [modified AI Pubs Open Rail-M license](https://github.com/datalab-to/surya/blob/master/MODEL_LICENSE)
(free for research, personal use, and startups under $2M funding/revenue).
See [Surya's licensing page](https://github.com/datalab-to/surya#commercial-usage)
for commercial terms.
