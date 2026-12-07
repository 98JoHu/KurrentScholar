# Third-party notices

This source project is MIT-licensed, but bundled distributions contain independent components. Their
licenses remain in force. Every Windows and macOS build includes the license and notice files of each
bundled runtime component, collected from the exact build environment by
[`packaging/collect_licenses.py`](packaging/collect_licenses.py); open them with **Help > Third-party
licences**. The table below summarizes the principal components.

| Component | Purpose | License/source |
|---|---|---|
| TrOCR Kurrent (`dh-unibe/trocr-kurrent`) | Default handwriting recognition checkpoint | MIT; Jonas Widmer and Tobias Hodel, Digital Humanities, University of Bern; DOI 10.57967/hf/0442 |
| Early Kurrent (`dh-unibe/trocr-kurrent-XVI-XVII`) | Optional 16th–18th-century handwriting checkpoint | MIT; Jonas Widmer, Anna Funk, Christa Schneider and Tobias Hodel, Digital Humanities, University of Bern; DOI 10.57967/hf/0441 |
| Broad Kurrent (`dh-unibe/trocr-german-kurrent-xvi-xix-from-kurrent-v2`) | Experimental comparison checkpoint | MIT; Digital Humanities, University of Bern model card |
| PySide6 / Qt 6 | Desktop UI | LGPL-3.0, used as separate replaceable shared libraries; LGPL-3.0 and GPL-3.0 texts and source locations are bundled |
| PyTorch | Local tensor inference | BSD-3-Clause |
| Transformers, Hugging Face Hub, safetensors | Model loading/download | Apache-2.0 |
| pypdfium2 / PDFium | PDF rendering | Apache-2.0 / BSD-style upstream notices |
| kraken (`blla` default segmentation model) | Neural line detection (not on Intel Macs) | Apache-2.0; https://kraken.re |
| OpenCV | Image processing/segmentation | Apache-2.0 |
| Pillow | Image decoding | HPND |
| python-docx | Word export | MIT |
| openpyxl | Excel export | MIT |

No model weights are committed or embedded in the installers. The user explicitly downloads only the
pinned safetensors runtime files, together with each model's own LICENSE and model card. This file is an
engineering inventory maintained by the developers, not legal advice.

