import csv
import json
import sqlite3

from kurrentscholar.domain import BoundingBox, ReviewStatus
from kurrentscholar.exports import (
    export_csv,
    export_docx,
    export_json,
    export_text,
    export_xlsx,
)
from kurrentscholar.projects import ProjectDatabase


def make_project(tmp_path):
    source = tmp_path / "source.bin"
    source.write_bytes(b"source")
    path = tmp_path / "research.ksproj"
    project = ProjectDatabase(path, create=True)
    project.set_document(source, 1)
    project.upsert_page(1, 1000, 1500, 300)
    line_id = project.add_line(1, 0, BoundingBox(10, 20, 300, 40), "=machine", 0.7, [0.7], [42])
    return path, project, line_id


def test_project_preserves_machine_output_and_history(tmp_path):
    path, project, line_id = make_project(tmp_path)
    project.correct_line(line_id, "Korrektur äöü")
    project.set_review_status(line_id, ReviewStatus.VERIFIED)
    project.close()
    with ProjectDatabase(path) as reopened:
        line = reopened.lines()[0]
        assert line.machine_text == "=machine"
        assert line.display_text == "Korrektur äöü"
        assert line.review_status == "verified"


def test_v1_project_migrates_annotations_and_deskew_columns_transactionally(tmp_path):
    path = tmp_path / "legacy.ksproj"
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        PRAGMA user_version=1;
        CREATE TABLE project_info (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO project_info VALUES ('schema_version', '1');
        CREATE TABLE pages (
          page_number INTEGER PRIMARY KEY, width INTEGER NOT NULL, height INTEGER NOT NULL,
          dpi INTEGER NOT NULL, rotation INTEGER NOT NULL DEFAULT 0,
          segmentation_status TEXT NOT NULL DEFAULT 'pending', segmentation_error TEXT,
          processed_at TEXT
        );
        CREATE TABLE lines (
          id INTEGER PRIMARY KEY, page_number INTEGER NOT NULL, reading_order INTEGER NOT NULL,
          x INTEGER NOT NULL, y INTEGER NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL,
          machine_text TEXT NOT NULL DEFAULT '', corrected_text TEXT, confidence REAL,
          token_probabilities_json TEXT NOT NULL DEFAULT '[]', token_ids_json TEXT NOT NULL DEFAULT '[]',
          review_status TEXT NOT NULL DEFAULT 'unreviewed', notes TEXT NOT NULL DEFAULT '',
          truncated INTEGER NOT NULL DEFAULT 0, recognition_error TEXT,
          created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        INSERT INTO pages VALUES (1, 1000, 1500, 300, 0, 'segmented', NULL, 'now');
        INSERT INTO lines VALUES (
          1, 1, 0, 10, 20, 300, 40, 'legacy text', NULL, .8,
          '[]', '[]', 'unreviewed', '', 0, NULL, 'now', 'now'
        );
        """
    )
    connection.commit()
    connection.close()

    with ProjectDatabase(path) as project:
        assert project.connection.execute("PRAGMA user_version").fetchone()[0] == 3
        assert project.info()["schema_version"] == "3"
        assert project.page(1)["deskew_angle"] == 0
        assert project.line(1).position == 0
        assert project.line(1).annotations == []
        assert project.line(1).polygon == []
    backup = tmp_path / "legacy.schema-v1-backup.ksproj"
    assert backup.is_file()
    connection = sqlite3.connect(backup)
    assert connection.execute("PRAGMA user_version").fetchone()[0] == 1
    connection.close()


def test_identical_edit_is_not_added_to_history(tmp_path):
    _, project, line_id = make_project(tmp_path)
    assert not project.correct_line(line_id, "=machine")
    assert project.connection.execute("SELECT COUNT(*) FROM correction_history").fetchone()[0] == 0
    assert project.correct_line(line_id, "corrected")
    assert not project.correct_line(line_id, "corrected")
    assert project.connection.execute("SELECT COUNT(*) FROM correction_history").fetchone()[0] == 1
    project.close()


def test_reprocessing_does_not_replace_machine_or_human_text(tmp_path):
    _, project, line_id = make_project(tmp_path)
    project.correct_line(line_id, "human reading")
    project.add_line(1, 0, BoundingBox(20, 30, 400, 50), "new machine", 0.99, [0.99], [7])
    line = project.line(line_id)
    assert line.machine_text == "=machine"
    assert line.display_text == "human reading"
    assert line.bbox == BoundingBox(10, 20, 300, 40)
    project.close()


def test_project_creation_requires_explicit_overwrite(tmp_path):
    path, project, _ = make_project(tmp_path)
    project.close()
    import pytest

    with pytest.raises(FileExistsError):
        ProjectDatabase(path, create=True)
    replacement = ProjectDatabase(path, create=True, overwrite=True)
    assert replacement.document() is None
    assert replacement.lines() == []
    replacement.close()


def test_project_backup_and_transcription_reset_preserve_source(tmp_path):
    path, project, line_id = make_project(tmp_path)
    project.correct_line(line_id, "human reading")
    project.set_review_status(line_id, ReviewStatus.VERIFIED)
    summary = project.transcription_summary()
    assert summary == {"line_count": 1, "corrected_count": 1, "reviewed_count": 1}

    backup_path = tmp_path / "research.before-resegment.ksproj"
    project.backup_to(backup_path)
    project.reset_transcription()

    assert project.document() is not None
    assert project.lines() == []
    with ProjectDatabase(backup_path) as backup:
        assert backup.line(line_id).display_text == "human reading"
    project.close()


def test_exports_are_utf8_structured_and_csv_safe(tmp_path):
    _, project, line_id = make_project(tmp_path)
    project.correct_line(
        line_id,
        "H2O Straße",
        [
            {"start": 1, "end": 2, "kind": "subscript"},
            {"start": 4, "end": 10, "kind": "tag", "label": "Place", "color": "#C9DDF7"},
        ],
    )
    project.set_info({"model_id": "example/model", "model_revision": "pinned-revision"})
    text = tmp_path / "out.txt"
    data = tmp_path / "out.json"
    table = tmp_path / "out.csv"
    word = tmp_path / "out.docx"
    excel = tmp_path / "out.xlsx"
    export_text(project, text)
    export_json(project, data)
    export_csv(project, table)
    export_docx(project, word)
    export_xlsx(project, excel)
    assert "high_uncertainty" in text.read_text("utf-8")
    payload = json.loads(data.read_text("utf-8"))
    assert payload["lines"][0]["machine_text"] == "=machine"
    assert payload["provenance"]["model_id"] == "example/model"
    assert payload["provenance"]["model_revision"] == "pinned-revision"
    assert payload["lines"][0]["annotations"][0]["kind"] == "subscript"
    with table.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))
    assert rows[1][3] == "'=machine"
    assert rows[1][12] == "Place: Straße"
    assert word.stat().st_size > 0
    from docx import Document

    word_document = Document(word)
    assert any(run.font.subscript for paragraph in word_document.paragraphs for run in paragraph.runs)
    # The tag's name follows the tagged word itself.
    assert any("Straße[Place]" in paragraph.text for paragraph in word_document.paragraphs)
    assert payload["lines"][0]["tags"] == [
        {"label": "Place", "text": "Straße", "start": 4, "end": 10}
    ]
    from openpyxl import load_workbook

    workbook = load_workbook(excel, read_only=True, data_only=False)
    assert workbook.sheetnames == ["Transcription", "Summary", "Provenance"]
    assert workbook["Transcription"]["D2"].value == "'=machine"
    assert workbook["Transcription"]["F2"].value == "H2O Straße"
    assert workbook["Transcription"]["O2"].value == "Place: Straße"
    assert workbook["Provenance"]["B6"].value == project.document()["sha256"]
    workbook.close()
    import zipfile

    with zipfile.ZipFile(excel) as package:
        worksheet_xml = package.read("xl/worksheets/sheet1.xml").decode("utf-8")
        table_xml = package.read("xl/tables/table1.xml").decode("utf-8")
    assert "<autoFilter" not in worksheet_xml
    assert "<autoFilter" in table_xml
    assert 't="inlineStr"></c>' not in worksheet_xml
    project.close()


def test_relink_accepts_only_the_same_source_bytes(tmp_path):
    _, project, _ = make_project(tmp_path)
    moved = tmp_path / "moved-source.bin"
    moved.write_bytes(b"source")
    project.relink_document(moved)
    assert project.document()["source_path"] == str(moved.resolve())
    different = tmp_path / "different.bin"
    different.write_bytes(b"different")
    import pytest

    with pytest.raises(ValueError, match="checksum"):
        project.relink_document(different)
    project.close()



def test_v2_project_gains_editable_reading_order_with_backup(tmp_path):
    path, project, line_id = make_project(tmp_path)
    second = project.add_line(1, 1, BoundingBox(10, 80, 300, 40), "zweite", 0.9, [], [])
    project.close()
    # Recreate the layout written by KurrentScholar 1.1.x (schema 2, no position column).
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        DROP INDEX idx_lines_page_position;
        ALTER TABLE lines DROP COLUMN position;
        PRAGMA user_version=2;
        UPDATE project_info SET value='2' WHERE key='schema_version';
        """
    )
    connection.close()

    with ProjectDatabase(path) as migrated:
        assert migrated.connection.execute("PRAGMA user_version").fetchone()[0] == 3
        assert [(line.id, line.position) for line in migrated.lines()] == [(line_id, 0), (second, 1)]
    backup = tmp_path / "research.schema-v2-backup.ksproj"
    connection = sqlite3.connect(backup)
    assert connection.execute("PRAGMA user_version").fetchone()[0] == 2
    connection.close()


def test_reading_order_can_be_changed_restored_and_survives_resumed_transcription(tmp_path):
    path, project, first = make_project(tmp_path)
    second = project.add_line(1, 1, BoundingBox(10, 80, 300, 40), "Randnotiz", 0.9, [], [])
    third = project.add_line(1, 2, BoundingBox(400, 80, 300, 40), "Haupttext", 0.9, [], [])

    project.set_line_order(1, [first, third, second])
    assert [line.id for line in project.lines(1)] == [first, third, second]
    assert [line.position for line in project.lines(1)] == [0, 1, 2]
    assert project.line_order_changed(1)
    # The detector's numbering is untouched, so re-running the page still matches lines.
    assert project.line(third).reading_order == 2

    # A line transcribed after the change (e.g. after cancelling) is appended.
    fourth = project.add_line(1, 3, BoundingBox(10, 140, 300, 40), "vierte", 0.9, [], [])
    # A partial order (list shown before the fourth line arrived) keeps later lines after it.
    project.set_line_order(1, [third, first, second])
    assert [line.id for line in project.lines(1)] == [third, first, second, fourth]

    import pytest

    with pytest.raises(ValueError):
        project.set_line_order(1, [first, 9999])

    table = tmp_path / "ordered.csv"
    export_csv(project, table)
    with table.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))
    assert [(row[2], row[4] or row[3]) for row in rows[1:]] == [
        ("1", "Haupttext"), ("2", "'=machine"), ("3", "Randnotiz"), ("4", "vierte"),
    ]
    text = tmp_path / "ordered.txt"
    export_text(project, text)
    assert text.read_text("utf-8").index("Haupttext") < text.read_text("utf-8").index("Randnotiz")

    project.reset_line_order(1)
    assert [line.id for line in project.lines(1)] == [first, second, third, fourth]
    assert not project.line_order_changed(1)
    project.close()


