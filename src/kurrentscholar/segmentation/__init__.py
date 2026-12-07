from __future__ import annotations

import logging

from kurrentscholar.constants import APP_NAME

from .base import DetectedLine
from .kraken_baseline import KrakenSegmenter, kraken_available
from .projection import ProjectionSegmenter

LOGGER = logging.getLogger(f"{APP_NAME}.segmentation")


class SegmenterUnavailable(RuntimeError):
    """The project's lines came from a detector this installation does not include."""


def segmenter_class(info: dict[str, str], has_lines: bool):
    """The line detector for a project, chosen without importing kraken.

    Existing results keep the detector that produced them, so an ongoing project is
    never forced into re-segmentation by an application update. New projects, and
    projects being re-segmented, use kraken's neural detector where it is installed and
    the OpenCV detector otherwise.
    """

    stored = info.get("segmentation_backend")
    if has_lines and stored == ProjectionSegmenter.backend_id:
        return ProjectionSegmenter
    if kraken_available():
        return KrakenSegmenter
    if has_lines and stored == KrakenSegmenter.backend_id:
        raise SegmenterUnavailable(
            "This project's lines were found with the kraken line detector, which this "
            "installation does not include (it is unavailable on Intel Macs). Continue the "
            "project on a computer with the Windows or Apple-Silicon version, or choose "
            "Re-segment to detect all lines again with the built-in detector."
        )
    return ProjectionSegmenter


def create_segmenter(info: dict[str, str], has_lines: bool):
    """Instantiate the project's detector, falling back to OpenCV if kraken fails to load."""

    chosen = segmenter_class(info, has_lines)
    if chosen is KrakenSegmenter:
        try:
            return KrakenSegmenter()
        except Exception:
            LOGGER.exception("kraken could not be loaded; using the OpenCV line detector")
            if has_lines and info.get("segmentation_backend") == KrakenSegmenter.backend_id:
                raise
    return ProjectionSegmenter()


__all__ = [
    "DetectedLine",
    "KrakenSegmenter",
    "ProjectionSegmenter",
    "SegmenterUnavailable",
    "create_segmenter",
    "kraken_available",
    "segmenter_class",
]
