import zipfile
from xml.etree import ElementTree

import pytest
from PIL import Image

from kurrentscholar.domain import BoundingBox
from kurrentscholar.exports import PageExportError, export_page_xml
from kurrentscholar.exports.page_xml import PAGE_NAMESPACE, line_custom, tag_name
from kurrentscholar.projects import ProjectDatabase

NS = {"p": PAGE_NAMESPACE}


def make_project(tmp_path, *, image_size=(600, 400), stored_size=(600, 400)):
    source = tmp_path / "Brief an Müller.png"
    Image.new("RGB", image_size, "white").save(source)
    project = ProjectDatabase(tmp_path / "research.ksproj", create=True)
    project.set_document(source, 1)
    project.upsert_page(1, *stored_size, 300)
    first = project.add_line(
        1, 0, BoundingBox(10, 20, 300, 40), "Matthias Müller in Wien", 0.81, [0.81], [1],
        polygon=[(10, 20), (310, 20), (310, 60), (10, 60)],
    )
    second = project.add_line(1, 1, BoundingBox(10, 80, 200, 40), "x² & <ok>", 0.5, [0.5], [2])
    return project, first, second


def test_page_xml_bundle_has_transkribus_layout_text_order_and_tags(tmp_path):
    project, first, second = make_project(tmp_path)
    project.correct_line(first, "Matthias Müller zu Wien", [
        {"start": 0, "end": 15, "kind": "tag", "label": "Person"},
        {"start": 19, "end": 23, "kind": "tag", "label": "Pfarr Amt"},
        {"start": 0, "end": 8, "kind": "highlight", "color": "#FFE866"},
    ])
    project.set_line_order(1, [second, first])
    destination = tmp_path / "out" / "export.zip"

    assert export_page_xml(project, destination) == 1

    with zipfile.ZipFile(destination) as archive:
        names = sorted(archive.namelist())
        assert names == ["Brief_an_Müller_p0001.jpg", "page/Brief_an_Müller_p0001.xml"]
        root = ElementTree.fromstring(archive.read("page/Brief_an_Müller_p0001.xml"))  # noqa: S314
    page = root.find("p:Page", NS)
    assert page.get("imageFilename") == "Brief_an_Müller_p0001.jpg"
    assert (page.get("imageWidth"), page.get("imageHeight")) == ("600", "400")
    lines = page.findall(".//p:TextLine", NS)
    # Lines follow the reviewer's reading order, not the detection order.
    texts = [line.find("p:TextEquiv/p:Unicode", NS).text for line in lines]
    assert texts == ["x² & <ok>", "Matthias Müller zu Wien"]
    assert lines[0].find("p:Coords", NS).get("points") == "10,80 210,80 210,120 10,120"
    assert lines[1].find("p:Coords", NS).get("points") == "10,20 310,20 310,60 10,60"
    # Machine text carries its confidence; corrected text has none.
    assert lines[0].find("p:TextEquiv", NS).get("conf") == "0.5000"
    assert lines[1].find("p:TextEquiv", NS).get("conf") is None
    custom = lines[1].get("custom")
    assert custom.startswith("readingOrder {index:1;}")
    assert "person {offset:0; length:15;}" in custom
    assert "Pfarr_Amt {offset:19; length:4; label:Pfarr\\u0020Amt;}" in custom


def test_page_xml_scales_geometry_to_rendered_image(tmp_path):
    project, _first, _second = make_project(tmp_path, image_size=(300, 200))
    destination = tmp_path / "export.zip"
    export_page_xml(project, destination)
    with zipfile.ZipFile(destination) as archive:
        xml = archive.read(next(n for n in archive.namelist() if n.endswith(".xml")))
    root = ElementTree.fromstring(xml)  # noqa: S314 (our own output)
    first = root.find(".//p:TextLine", NS)
    assert first.find("p:Coords", NS).get("points") == "5,10 155,10 155,30 5,30"


def test_page_xml_text_styles_and_custom_tag_names():
    custom = line_custom(0, "x2 y", [
        {"start": 1, "end": 2, "kind": "superscript"},
        {"start": 3, "end": 4, "kind": "tag", "label": "Unclear"},
    ])
    assert custom == (
        "readingOrder {index:0;} unclear {offset:3; length:1;} "
        "textStyle {offset:1; length:1; superscript:true;}"
    )
    assert tag_name("Organization") == "organization"
    assert tag_name("17. Jh.") == "tag_17_Jh"


def test_page_xml_cancel_leaves_no_file_and_missing_source_is_explained(tmp_path):
    project, _first, _second = make_project(tmp_path)
    destination = tmp_path / "export.zip"
    assert export_page_xml(project, destination, lambda _done, _total: False) == 0
    assert not destination.exists()
    assert not list(tmp_path.glob("*.partial"))

    (tmp_path / "Brief an Müller.png").unlink()
    with pytest.raises(PageExportError, match="relink"):
        export_page_xml(project, destination)


def test_page_xml_writes_baselines_when_the_detector_found_them(tmp_path):
    project, first, _second = make_project(tmp_path)
    project.add_line(
        1, 2, BoundingBox(10, 140, 300, 40), "mit Grundlinie", 0.9, [0.9], [3],
        polygon=[(10, 140), (310, 140), (310, 180), (10, 180)],
        baseline=[(12.4, 170.6), (305, 172)],
    )
    destination = tmp_path / "export.zip"
    export_page_xml(project, destination)
    with zipfile.ZipFile(destination) as archive:
        xml = archive.read(next(n for n in archive.namelist() if n.endswith(".xml")))
    root = ElementTree.fromstring(xml)  # noqa: S314 (our own output)
    lines = root.findall(".//p:TextLine", NS)
    assert [line.find("p:Baseline", NS) is None for line in lines] == [True, True, False]
    assert lines[2].find("p:Baseline", NS).get("points") == "12,171 305,172"
