"""Pre-download Chandra model weights so the container starts instantly."""

import os

os.environ.setdefault("TORCH_DEVICE", "cpu")

from chandra.model import InferenceManager  # noqa: E402

print("Downloading Chandra model …")
InferenceManager(method="hf")
print("Chandra model cached.")
