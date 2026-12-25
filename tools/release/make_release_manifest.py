"""Generate Alfred Windows release artifact manifest and SHA256SUMS.txt.

Reads product name and version from desktop/src-tauri/tauri.conf.json as the
single source of truth (never hardcodes version strings).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
TAURI_CONF = ROOT / "desktop/src-tauri/tauri.conf.json"
DEFAULT_MANIFEST = ROOT / "desktop/src-tauri/target/release/release-manifest.json"
DEFAULT_CHECKSUMS = ROOT / "desktop/src-tauri/target/release/SHA256SUMS.txt"


def load_release_identity(conf_path: Path = TAURI_CONF) -> tuple[str, str]:
    """Read (productName, version) from the canonical Tauri config."""
    conf = json.loads(conf_path.read_text(encoding="utf-8"))
    product = str(conf["productName"]).strip()
    version = str(conf["version"]).strip()
    if not product or not version:
        raise ValueError(f"Missing productName/version in {conf_path}")
    return product, version


def installer_path(product: str, version: str, root: Path = ROOT) -> Path:
    return (
        root
        / "desktop/src-tauri/target/release/bundle/nsis"
        / f"{product}_{version}_x64-setup.exe"
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def git_commit(root: Path = ROOT) -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return os.environ.get("GITHUB_SHA", "unknown")


def file_entry(path: Path, root: Path = ROOT) -> dict[str, object]:
    if not path.exists():
        raise FileNotFoundError(path)
    return {
        "path": str(path.relative_to(root)).replace("\\", "/"),
        "filename": path.name,
        "sha256": sha256(path),
        "size": path.stat().st_size,
    }


def format_checksums(entries: list[dict[str, object]]) -> str:
    """Format standard `sha256sum`-compatible lines (`<HEX>  <filename>`)."""
    lines = [f"{entry['sha256']}  {entry['filename']}" for entry in entries]
    return "\n".join(lines) + "\n"


def sidecar_path(root: Path = ROOT) -> Path:
    """Resolve the built backend sidecar across local and clean CI runner layouts."""
    candidates = (
        root / "desktop/src-tauri/target/release/alfred-backend.exe",
        root / "desktop/src-tauri/binaries/alfred-backend-x86_64-pc-windows-msvc.exe",
    )
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def build_manifest(root: Path = ROOT, conf_path: Path | None = None) -> dict[str, object]:
    product, version = load_release_identity(conf_path or (root / "desktop/src-tauri/tauri.conf.json"))
    return {
        "product": product,
        "version": version,
        "git_commit": git_commit(root),
        "target": "x86_64-pc-windows-msvc",
        "configuration": "release",
        "desktop": file_entry(root / "desktop/src-tauri/target/release/alfred-desktop.exe", root),
        "sidecar": file_entry(sidecar_path(root), root),
        "installer": file_entry(installer_path(product, version, root), root),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--checksums", type=Path, default=DEFAULT_CHECKSUMS)
    args = parser.parse_args()

    manifest = build_manifest(ROOT)
    entries = [manifest["installer"], manifest["desktop"], manifest["sidecar"]]
    checksum_text = format_checksums(entries)  # type: ignore[arg-type]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    args.checksums.parent.mkdir(parents=True, exist_ok=True)
    args.checksums.write_text(checksum_text, encoding="utf-8")

    # Also write SHA256SUMS.txt beside the NSIS installer bundle for distribution.
    nsis_checksums = (ROOT / str(manifest["installer"]["path"])).parent / "SHA256SUMS.txt"  # type: ignore[index]
    nsis_checksums.write_text(checksum_text, encoding="utf-8")

    print(args.output)
    print(args.checksums)
    print(nsis_checksums)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
