import zipfile

from PIL import Image

from kurrentscholar.domain import BoundingBox
from kurrentscholar.exports import export_page_xml
from kurrentscholar.page_evaluation import assign_detections, evaluate_pages, find_pages
from kurrentscholar.projects import ProjectDatabase
from kurrentscholar.segmentation import DetectedLine


def box(x, y, w, h):
    return ((x, y), (x + w, y), (x + w, y + h), (x, y + h))


def test_assignment_counts_misses_splits_and_unmatched_detections():
    truth = [box(10, 10, 300, 30), box(10, 60, 300, 30), box(10, 110, 300, 30)]
    detections = [
        box(12, 12, 140, 26),   # first half of line 1
        box(160, 12, 140, 26),  # second half of line 1
        box(10, 58, 300, 34),   # line 2
        box(400, 300, 80, 30),  # nothing there in the ground truth
    ]
    assigned, unassigned = assign_detections((600, 400), truth, detections)
    assert assigned == [[0, 1], [2], []]
    assert unassigned == [3]


def make_ground_truth_folder(tmp_path):
    """A PAGE XML ground-truth folder produced by KurrentScholar's own export."""

    source = tmp_path / "scan.png"
    Image.new("RGB", (600, 300), "white").save(source)
    project = ProjectDatabase(tmp_path / "gt.ksproj", create=True)
    project.set_document(source, 1)
    project.upsert_page(1, 600, 300, 300)
    for order, (y, text) in enumerate(((20, "Erste Zeile"), (80, "Zweite Zeile"))):
        project.add_line(1, order, BoundingBox(20, y, 400, 40), text, 0.9, [0.9], [1],
                         polygon=list(box(20, y, 400, 40)))
    export_page_xml(project, tmp_path / "gt.zip")
    folder = tmp_path / "gt"
    with zipfile.ZipFile(tmp_path / "gt.zip") as archive:
        archive.extractall(folder)
    return folder


class FakeSegmenter:
    backend_id = "fake"
    version = "1"

    def detect_lines(self, image):
        # Finds the first line, splits nothing, misses the second, adds a stray mark.
        return [
            DetectedLine(BoundingBox(20, 20, 400, 40), 0, image.crop((20, 20, 420, 60)),
                         box(20, 20, 400, 40)),
            DetectedLine(BoundingBox(500, 250, 60, 30), 1, image.crop((500, 250, 560, 280)),
                         box(500, 250, 60, 30)),
        ]


def test_page_evaluation_reports_recognizer_and_pipeline_errors(tmp_path):
    folder = make_ground_truth_folder(tmp_path)
    pages = find_pages(folder)
    assert len(pages) == 1 and [line.text for line in pages[0].lines] == ["Erste Zeile", "Zweite Zeile"]

    # Recognizer outputs in call order: the two ground-truth lines, then the two detections.
    texts = iter(["Erste Zeile", "Zweite Zeile", "Erste Zeile", "x"])
    result = evaluate_pages(pages, lambda crop: next(texts), FakeSegmenter())

    assert result["pages"] == 1 and result["ground_truth_lines"] == 2
    assert result["recognizer"]["cer"]["rate"] == 0
    pipeline = result["pipeline"]
    assert (pipeline["missed_lines"], pipeline["split_lines"], pipeline["unmatched_detections"]) == (1, 0, 1)
    # "Zweite Zeile" (12 characters) deleted, "x" inserted, over 23 reference characters.
    assert pipeline["cer"]["distance"] == 13
    assert pipeline["cer"]["reference_units"] == 23
