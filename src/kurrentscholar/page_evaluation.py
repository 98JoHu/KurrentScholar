"""Page-level evaluation of line detection plus recognition against PAGE XML ground truth.

Line-level CER, as reported on model cards, measures the recognizer on perfectly cut
lines. A user meets the whole pipeline: missed, merged, or badly cut lines cost text as
well. This module runs KurrentScholar's own detector and recognizer on page images that
have a PAGE XML transcription (for example a Transkribus or eScriptorium export, or
KurrentScholar's own PAGE XML export after verification) and reports both figures:

* ``recognizer``: the recognizer on the ground-truth line outlines;
* ``pipeline``: KurrentScholar's detector followed by the recognizer.

Every detected line is assigned to the ground-truth line it overlaps most. The text of
detected lines that overlap no ground-truth line counts as inserted characters, and a
ground-truth line without any detected line counts as deleted, so lines that were never
transcribed in the ground truth count against the pipeline. No text normalization is
applied.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from kurrentscholar.constants import APP_NAME
from kurrentscholar.evaluation import ErrorRate, _combined_error_rate, error_rate

LOGGER = logging.getLogger(f"{APP_NAME}.page_evaluation")
Point = tuple[float, float]


@dataclass(frozen=True, slots=True)
class GroundTruthLine:
    points: tuple[Point, ...]
    text: str


@dataclass(frozen=True, slots=True)
class GroundTruthPage:
    image_path: Path
    xml_path: Path
    width: int
    height: int
    lines: tuple[GroundTruthLine, ...]


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _points(value: str) -> tuple[Point, ...]:
    points = []
    for pair in value.split():
        x, _, y = pair.partition(",")
        points.append((float(x), float(y)))
    return tuple(points)


def read_page_xml(xml_path: Path) -> GroundTruthPage:
    """Read a PAGE XML file (any schema year) and locate its page image."""

    # Ground truth is a local file chosen by the user; Python's expat rejects entity
    # expansion attacks, and no external entities are resolved.
    root = ElementTree.parse(xml_path).getroot()  # noqa: S314
    page = next((element for element in root.iter() if _local(element.tag) == "Page"), None)
    if page is None:
        raise ValueError(f"{xml_path.name} is not a PAGE XML file")
    lines = []
    for element in page.iter():
        if _local(element.tag) != "TextLine":
            continue
        coords = next((child for child in element if _local(child.tag) == "Coords"), None)
        # The line's own transcription, not a word-level one nested below it.
        equiv = next((child for child in element if _local(child.tag) == "TextEquiv"), None)
        unicode = (
            next((child for child in equiv if _local(child.tag) == "Unicode"), None)
            if equiv is not None else None
        )
        text = (unicode.text or "").strip() if unicode is not None else ""
        if coords is None or not text:
            continue
        points = _points(coords.get("points", ""))
        if len(points) >= 3:
            lines.append(GroundTruthLine(points, text))
    name = page.get("imageFilename", "")
    candidates = [xml_path.parent / name, xml_path.parent.parent / name]
    image_path = next((path for path in candidates if name and path.is_file()), None)
    if image_path is None:
        raise ValueError(f"The page image {name!r} for {xml_path.name} was not found")
    return GroundTruthPage(
        image_path,
        xml_path,
        int(page.get("imageWidth") or 0),
        int(page.get("imageHeight") or 0),
        tuple(lines),
    )


def find_pages(folder: Path) -> list[GroundTruthPage]:
    """PAGE XML files in ``folder/page`` (Transkribus layout) or directly in ``folder``."""

    folder = Path(folder)
    xml_files = sorted((folder / "page").glob("*.xml")) or sorted(folder.glob("*.xml"))
    pages = []
    for xml_path in xml_files:
        try:
            page = read_page_xml(xml_path)
        except (ValueError, ElementTree.ParseError) as error:
            LOGGER.warning("Skipping %s: %s", xml_path, error)
            continue
        if page.lines:
            pages.append(page)
    return pages


def _bbox_crop(image: Image.Image, points: Sequence[Point]) -> Image.Image | None:
    xs = [x for x, _ in points]
    ys = [y for _, y in points]
    left, top = max(0, int(min(xs))), max(0, int(min(ys)))
    right, bottom = min(image.width, int(max(xs)) + 1), min(image.height, int(max(ys)) + 1)
    if right - left < 4 or bottom - top < 4:
        return None
    return image.crop((left, top, right, bottom))


def assign_detections(
    size: tuple[int, int],
    ground_truth: Sequence[Sequence[Point]],
    detections: Sequence[Sequence[Point]],
) -> tuple[list[list[int]], list[int]]:
    """Assign each detection to the ground-truth line it overlaps most.

    Returns, per ground-truth line, the indices of its detections, and the indices of
    detections overlapping no ground-truth line substantially (at least 30 % of either
    outline). Overlaps are measured on rasterized outlines at reduced resolution.
    """

    width, height = size
    scale = min(1.0, 1000.0 / max(width, height, 1))
    shape = (max(1, round(height * scale)), max(1, round(width * scale)))

    def mask(points: Sequence[Point]) -> np.ndarray:
        canvas = Image.new("L", (shape[1], shape[0]), 0)
        ImageDraw.Draw(canvas).polygon([(x * scale, y * scale) for x, y in points], fill=1)
        return np.asarray(canvas, dtype=bool)

    truth_masks = [mask(points) for points in ground_truth]
    truth_areas = [int(item.sum()) for item in truth_masks]
    assigned: list[list[int]] = [[] for _ in ground_truth]
    unassigned: list[int] = []
    for index, points in enumerate(detections):
        detection = mask(points)
        area = int(detection.sum())
        overlaps = [int((detection & truth).sum()) for truth in truth_masks]
        best = int(np.argmax(overlaps)) if overlaps else -1
        if best < 0 or overlaps[best] == 0 or (
            overlaps[best] < 0.3 * max(area, 1) and overlaps[best] < 0.3 * max(truth_areas[best], 1)
        ):
            unassigned.append(index)
        else:
            assigned[best].append(index)
    return assigned, unassigned


def _rates(references: list[str], hypotheses: list[str], inserted: list[str]):
    cer = [error_rate(list(r), list(h)) for r, h in zip(references, hypotheses, strict=True)]
    wer = [error_rate(r.split(), h.split()) for r, h in zip(references, hypotheses, strict=True)]
    cer += [ErrorRate(len(text), 0, 1.0, 0, len(text), 0) for text in inserted]
    wer += [ErrorRate(len(text.split()), 0, 1.0, 0, len(text.split()), 0) for text in inserted]
    return _combined_error_rate(cer), _combined_error_rate(wer)


def evaluate_page(
    page: GroundTruthPage,
    recognize: Callable[[Image.Image], str],
    segmenter: Any,
    include_recognizer: bool = True,
) -> dict[str, Any]:
    with Image.open(page.image_path) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGB")
    references = [line.text for line in page.lines]
    record: dict[str, Any] = {
        "image": page.image_path.name,
        "ground_truth_lines": len(references),
    }
    if include_recognizer:
        hypotheses = []
        for line in page.lines:
            crop = _bbox_crop(image, line.points)
            hypotheses.append(recognize(crop) if crop is not None else "")
        cer, wer = _rates(references, hypotheses, [])
        record["recognizer"] = {"cer": cer, "wer": wer}

    detected = segmenter.detect_lines(image)
    outlines = [
        line.polygon if len(line.polygon) >= 3 else (
            (line.bbox.x, line.bbox.y), (line.bbox.right, line.bbox.y),
            (line.bbox.right, line.bbox.bottom), (line.bbox.x, line.bbox.bottom),
        )
        for line in detected
    ]
    texts = [
        recognize(line.crop or image.crop((line.bbox.x, line.bbox.y, line.bbox.right, line.bbox.bottom)))
        for line in detected
    ]
    assigned, unassigned = assign_detections(
        image.size, [line.points for line in page.lines], outlines
    )
    hypotheses = [
        " ".join(texts[index] for index in sorted(indices, key=lambda i: min(x for x, _ in outlines[i])))
        for indices in assigned
    ]
    cer, wer = _rates(references, hypotheses, [texts[index] for index in unassigned])
    record["pipeline"] = {
        "cer": cer,
        "wer": wer,
        "detected_lines": len(detected),
        "missed_lines": sum(1 for indices in assigned if not indices),
        "split_lines": sum(1 for indices in assigned if len(indices) > 1),
        "unmatched_detections": len(unassigned),
    }
    return record


def evaluate_pages(
    pages: Sequence[GroundTruthPage],
    recognize: Callable[[Image.Image], str],
    segmenter: Any,
    include_recognizer: bool = True,
    progress: Callable[[int, int, str], None] | None = None,
) -> dict[str, Any]:
    records = []
    for done, page in enumerate(pages, start=1):
        records.append(evaluate_page(page, recognize, segmenter, include_recognizer))
        if progress:
            progress(done, len(pages), page.image_path.name)

    def total(part: str, metric: str) -> dict[str, Any] | None:
        rates = [record[part][metric] for record in records if part in record]
        return _as_dict(_combined_error_rate(rates)) if rates else None

    summary = {
        "method": (
            "Page images with PAGE XML ground truth. 'recognizer': ground-truth line outlines "
            "cropped as rectangles; 'pipeline': KurrentScholar's line detector, each detection "
            "assigned to the ground-truth line it overlaps most, unmatched detections counted "
            "as inserted text. Exact Unicode CER, whitespace-token WER, no normalization."
        ),
        "detector": f"{segmenter.backend_id} {segmenter.version}",
        "pages": len(records),
        "ground_truth_lines": sum(record["ground_truth_lines"] for record in records),
        "recognizer": {"cer": total("recognizer", "cer"), "wer": total("recognizer", "wer")}
        if include_recognizer else None,
        "pipeline": {
            "cer": total("pipeline", "cer"),
            "wer": total("pipeline", "wer"),
            **{
                key: sum(record["pipeline"][key] for record in records)
                for key in ("detected_lines", "missed_lines", "split_lines", "unmatched_detections")
            },
        },
        "page_results": [_jsonable(record) for record in records],
    }
    return summary


def _as_dict(rate: ErrorRate) -> dict[str, Any]:
    return {
        "rate": rate.rate,
        "distance": rate.distance,
        "reference_units": rate.reference_units,
        "substitutions": rate.substitutions,
        "insertions": rate.insertions,
        "deletions": rate.deletions,
    }


def _jsonable(value: Any) -> Any:
    if isinstance(value, ErrorRate):
        return _as_dict(value)
    if isinstance(value, dict):
        return {key: _jsonable(item) for key, item in value.items()}
    return value