def test_tagged_lines_lists_only_lines_with_tags(tmp_path):
    _, project, line_id = make_project(tmp_path)
    other = project.add_line(1, 1, BoundingBox(10, 80, 300, 40), "ohne Markierung", 0.9, [], [])
    project.correct_line(other, "ohne Markierung", [{"start": 0, "end": 4, "kind": "highlight"}])
    project.correct_line(line_id, "Müller", [{"start": 0, "end": 6, "kind": "tag", "label": "Person"}])
    assert [line.id for line in project.tagged_lines()] == [line_id]
    project.close()


def test_word_tag_shading_respects_run_property_order(tmp_path):
    _, project, line_id = make_project(tmp_path)
    project.correct_line(line_id, "Dr. Müller", [
        {"start": 0, "end": 3, "kind": "superscript"},
        {"start": 0, "end": 10, "kind": "tag", "label": "Person"},
    ])
    word = tmp_path / "tags.docx"
    export_docx(project, word)
    from docx import Document

    paragraph = next(p for p in Document(word).paragraphs if "Dr." in p.text)
    assert "Dr. Müller[Person]" in paragraph.text
    first = paragraph.runs[0]._element.rPr
    tags = [child.tag.rsplit("}", 1)[1] for child in first]
    assert tags.index("shd") < tags.index("vertAlign")
    project.close()


