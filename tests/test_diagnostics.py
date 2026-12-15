from __future__ import annotations

import logging
import time

from kurrentscholar.diagnostics import GuiWatchdog, exception_details


def test_exception_details_does_not_require_source_lookup():
    try:
        raise RuntimeError("pipeline failure")
    except RuntimeError as error:
        details = exception_details(error)

    assert "RuntimeError: pipeline failure" in details
    assert "test_exception_details_does_not_require_source_lookup" in details


def test_gui_watchdog_records_thread_stacks(caplog):
    caplog.set_level(logging.CRITICAL, logger="KurrentScholar.watchdog")
    watchdog = GuiWatchdog(timeout_seconds=0.03, check_interval=0.01)
    watchdog.start()
    try:
        deadline = time.monotonic() + 1
        while "GUI event loop has not responded" not in caplog.text and time.monotonic() < deadline:
            time.sleep(0.01)
    finally:
        watchdog.stop()

    assert "GUI event loop has not responded" in caplog.text
    assert "Thread" in caplog.text


def test_clean_exit_replaces_only_handled_windows_reports(tmp_path, monkeypatch):
    import faulthandler

    from kurrentscholar import diagnostics

    monkeypatch.setattr(diagnostics, "default_log_dir", lambda: tmp_path)
    monkeypatch.setattr(diagnostics, "_crash_stream", None)
    monkeypatch.setattr(faulthandler, "enable", lambda *args, **kwargs: None)
    monkeypatch.setattr(faulthandler, "disable", lambda: None)
    crash_log = tmp_path / diagnostics.CRASH_LOG_FILE_NAME
    crash_log.write_text("earlier session: Fatal Python error: kept\n", encoding="utf-8")

    diagnostics.configure_crash_logging()
    diagnostics._crash_stream.write(
        "Windows fatal exception: code 0x8001010d\n\nThread 0x1 (most recent call first):\n"
        '  File "app.py", line 1 in main\n'
        "Windows fatal exception: code 0x8001010d\n\n"
    )
    assert diagnostics.finish_crash_logging_after_clean_exit() == 2
    text = crash_log.read_text(encoding="utf-8")
    assert text.startswith("earlier session: Fatal Python error: kept\n")
    assert "Windows fatal exception" not in text
    assert "2 handled Windows exception report(s) removed" in text

    # A genuine fatal report in the same session is never removed.
    monkeypatch.setattr(diagnostics, "_crash_stream", None)
    diagnostics.configure_crash_logging()
    diagnostics._crash_stream.write(
        "Windows fatal exception: code 0x8001010d\n\nFatal Python error: Segmentation fault\n"
    )
    assert diagnostics.finish_crash_logging_after_clean_exit() == 0
    assert "Fatal Python error: Segmentation fault" in crash_log.read_text(encoding="utf-8")
