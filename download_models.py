"""Pre-download all Surya model weights so the container starts instantly."""

import os

os.environ.setdefault("TORCH_DEVICE", "cpu")

from surya.detection import DetectionPredictor  # noqa: E402
from surya.foundation import FoundationPredictor  # noqa: E402
from surya.settings import settings  # noqa: E402
from surya.table_rec import TableRecPredictor  # noqa: E402

print("[1/4] Detection model …")
DetectionPredictor()

print("[2/4] OCR foundation model …")
FoundationPredictor()

print("[3/4] Layout foundation model …")
FoundationPredictor(checkpoint=settings.LAYOUT_MODEL_CHECKPOINT)

print("[4/4] Table-recognition model …")
TableRecPredictor()

print("All models cached.")
