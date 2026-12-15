import hashlib
import json

from kurrentscholar.constants import ModelSpec
from kurrentscholar.recognition.model_manager import ModelManager


def make_spec(sizes, checksum="unused"):
    return ModelSpec(
        key="test",
        display_name="Test model",
        model_id="example/test-model",
        revision="abc123",
        doi=None,
        license="MIT",
        file_sizes=sizes,
        safetensors_sha256=checksum,
        max_new_tokens=42,
    )


def test_model_status_requires_all_files_sizes_and_revision(tmp_path):
    sizes = {"config.json": 3, "model.safetensors": 5}
    spec = make_spec(sizes)
    manager = ModelManager(tmp_path, spec)
    assert not manager.status().installed
    for name, size in sizes.items():
        (tmp_path / name).write_bytes(b"x" * size)
    (tmp_path / "kurrentscholar-model.json").write_text(
        json.dumps({"model_id": spec.model_id, "revision": spec.revision}), encoding="utf-8"
    )
    assert not manager.status().installed
    (tmp_path / "kurrentscholar-model.json").write_text(
        json.dumps({
            "model_id": spec.model_id,
            "revision": spec.revision,
            "model_safetensors_sha256": spec.safetensors_sha256,
        }),
        encoding="utf-8",
    )
    assert manager.status().installed
    (tmp_path / "config.json").write_bytes(b"wrong")
    status = manager.status()
    assert not status.installed
    assert status.invalid_files == ("config.json",)


def test_install_retries_then_verifies_and_writes_manifest(tmp_path, monkeypatch):
    contents = {"config.json": b"cfg", "model.safetensors": b"safe"}
    sizes = {name: len(value) for name, value in contents.items()}
    checksum = hashlib.sha256(contents["model.safetensors"]).hexdigest()
    spec = make_spec(sizes, checksum)
    import kurrentscholar.recognition.model_manager as model_manager_module

    monkeypatch.setattr(model_manager_module.time, "sleep", lambda _seconds: None)
    attempts = []

    def snapshot_download(**_kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            raise ConnectionError("temporary network failure")
        for name, value in contents.items():
            (tmp_path / name).write_bytes(value)

    import huggingface_hub

    monkeypatch.setattr(huggingface_hub, "snapshot_download", snapshot_download)
    manager = ModelManager(tmp_path, spec)
    monkeypatch.setattr(manager, "check_disk_space", lambda: True)
    messages = []
    manager.install(messages.append)
    assert len(attempts) == 2
    assert manager.status().installed
    assert any("retrying" in message for message in messages)



def _owned_folder(root, revision, model_id="example/withdrawn", size=7):
    folder = root / revision
    folder.mkdir(parents=True)
    (folder / "model.safetensors").write_bytes(b"x" * size)
    (folder / "kurrentscholar-model.json").write_text(
        json.dumps({"model_id": model_id, "revision": revision}), encoding="utf-8"
    )
    return folder


def test_unused_downloads_lists_only_withdrawn_models_with_own_manifest(tmp_path):
    from kurrentscholar.constants import DEFAULT_MODEL
    from kurrentscholar.recognition import remove_unused_download, unused_downloads

    withdrawn = _owned_folder(tmp_path, "12fd25f77366fa6b3b4b768ec3050bf629380bac")
    current = _owned_folder(tmp_path, DEFAULT_MODEL.revision, DEFAULT_MODEL.model_id)
    foreign = tmp_path / "someone-elses-folder"
    foreign.mkdir()
    (foreign / "data.bin").write_bytes(b"keep")
    mismatched = _owned_folder(tmp_path, "abc")
    (mismatched / "kurrentscholar-model.json").write_text(
        json.dumps({"model_id": "x", "revision": "other"}), encoding="utf-8"
    )
    (tmp_path / ".cache").mkdir()

    found = unused_downloads(tmp_path)
    assert [item.path for item in found] == [withdrawn]
    assert found[0].model_id == "example/withdrawn"
    assert found[0].size > 7

    remove_unused_download(found[0], tmp_path)
    assert not withdrawn.exists()
    assert current.exists() and foreign.exists() and mismatched.exists()


def test_remove_unused_download_refuses_current_or_outside_folders(tmp_path):
    import pytest

    from kurrentscholar.constants import DEFAULT_MODEL
    from kurrentscholar.recognition import UnusedDownload, remove_unused_download

    current = _owned_folder(tmp_path / "models", DEFAULT_MODEL.revision, DEFAULT_MODEL.model_id)
    outside = _owned_folder(tmp_path / "elsewhere", "old")
    for folder in (current, outside):
        with pytest.raises(OSError):
            remove_unused_download(UnusedDownload(folder, "x", 1), tmp_path / "models")
        assert folder.exists()


def test_catalog_models_credit_their_developers():
    from kurrentscholar.constants import EARLY_KURRENT_MODEL, LEGACY_MODEL, MODEL_CATALOG

    assert all(spec.authors and spec.year for spec in MODEL_CATALOG)
    assert "Jonas Widmer and Tobias Hodel" in LEGACY_MODEL.credit
    assert "Anna Funk" in EARLY_KURRENT_MODEL.authors
    assert LEGACY_MODEL.citation.endswith("https://doi.org/10.57967/hf/0442")
    assert LEGACY_MODEL.url.endswith(f"/tree/{LEGACY_MODEL.revision}")
