"""Gate 7 distribution and release-engineering contract tests.

Verifies single-source versioning, publisher/installer metadata, brand icon
assets, checksum generation, clean-runner release workflow, and install
verification assertions.
"""

from __future__ import annotations

import json
import re
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from tools.release import make_release_manifest as manifest_mod  # noqa: E402


def _read_png_top_center_rgba(path: Path) -> tuple[int, int, int, int]:
    """Decode row 0 of an 8-bit RGBA PNG using Python stdlib only."""
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", f"not a valid PNG: {path}"
    pos = 8
    width = height = 0
    idat = bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
            assert bit_depth == 8 and color_type == 6 and interlace == 0
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    stride = width * 4
    filt = raw[0]
    row = bytearray(raw[1 : 1 + stride])
    if filt in (1, 4):  # Sub or Paeth on row 0 (above == 0, upper-left == 0)
        for i in range(4, stride):
            row[i] = (row[i] + row[i - 4]) & 0xFF
    elif filt == 3:  # Average on row 0 (above == 0)
        for i in range(4, stride):
            row[i] = (row[i] + (row[i - 4] >> 1)) & 0xFF
    x = width // 2
    # Row 0 center may sit in transparent rounded-corner border only near edges;
    # center x == width // 2 on row 0 is inside the straight top edge!
    r, g, b, a = row[x * 4 : x * 4 + 4]
    assert width >= 64 and height >= 64
    return r, g, b, a


def test_version_is_consistent_across_tauri_cargo_and_frontend():
    tauri_conf = json.loads((ROOT / "desktop/src-tauri/tauri.conf.json").read_text(encoding="utf-8"))
    pkg_json = json.loads((ROOT / "frontend/package.json").read_text(encoding="utf-8"))
    cargo_toml = (ROOT / "desktop/src-tauri/Cargo.toml").read_text(encoding="utf-8")
    m = re.search(r'^version\s*=\s*"([^"]+)"', cargo_toml, re.M)
    assert m, "version missing from desktop/src-tauri/Cargo.toml"

    assert tauri_conf["version"] == m.group(1) == pkg_json["version"]


def test_tauri_bundle_metadata_is_populated_for_distribution():
    conf = json.loads((ROOT / "desktop/src-tauri/tauri.conf.json").read_text(encoding="utf-8"))
    bundle = conf["bundle"]
    assert bundle.get("publisher") and bundle["publisher"] != "alfred"
    assert str(bundle.get("homepage", "")).startswith("https://")
    assert bundle.get("shortDescription")
    assert bundle.get("longDescription")
    assert "icons/icon.ico" in bundle.get("icon", [])
    assert bundle["windows"]["nsis"].get("installerIcon") == "icons/icon.ico"


def test_brand_icon_assets_are_present_and_use_approved_teal_palette():
    gen_src = (ROOT / "tools/generate_icons.py").read_text(encoding="utf-8")
    assert "PLACEHOLDER" not in gen_src, "Placeholder disclaimer must not remain in generate_icons.py"

    icon_dir = ROOT / "desktop/src-tauri/icons"
    for name in (
        "icon.svg",
        "icon.png",
        "icon.ico",
        "512x512.png",
        "128x128@2x.png",
        "128x128.png",
        "64x64.png",
        "32x32.png",
    ):
        path = icon_dir / name
        assert path.exists() and path.stat().st_size > 0, f"missing icon asset: {name}"

    frontend_icon = ROOT / "frontend/public/alfred-icon.png"
    assert frontend_icon.exists() and frontend_icon.stat().st_size > 0

    # Sample top-center edge of the rendered icon: teal has G and B clearly > R
    # (the retired violet placeholder had R and B >> G).
    r, g, b, a = _read_png_top_center_rgba(frontend_icon)
    assert a > 200
    assert g > r and b > r, f"expected teal brand icon, sampled RGB=({r},{g},{b})"

    svg_text = (icon_dir / "icon.svg").read_text(encoding="utf-8").lower()
    assert "#0f8484" in svg_text and "#074a4e" in svg_text


def test_release_manifest_reads_version_from_tauri_conf_not_hardcoded(tmp_path):
    src = (ROOT / "tools/release/make_release_manifest.py").read_text(encoding="utf-8")
    assert '"version": "0.1.0"' not in src
    assert "Alfred_0.1.0_x64-setup.exe" not in src

    # Build a synthetic release tree with an arbitrary version to prove dynamic resolution.
    fake_conf = tmp_path / "desktop/src-tauri/tauri.conf.json"
    fake_conf.parent.mkdir(parents=True)
    fake_conf.write_text(json.dumps({"productName": "Alfred", "version": "9.8.7"}), encoding="utf-8")

    desktop = tmp_path / "desktop/src-tauri/target/release/alfred-desktop.exe"
    sidecar = tmp_path / "desktop/src-tauri/target/release/alfred-backend.exe"
    installer = tmp_path / "desktop/src-tauri/target/release/bundle/nsis/Alfred_9.8.7_x64-setup.exe"
    for p, content in ((desktop, b"desk"), (sidecar, b"side"), (installer, b"inst")):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)

    manifest = manifest_mod.build_manifest(root=tmp_path, conf_path=fake_conf)
    assert manifest["version"] == "9.8.7"
    assert manifest["installer"]["filename"] == "Alfred_9.8.7_x64-setup.exe"
    checksums = manifest_mod.format_checksums([
        manifest["installer"],
        manifest["desktop"],
        manifest["sidecar"],
    ])
    assert f"{manifest['installer']['sha256']}  Alfred_9.8.7_x64-setup.exe" in checksums