def test_word_export_keeps_each_highlight_color(tmp_path):
    _, project, line_id = make_project(tmp_path)
    project.correct_line(line_id, "per mandatarium", [
        {"start": 0, "end": 3, "kind": "highlight", "color": "#AEEA9A"},
        {"start": 4, "end": 15, "kind": "highlight", "color": "#9FD3FF"},
    ])
    word = tmp_path / "highlights.docx"
    export_docx(project, word)
    from docx import Document
    from docx.oxml.ns import qn

    paragraph = next(p for p in Document(word).paragraphs if "per" in p.text)
    fills = [
        run._element.rPr.find(qn("w:shd")).get(qn("w:fill"))
        for run in paragraph.runs
        if run.text in {"per", "mandatarium"}
    ]
    assert fills == ["AEEA9A", "9FD3FF"]
    project.close()


def test_exports_credit_and_cite_the_recognition_model(tmp_path):
    from docx import Document

    from kurrentscholar.constants import LEGACY_MODEL

    _path, project, _line_id = make_project(tmp_path)
    project.set_info({"model_id": LEGACY_MODEL.model_id, "model_revision": LEGACY_MODEL.revision})
    export_json(project, tmp_path / "out.json")
    provenance = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))["provenance"]
    assert provenance["model_developers"].startswith("Jonas Widmer and Tobias Hodel")
    assert provenance["model_citation"] == LEGACY_MODEL.citation
    assert provenance["model_card"] == LEGACY_MODEL.url
    export_docx(project, tmp_path / "out.docx")
    text = "\n".join(p.text for p in Document(tmp_path / "out.docx").paragraphs)
    assert "developed by Jonas Widmer and Tobias Hodel" in text
    assert "Please cite the recognition model: " + LEGACY_MODEL.citation in text


