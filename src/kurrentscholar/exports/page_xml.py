"""PAGE XML export for Transkribus, eScriptorium, kraken, and OCR-D.

The export is a ZIP in the layout Transkribus itself uses: one image per page plus a
``page/`` folder holding a PAGE XML file of the same name. Each line keeps its outline,
its baseline where the detector produced one, its place in the reading order, the
corrected (or machine) text, and tags and superscript/subscript in Transkribus's
``custom`` attribute notation, so the work can continue in other tools or serve as
training data.
"""

from __future__ import annotations

import io
import re
import zipfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from xml.sax.saxutils import quoteattr

from kurrentscholar import __version__
from kurrentscholar.annotations import normalized, tag_spans
from kurrentscholar.document_processing import DocumentRenderer
from kurrentscholar.projects import ProjectDatabase

PAGE_NAMESPACE = "http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"
# Transkribus's predefined tag names; any other label becomes a custom tag.
TRANSKRIBUS_TAGS = {
    "person": "person",
    "place": "place",
    "organization": "organization",
    "date": "date",
    "unclear": "unclear",
}


class PageExportError(ValueError):
    """The project cannot be exported as PAGE XML."""


def _custom_value(value: str) -> str:
    """Escape a value for Transkribus's ``custom`` notation (``{key:value;}``)."""

    return "".join(
        f"\\u{ord(character):04x}" if character in "{};:\\ " or not character.isprintable()
        else character
        for character in value
    )


def tag_name(label: str) -> str:
    known = TRANSKRIBUS_TAGS.get(label.strip().casefold())
    if known:
        return known
    name = re.sub(r"\W+", "_", label.strip()).strip("_") or "tag"
    return f"tag_{name}" if name[0].isdigit() else name


def line_custom(position: int, text: str, annotations: list[dict]) -> str:
    """Reading order, tags, and text styles in Transkribus's ``custom`` attribute notation."""

    parts = [f"readingOrder {{index:{position};}}"]
    for span in tag_spans(text, annotations):
        name = tag_name(span.label)
        extra = "" if name in TRANSKRIBUS_TAGS.values() else f" label:{_custom_value(span.label)};"
        parts.append(f"{name} {{offset:{span.start}; length:{span.end - span.start};{extra}}}")
    for annotation in normalized(text, annotations):
        if annotation["kind"] in {"superscript", "subscript"}:
            parts.append(
                f"textStyle {{offset:{annotation['start']}; "
                f"length:{annotation['end'] - annotation['start']}; {annotation['kind']}:true;}}"
            )
    return " ".join(parts)


def _points(points, scale_x: float = 1.0, scale_y: float = 1.0) -> str:
    return " ".join(
        f"{max(0, round(x * scale_x))},{max(0, round(y * scale_y))}" for x, y in points
    )


def page_xml(
    *,
    image_filename: str,
    width: int,
    height: int,
    lines: list,
    created: str,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
) -> str:
    """Build one PAGE XML document for a page's lines in reading order."""

    entries = []
    for index, line in enumerate(lines):
        outline = line.polygon if len(line.polygon) >= 3 else [
            (line.bbox.x, line.bbox.y),
            (line.bbox.right, line.bbox.y),
            (line.bbox.right, line.bbox.bottom),
            (line.bbox.x, line.bbox.bottom),
        ]
        text = line.display_text
        baseline = getattr(line, "baseline", None) or []
        baseline_xml = (
            f'\n        <Baseline points="{_points(baseline, scale_x, scale_y)}"/>'
            if len(baseline) >= 2 else ""
        )
        # A confidence describes the machine reading; corrected text has none.
        conf = (
            f' conf="{line.confidence:.4f}"'
            if line.corrected_text is None and line.confidence is not None else ""
        )
        entries.append(
            f'      <TextLine id="l{index + 1}" '
            f"custom={quoteattr(line_custom(index, text, line.annotations))}>\n"
            f'        <Coords points="{_points(outline, scale_x, scale_y)}"/>{baseline_xml}\n'
            f"        <TextEquiv{conf}>\n"
            f"          <Unicode>{_escape_text(text)}</Unicode>\n"
            "        </TextEquiv>\n"
            "      </TextLine>"
        )
    region = ""
    if lines:
        xs = [x for line in lines for x, _ in (line.polygon or [])] + [
            value for line in lines for value in (line.bbox.x, line.bbox.right)
        ]
        ys = [y for line in lines for _, y in (line.polygon or [])] + [
            value for line in lines for value in (line.bbox.y, line.bbox.bottom)
        ]
        left, top = max(0, min(xs) * scale_x), max(0, min(ys) * scale_y)
        right, bottom = min(width, max(xs) * scale_x), min(height, max(ys) * scale_y)
        region_points = _points([(left, top), (right, top), (right, bottom), (left, bottom)])
        page_text = "\n".join(_escape_text(line.display_text) for line in lines)
        region = (
            '    <ReadingOrder>\n'
            '      <OrderedGroup id="ro1" caption="Regions reading order">\n'
            '        <RegionRefIndexed index="0" regionRef="r1"/>\n'
            "      </OrderedGroup>\n"
            "    </ReadingOrder>\n"
            '    <TextRegion id="r1" type="paragraph" custom="readingOrder {index:0;}">\n'
            f'      <Coords points="{region_points}"/>\n'
            + "\n".join(entries)
            + "\n      <TextEquiv>\n"
            f"        <Unicode>{page_text}</Unicode>\n"
            "      </TextEquiv>\n"
            "    </TextRegion>\n"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<PcGts xmlns="{PAGE_NAMESPACE}" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        f'xsi:schemaLocation="{PAGE_NAMESPACE} {PAGE_NAMESPACE}/pagecontent.xsd">\n'
        "  <Metadata>\n"
        f"    <Creator>KurrentScholar {__version__}</Creator>\n"
        f"    <Created>{created}</Created>\n"
        f"    <LastChange>{created}</LastChange>\n"
        "  </Metadata>\n"
        f"  <Page imageFilename={quoteattr(image_filename)} "
        f'imageWidth="{width}" imageHeight="{height}">\n'
        f"{region}"
        "  </Page>\n"
        "</PcGts>\n"
    )


