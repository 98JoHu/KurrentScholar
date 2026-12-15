"""Neural baseline line detection with kraken's default segmentation model (blla).

kraken (Apache-2.0, https://kraken.re) finds each line's baseline and outline with a
trained network instead of ink profiles, so curved or slanted lines, decorative
initials, and neighbouring descenders are handled far better than by the OpenCV
detector. It is optional: where kraken cannot be installed (Intel Macs, whose last
PyTorch release is older than kraken supports), KurrentScholar keeps the OpenCV
detector. Importing kraken is slow, so it happens only when a page is first segmented.
"""

from __future__ import annotations

import importlib.util
import logging
import threading
import warnings
from pathlib import Path

from PIL import Image

from kurrentscholar.constants import APP_NAME
from kurrentscholar.domain import BoundingBox

from .base import DetectedLine

LOGGER = logging.getLogger(f"{APP_NAME}.segmentation")
_MODEL_LOCK = threading.Lock()
_MODEL = None
# kraken 7 announces that these entry points will move in kraken 8; the version is
# pinned, and the notices would only clutter users' logs.
warnings.filterwarnings(
    "ignore", message=r"`(blla\.segment\(\)|TorchVGSLModel\.load_model)` is deprecated"
)


def kraken_available() -> bool:
    """Whether kraken is installed, without importing it (which takes seconds)."""

    try:
        return importlib.util.find_spec("kraken") is not None
    except (ImportError, ValueError):
        return False


def _default_model():
    global _MODEL
    with _MODEL_LOCK:
        if _MODEL is None:
            import kraken
            from kraken.lib import vgsl

            path = Path(kraken.__file__).resolve().parent / "blla.mlmodel"
            LOGGER.info("Loading kraken segmentation model %s", path)
            _MODEL = vgsl.TorchVGSLModel.load_model(str(path))
        return _MODEL


class KrakenSegmenter:
    """Detect text lines as baselines with outlines using kraken's blla model."""

    backend_id = "kraken-blla"
    # Bump when a kraken or model update changes where lines are found: projects with
    # results from another version must then be re-segmented instead of resumed.
    version = "1"

    def __init__(self, padding: int = 0) -> None:
        from importlib.metadata import version

        # Importing kraken here surfaces a broken installation before any page is processed.
        import kraken  # noqa: F401

        self.padding = padding
        self.software = f"kraken {version('kraken')}, default blla model"
        self.last_deskew_angle = 0.0

    def detect_lines(self, image: Image.Image) -> list[DetectedLine]:
        from kraken import blla

        page = image.convert("RGB")
        width, height = page.size
        segmentation = blla.segment(page, model=_default_model())
        detected: list[DetectedLine] = []
        for line in segmentation.lines:
            boundary = [
                (float(min(max(x, 0), width - 1)), float(min(max(y, 0), height - 1)))
                for x, y in (line.boundary or [])
            ]
            if len(boundary) < 3:
                continue
            xs = [x for x, _ in boundary]
            ys = [y for _, y in boundary]
            left = max(0, int(min(xs)) - self.padding)
            top = max(0, int(min(ys)) - self.padding)
            right = min(width, int(max(xs)) + 1 + self.padding)
            bottom = min(height, int(max(ys)) + 1 + self.padding)
            if right - left < 4 or bottom - top < 4:
                continue
            box = BoundingBox(left, top, right - left, bottom - top)
            baseline = tuple(
                (float(min(max(x, 0), width - 1)), float(min(max(y, 0), height - 1)))
                for x, y in (line.baseline or [])
            )
            detected.append(
                DetectedLine(
                    box,
                    len(detected),
                    page.crop((left, top, right, bottom)),
                    tuple(boundary),
                    baseline,
                )
            )
        return detected