def test_baselines_are_stored_cascade_and_stay_compatible_with_older_projects(tmp_path):
    path, project, line_id = make_project(tmp_path)
    second = project.add_line(
        1, 1, BoundingBox(10, 80, 300, 40), "zwei", 0.9, [0.9], [1],
        polygon=[(10, 80), (310, 80), (310, 120), (10, 120)],
        baseline=[(12, 110), (305, 112)],
    )
    assert project.line(second).baseline == [(12.0, 110.0), (305.0, 112.0)]
    assert project.line(line_id).baseline == []
    assert [line.baseline for line in project.lines()] == [[], [(12.0, 110.0), (305.0, 112.0)]]
    project.reset_transcription()
    assert project.connection.execute("SELECT COUNT(*) FROM line_baselines").fetchone()[0] == 0
    project.close()

    # A schema-3 project written by 1.1.5 has no baseline table; opening adds it.
    connection = sqlite3.connect(path)
    connection.execute("DROP TABLE line_baselines")
    connection.commit()
    connection.close()
    with ProjectDatabase(path) as reopened:
        assert reopened.connection.execute("PRAGMA user_version").fetchone()[0] == 3
        assert reopened.lines() == []
        reopened.upsert_page(1, 1000, 1500, 300)
        new_id = reopened.add_line(
            1, 0, BoundingBox(1, 2, 30, 4), "x", None, [], [], baseline=[(1, 5), (30, 5)]
        )
        assert reopened.line(new_id).baseline == [(1.0, 5.0), (30.0, 5.0)]


def test_pages_without_lines_lists_failed_pages_in_order(tmp_path):
    from kurrentscholar.projects import ProjectDatabase

    source = tmp_path / "scan.pdf"
    source.write_bytes(b"%PDF")
    project = ProjectDatabase(tmp_path / "pages.ksproj", create=True)
    project.set_document(source, 4)
    project.upsert_page(3, 100, 100, 300, status="segmentation_failed", error="none found")
    project.upsert_page(1, 100, 100, 300, status="segmentation_failed", error="none found")
    project.upsert_page(2, 100, 100, 300)
    assert project.pages_without_lines() == [1, 3]