def _escape_text(text: str) -> str:
    # XML 1.0 forbids most control characters even when escaped.
    cleaned = "".join(
        character for character in text
        if character in "\t\n\r" or ord(character) >= 0x20
    )
    return cleaned.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def export_page_xml(
    project: ProjectDatabase,
    destination: str | Path,
    progress: Callable[[int, int], bool] | None = None,
) -> int:
    """Write a ZIP with page images and PAGE XML; returns the number of pages exported.

    ``progress(done, total)`` is called after each page and may return False to cancel,
    in which case no file is left behind.
    """

    document = project.document()
    if not document:
        raise PageExportError("The project has no source document.")
    source = Path(document["source_path"])
    if not source.is_file():
        raise PageExportError(
            "The original document is missing. PAGE XML needs the page images; reopen the "
            "project and relink the moved document first."
        )
    by_page: dict[int, list] = {}
    for line in project.lines():
        by_page.setdefault(line.page_number, []).append(line)
    if not by_page:
        raise PageExportError("Transcribe at least one page first.")

    stem = re.sub(r"[^\w.-]+", "_", Path(document["filename"]).stem).strip("._") or "document"
    created = datetime.now(UTC).replace(microsecond=0).isoformat()
    renderer = DocumentRenderer()
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".partial")
    total = len(by_page)
    try:
        with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for done, (page_number, lines) in enumerate(sorted(by_page.items()), start=1):
                page = project.page(page_number) or {}
                dpi = int(page.get("dpi") or 300)
                image = renderer.render(source, page_number - 1, dpi=dpi).image
                # Line geometry was stored for the detection image; map it if sizes differ.
                stored_width = int(page.get("width") or image.width)
                stored_height = int(page.get("height") or image.height)
                scale_x = image.width / stored_width
                scale_y = image.height / stored_height
                name = f"{stem}_p{page_number:04d}"
                buffer = io.BytesIO()
                image.convert("RGB").save(buffer, format="JPEG", quality=92)
                # JPEG data is already compressed; storing it avoids a second pass.
                archive.writestr(
                    zipfile.ZipInfo(f"{name}.jpg", date_time=_zip_time()), buffer.getvalue(),
                    compress_type=zipfile.ZIP_STORED,
                )
                archive.writestr(
                    f"page/{name}.xml",
                    page_xml(
                        image_filename=f"{name}.jpg",
                        width=image.width,
                        height=image.height,
                        lines=lines,
                        created=created,
                        scale_x=scale_x,
                        scale_y=scale_y,
                    ).encode("utf-8"),
                )
                if progress is not None and progress(done, total) is False:
                    raise _Cancelled
        partial.replace(destination)
    except _Cancelled:
        partial.unlink(missing_ok=True)
        return 0
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    return total


class _Cancelled(Exception):
    pass


def _zip_time() -> tuple[int, int, int, int, int, int]:
    return datetime.now().timetuple()[:6]
