# Architecture

KurrentScholar is an offline-first, layered desktop application. Qt depends on application services;
application services depend on domain interfaces; adapters implement PDF, segmentation, recognition,
SQLite, and export concerns. No recognition or PDF operation runs on the GUI thread.

```text
Qt UI -> processing service -> renderer -> segmenter -> recognizer
                    |                              |
                    +----------> SQLite <----------+
                                      |
                                  exporters
```

## Core boundaries

- `domain.py`: stable value objects (`BoundingBox`, `RecognitionResult`, confidence and review states).
- `document_processing`: bounded PDF/image decoding and page selection.
- `segmentation`: two line detectors behind one protocol. `KrakenSegmenter` runs kraken's default
  `blla` baseline model and returns each line's outline and baseline; it is imported lazily because
  loading kraken takes seconds. `ProjectionSegmenter`, the OpenCV projection detector, detects
  independent ink-density peaks, separates them at projection valleys, and derives connected extents
  within each line region; it remains for Intel Macs (no kraken) and for projects it segmented.
  `segmenter_class` chooses per project: existing lines keep their detector, new or re-segmented
  projects use kraken where installed.
- `recognition`: pinned model manifest/installer and TrOCR adapter. The adapter
  accepts only a line image, loads with `local_files_only=True` and `use_safetensors=True`, and uses
  autoregressive decoder caching without changing model weights or decoding strategy.
- `projects`: schema-versioned SQLite. `machine_text` and model scores are never overwritten when
  `corrected_text` changes. Writes use transactions, WAL, foreign keys, and incremental commits.
  `lines.reading_order` is the detector's region number and identifies a line when a page is resumed;
  `lines.position` is the reviewer-editable reading order used for display and exports.
- `annotations`: character-range annotations (superscript, subscript, highlights, tags) and their shared
  rendering, so the line list, editor, and exports name tags identically.
- `exports`: representations are derived from stored provenance and escape spreadsheet formula cells.
- `ui`: presentation and worker coordination; it contains no model logic.

## Architectural decisions

### ADR-001: SQLite project files

SQLite provides atomic local writes, recovery after interruption, migrations, and portable inspection.
Original documents remain external by default and are identified by path and SHA-256. A future package
operation may copy them only after explicit authorization.

### ADR-002: model files remain separate

The Windows installer is kept manageable and redistribution simple. An explicit wizard downloads one
pinned revision and a manifest excludes `.bin`, optimizer, and trainer files. Ordinary inference is
strictly local afterward.

### ADR-003: segmentation is replaceable

The first shippable backend used OpenCV projection peaks and valleys. kraken's learned baseline detector
(pinned, with its bundled `blla` model) replaced it for new projects once it built and passed the frozen
smoke test on Windows and Apple Silicon; Intel Macs keep the OpenCV detector because kraken needs a newer
PyTorch than is published for them. Every line retains a bounding box and can be reprocessed
individually. Detector names and versions are stored in the project; incompatible results require an
explicit backed-up reset instead of ordinal reuse, and an application update never switches the
detector of a project that already has lines.

### ADR-004: confidence is evidence, not accuracy

Generation transition probabilities are stored as raw token evidence. Threshold labels are provisional.
Human edits never receive invented model scores. Word highlighting is withheld unless tokenizer offsets
provide defensible alignment; current UI highlights lines.

## Threat model

Inputs are untrusted. Render one page at a time, bound DPI/page ranges/image dimensions, use parameterized
SQL, reject unsafe export destinations, avoid document text in logs, and never load remote Python code.
Model download is the only built-in network path and is initiated by the user.

## Schema evolution

`PRAGMA user_version` records the schema version. Migrations are forward-only and transactional, run in
sequence (1 → 2 → 3), and are preceded by one recovery copy in the original schema. A newer project version
is rejected with a useful error instead of being silently modified.

