"""Zero-dependency downloader for official W.A.S.A.T. twin .iki avatars (assets-twins-v1)."""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

DEFAULT_RELEASE_TAG = "assets-twins-v1"
DEFAULT_GITHUB_REPO = "wasat-project/WASAT"
REPO_ROOT = Path(__file__).resolve().parents[1]
OFFICIAL_AVATAR_DIR = REPO_ROOT / "frontend" / "public" / "assets" / "avatar" / "official"


@dataclass(frozen=True)
class OfficialAvatarAsset:
    """Manifest entry for a single official .iki model distributed via GitHub Releases."""

    filename: str
    display_name: str
    sha256: str
    expected_bytes: int


OFFICIAL_AVATAR_MANIFEST: tuple[OfficialAvatarAsset, ...] = (
    OfficialAvatarAsset(
        filename="castor.iki",
        display_name="Castor（姊姊）",
        sha256="12d3f58691b8d63463d9e4548f457d9f174eb51fae7417c42d8dcf3b682f8884",
        expected_bytes=11_286_934,
    ),
    OfficialAvatarAsset(
        filename="pollux.iki",
        display_name="Pollux（妹妹）",
        sha256="cd475ccea95f9f8d54c2af8613cd7613a0151e70ff5fbd3469bf655f38f03b8f",
        expected_bytes=11_514_874,
    ),
)


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Compute lowercase hexadecimal SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest().lower()


def verify_asset_checksum(file_path: Path, expected_sha256: str) -> bool:
    """Return True if file_path exists and matches expected_sha256 (case-insensitive)."""
    return file_path.is_file() and compute_sha256(file_path) == expected_sha256.strip().lower()


def build_asset_url(
    filename: str,
    *,
    repo: str = DEFAULT_GITHUB_REPO,
    tag: str = DEFAULT_RELEASE_TAG,
    base_url: str | None = None,
) -> str:
    """Construct the download URL for an official avatar file."""
    if base_url and base_url.strip():
        return f"{base_url.strip().rstrip('/')}/{filename}"
    clean_repo = repo.strip().strip("/") or DEFAULT_GITHUB_REPO
    clean_tag = tag.strip() or DEFAULT_RELEASE_TAG
    return f"https://github.com/{clean_repo}/releases/download/{clean_tag}/{filename}"


def download_asset(
    asset: OfficialAvatarAsset,
    *,
    target_dir: Path = OFFICIAL_AVATAR_DIR,
    repo: str = DEFAULT_GITHUB_REPO,
    tag: str = DEFAULT_RELEASE_TAG,
    base_url: str | None = None,
    force: bool = False,
    timeout: float = 60.0,
) -> str:
    """Download and SHA-256 verify one official asset atomically via a .part temp file."""
    target_dir.mkdir(parents=True, exist_ok=True)
    final_path = target_dir / asset.filename
    if not force and verify_asset_checksum(final_path, asset.sha256):
        return "skipped"

    url = build_asset_url(asset.filename, repo=repo, tag=tag, base_url=base_url)
    part_path = target_dir / f"{asset.filename}.part"
    req = urllib.request.Request(url, headers={"User-Agent": "WASAT-Avatar-Downloader/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp, part_path.open("wb") as out:
            while buf := resp.read(256 * 1024):
                out.write(buf)
        actual_hash = compute_sha256(part_path)
        if actual_hash != asset.sha256.lower():
            part_path.unlink(missing_ok=True)
            raise ValueError(f"SHA-256 mismatch for {asset.filename}: expected {asset.sha256}, got {actual_hash}")
        part_path.replace(final_path)
        return "downloaded"
    except Exception:
        part_path.unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for downloading W.A.S.A.T. official Castor & Pollux .iki assets."""
    parser = argparse.ArgumentParser(description="Download official W.A.S.A.T. twin .iki avatars.")
    parser.add_argument("--repo", default=os.environ.get("WASAT_ASSETS_REPO", DEFAULT_GITHUB_REPO))
    parser.add_argument("--tag", default=os.environ.get("WASAT_ASSETS_TAG", DEFAULT_RELEASE_TAG))
    parser.add_argument("--base-url", default=os.environ.get("WASAT_ASSETS_BASE_URL", ""))
    parser.add_argument("--target-dir", default=str(OFFICIAL_AVATAR_DIR))
    parser.add_argument("--force", action="store_true", help="Re-download even if checksum matches.")
    args = parser.parse_args(argv)

    target_dir = Path(args.target_dir)
    for asset in OFFICIAL_AVATAR_MANIFEST:
        try:
            status = download_asset(
                asset,
                target_dir=target_dir,
                repo=args.repo,
                tag=args.tag,
                base_url=args.base_url or None,
                force=args.force,
            )
            label = "已存在且校驗通過（跳過）" if status == "skipped" else "下載並校驗完成"
            print(f"[OK] {asset.display_name} ({asset.filename}): {label}")
        except (urllib.error.URLError, ValueError, OSError) as exc:
            print(f"[ERR] {asset.display_name} ({asset.filename}) 失敗: {exc}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
