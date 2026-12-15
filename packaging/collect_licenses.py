"""Collect the licence texts of every runtime dependency for the packaged application.

Run from a PyInstaller spec (or directly) in the build environment:

    python packaging/collect_licenses.py build/licenses

Only KurrentScholar's runtime dependency closure is collected, evaluated for the current
platform, so build tools such as PyInstaller or pytest are not listed. Distributions
whose wheels ship no licence file receive the standard text of their declared licence
from ``packaging/licenses``.
"""

from __future__ import annotations

import importlib.metadata as metadata
import re
import shutil
import sys
from pathlib import Path

from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

HERE = Path(__file__).resolve().parent
ROOT_DISTRIBUTION = "kurrentscholar"
LICENSE_FILE = re.compile(r"(^|/)(LICEN[CS]E|COPYING|NOTICE|AUTHORS)[^/]*$", re.IGNORECASE)
# Wheels that declare a licence but ship no licence file, or ship only an unrelated one.
SUPPLIED_TEXTS = {
    "pyside6": ["LGPL-3.0.txt", "GPL-3.0.txt"],
    "pyside6-addons": ["LGPL-3.0.txt", "GPL-3.0.txt"],
    "pyside6-essentials": ["LGPL-3.0.txt", "GPL-3.0.txt"],
    "shiboken6": ["LGPL-3.0.txt", "GPL-3.0.txt"],
    "safetensors": ["Apache-2.0.txt"],
    "tokenizers": ["Apache-2.0.txt"],
}
QT_NOTE = """\
Qt for Python (PySide6, shiboken6) and the Qt libraries it contains are used under the
GNU Lesser General Public License version 3 (texts in this folder). KurrentScholar loads
them as separate, unmodified shared libraries (Qt*.dll / Qt*.framework / *.pyd / *.so in
the application folder), so they can be replaced with compatible builds. Source code:
https://download.qt.io/official_releases/QtForPython/ and https://code.qt.io/.
"""


def runtime_distributions(root: str = ROOT_DISTRIBUTION) -> list[metadata.Distribution]:
    environment = default_environment()
    pending = [canonicalize_name(root)]
    seen: dict[str, metadata.Distribution] = {}
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        try:
            distribution = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            continue
        seen[name] = distribution
        for line in distribution.requires or []:
            requirement = Requirement(line)
            marker_environment = {**environment, "extra": ""}
            if requirement.marker and not requirement.marker.evaluate(marker_environment):
                continue
            pending.append(canonicalize_name(requirement.name))
    seen.pop(canonicalize_name(root), None)
    return sorted(seen.values(), key=lambda item: canonicalize_name(item.metadata["Name"]))


def declared_license(distribution: metadata.Distribution) -> str:
    meta = distribution.metadata
    expression = meta.get("License-Expression")
    if expression:
        return expression
    declared = (meta.get("License") or "").strip()
    if declared and "\n" not in declared and len(declared) <= 80:
        return declared
    classifiers = [
        value.split("::")[-1].strip()
        for value in meta.get_all("Classifier") or []
        if value.startswith("License ::")
    ]
    return "; ".join(classifiers) or "see licence files"


def collect(destination: Path) -> Path:
    destination = Path(destination)
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir(parents=True)
    index = [
        "Third-party software included in KurrentScholar",
        "================================================",
        "",
        "Each folder holds the licence and notice files of one component.",
        "",
    ]
    for distribution in runtime_distributions():
        name = canonicalize_name(distribution.metadata["Name"])
        folder = destination / f"{name}-{distribution.version}"
        folder.mkdir()
        copied = []
        for file in distribution.files or []:
            text = str(file).replace("\\", "/")
            if not LICENSE_FILE.search(text) or "LicenseRef-Qt-Commercial" in text:
                continue
            source = Path(distribution.locate_file(file))
            if source.is_file():
                target = folder / text.replace("/", "__")
                shutil.copyfile(source, target)
                copied.append(target.name)
        for supplied in SUPPLIED_TEXTS.get(name, []):
            shutil.copyfile(HERE / "licenses" / supplied, folder / supplied)
            copied.append(supplied)
        if name in {"pyside6", "pyside6-essentials", "pyside6-addons", "shiboken6"}:
            (folder / "QT_LGPL_NOTE.txt").write_text(QT_NOTE, encoding="utf-8")
            copied.append("QT_LGPL_NOTE.txt")
        if not copied:
            raise SystemExit(
                f"No licence text found for {name} {distribution.version}; add one to "
                "packaging/licenses and SUPPLIED_TEXTS before building a release."
            )
        index.append(f"{name} {distribution.version}: {declared_license(distribution)}")
        index.extend(f"    {folder.name}/{item}" for item in sorted(copied))
    (destination / "README.txt").write_text("\n".join(index) + "\n", encoding="utf-8")
    return destination


if __name__ == "__main__":
    print(collect(Path(sys.argv[1] if len(sys.argv) > 1 else "build/licenses")))