def test_release_manifest_resolves_canonical_binaries_sidecar_on_clean_runner(tmp_path):
    fake_conf = tmp_path / "desktop/src-tauri/tauri.conf.json"
    fake_conf.parent.mkdir(parents=True)
    fake_conf.write_text(json.dumps({"productName": "Alfred", "version": "9.8.7"}), encoding="utf-8")

    desktop = tmp_path / "desktop/src-tauri/target/release/alfred-desktop.exe"
    sidecar = tmp_path / "desktop/src-tauri/binaries/alfred-backend-x86_64-pc-windows-msvc.exe"
    installer = tmp_path / "desktop/src-tauri/target/release/bundle/nsis/Alfred_9.8.7_x64-setup.exe"
    for p, content in ((desktop, b"desk"), (sidecar, b"side"), (installer, b"inst")):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)

    manifest = manifest_mod.build_manifest(root=tmp_path, conf_path=fake_conf)
    assert manifest["sidecar"]["filename"] == "alfred-backend-x86_64-pc-windows-msvc.exe"
    assert manifest["sidecar"]["path"] == "desktop/src-tauri/binaries/alfred-backend-x86_64-pc-windows-msvc.exe"


def test_verify_windows_install_script_enforces_orphan_and_process_checks():
    script = (ROOT / "tools/release/verify_windows_install.ps1").read_text(encoding="utf-8")
    assert "-ExpectStopped" in script
    assert "-ExpectRunning" in script
    assert "No orphaned alfred-backend process without desktop shell" in script
    assert "No mailbox database inside install directory" in script


def test_release_workflow_exists_and_enforces_secret_free_checksummed_build():
    wf = ROOT / ".github/workflows/release.yml"
    assert wf.exists(), "Clean-runner Windows release workflow missing"
    text = wf.read_text(encoding="utf-8")
    assert "windows-latest" in text
    assert "backend/build_sidecar.py" in text
    assert "cargo tauri build" in text
    assert "scan_release_secrets.py" in text
    assert "make_release_manifest.py" in text
    assert "SHA256SUMS.txt" in text


def test_clean_vm_lifecycle_verifier_is_wired_into_release_workflow():
    script_path = ROOT / "tools/release/verify_clean_vm_lifecycle.ps1"
    assert script_path.exists(), "Clean-VM lifecycle verifier script missing"
    script = script_path.read_text(encoding="utf-8")
    assert "$AllowCleanProfileUninstall" in script
    assert "alfred.sqlite3" in script
    assert "verify_windows_install.ps1" in script
    assert "uninstall.exe" in script

    wf_text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert "verify_clean_vm_lifecycle.ps1 -AllowCleanProfileUninstall" in wf_text
    assert "test_installer_hooks.py" in wf_text


def test_shipped_frontend_dist_has_zero_source_maps():
    dist = ROOT / "frontend/dist"
    if not dist.exists():
        return
    maps = list(dist.rglob("*.map"))
    assert maps == [], f"Source maps found in frontend/dist: {maps}"


def test_repository_governance_and_ci_contracts():
    for rel in (
        "LICENSE",
        "SECURITY.md",
        "CHANGELOG.md",
        "CONTRIBUTING.md",
        "CODE_OF_CONDUCT.md",
        ".gitattributes",
        "docs/assets/alfred-light.png",
        "docs/assets/alfred-dark.png",
        "pyproject.toml",
        "docs/decisions/README.md",
        ".github/CODEOWNERS",
        ".github/dependabot.yml",
        ".github/PULL_REQUEST_TEMPLATE.md",
        ".github/ISSUE_TEMPLATE/bug_report.yml",
        ".github/ISSUE_TEMPLATE/feature_request.yml",
        ".github/ISSUE_TEMPLATE/config.yml",
    ):
        path = ROOT / rel
        assert path.exists() and path.stat().st_size > 0, f"missing governance file: {rel}"

    ci_text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "npm --prefix frontend run build" in ci_text
    assert "ruff check backend tools" in ci_text
    assert "permissions:" in ci_text and "contents: read" in ci_text
    assert "generate_knowledge_graph.py --check" in ci_text

    dependabot_text = (ROOT / ".github/dependabot.yml").read_text(encoding="utf-8")
    assert "groups:" in dependabot_text

    release_text = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
    assert "publish-github-release:" in release_text
    assert "startsWith(github.ref, 'refs/tags/v')" in release_text
    assert "contents: write" in release_text
    assert "GH_REPO:" in release_text
    assert '-R "$GH_REPO"' in release_text
    assert "gh release create" in release_text

    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "Keep a Changelog" in changelog
    assert "AssistfAI" not in changelog


def test_governance_markdown_docs_have_zero_broken_local_links():
    link_re = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
    docs = (
        "README.md",
        "SECURITY.md",
        "CHANGELOG.md",
        "CONTRIBUTING.md",
        "CODE_OF_CONDUCT.md",
        "docs/GMAIL_SETUP.md",
        "docs/decisions/README.md",
    )
    broken: list[str] = []
    for rel in docs:
        doc_path = ROOT / rel
        text = doc_path.read_text(encoding="utf-8")
        for target in link_re.findall(text):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            clean = target.split("#", 1)[0].strip()
            if not clean:
                continue
            resolved = (doc_path.parent / clean).resolve()
            if not resolved.exists():
                broken.append(f"{rel} -> {target}")
    assert broken == [], f"Broken local markdown links found: {broken}"
