"""Pytest hooks for tools & release contract tests."""

from __future__ import annotations

import os


def pytest_runtest_makereport(item, call):
    """Surface exact assertion messages in GitHub Actions check-run annotations."""
    if call.when in ("setup", "call", "teardown") and call.excinfo is not None:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            summary = str(call.excinfo.getrepr(style="short")).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            path, line, _ = item.location
            file_rel = str(path).replace("\\", "/")
            line_no = (line or 0) + 1
            print(f"\n::error file={file_rel},line={line_no},title={item.nodeid}::{summary[:1500]}")
