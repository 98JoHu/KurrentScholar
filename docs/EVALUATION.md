# Evaluation methodology

The upstream model cards report line-level results on their own collections. Those figures measure the
recognizer on correctly cut lines; they do not measure this application's line detection, other archives,
Sütterlin, earlier hands, damage, or the editorial review workflow. KurrentScholar therefore provides three
transparent ways to measure accuracy on material you choose.

## Two text files

`kurrentscholar-evaluate reference.txt hypothesis.txt` computes Levenshtein distance twice:

- CER uses Python Unicode code points, including whitespace and punctuation, with no normalization.
- WER uses `str.split()` whitespace-delimited tokens, preserving case and punctuation attached to words.
- For both, `rate = (substitutions + insertions + deletions) / reference units`.
- Empty-reference rate is 0 for an empty hypothesis and 1 for a nonempty hypothesis.

The utility reports substitutions, insertions, deletions, distance, denominator, and rate.

## Verified lines of a project

`kurrentscholar-evaluate --project research.ksproj` (or **Evaluate corrections** in the application)
evaluates only lines explicitly marked verified. For corrected verified lines, the correction is the
reference and the immutable machine output is the hypothesis. A verified line that needed no edit is an
exact reference. Unverified edits are excluded so an interrupted correction cannot silently enter the
ground truth. The report includes aggregate CER/WER, exact-line rate, and the same metrics grouped by the
provisional model-score labels. Lines the detector missed entirely are not visible to this measure.

## Whole pages against PAGE XML ground truth

`kurrentscholar-evaluate --pages FOLDER` runs KurrentScholar's own line detector and recognizer on page
images that have a PAGE XML transcription: a Transkribus or eScriptorium export, or KurrentScholar's own
PAGE XML export after the lines were verified. XML files are read from `FOLDER/page` (the Transkribus
layout) or `FOLDER`, and images are located through each file's `imageFilename`. The report gives two
results per page and in total:

- **recognizer**: the recognition model on the ground-truth line outlines, cut as rectangles. This is
  comparable to a model card's line-level CER on the same material.
- **pipeline**: KurrentScholar's line detector followed by the recognizer, as a user experiences it.
  Each detected line is assigned to the ground-truth line it overlaps most (rasterized outlines; at least
  30 % of either outline). Several detections on one ground-truth line are joined left to right and
  reported as split lines. Ground-truth lines without a detection count as deleted text and are reported
  as missed lines. Detections that overlap no ground-truth line count as inserted text, so lines that the
  ground truth left untranscribed count against the pipeline.

Options: `--model KEY` selects an installed recognition model (default: the default model), `--detector
auto|opencv|kraken` the line detector (default: the one new projects use), and `--pipeline-only` skips
the recognizer-only pass. No text normalization is applied; report any normalization you add separately.

Results must name the material, the model and revision, the detector, and whether the material may have
been part of the model's training data. Pages from a model's training collections give optimistic
recognizer figures; the comparison between detectors on the same pages remains fair. Pages that are
rotated by 90° are outside what either detector handles and should be reported separately.

## Calibration

Before confidence calibration, acquire reusable ground truth with provenance, divide writers/documents
into disjoint calibration and test sets, and plot error prevalence against stored line score. Select
thresholds only on calibration data; publish reliability diagrams, coverage, sample sizes, confidence
intervals, and final untouched test results. Record hardware, software/model revisions, generation
parameters, processing time, and segmentation backend. Never infer calibration from the upstream CER.
