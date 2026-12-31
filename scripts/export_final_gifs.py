#!/usr/bin/env python3
"""Collect batch-rendered playlist GIFs into one ordered, human-readable folder.

Reads the song list fixture and the batch manifest written by
``song-sprite batch``, then copies every rendered GIF to the output folder as
``NN - Artist - Title.gif`` (for example
``01 - The Bluey Music Team - Chattermax.gif``).

Only standard-library modules are used, so the script runs with any Python 3.10+.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURE = REPO_ROOT / "fixtures" / "playlist_all_49.json"
DEFAULT_BATCH_DIR = REPO_ROOT / "output" / "playlist_all"
DEFAULT_OUT = REPO_ROOT / "output" / "final_gifs"


def safe_name(text: str) -> str:
    """Replace characters that are invalid in Windows/macOS/Linux filenames."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text).strip().rstrip(".")
    return cleaned or "untitled"


def export_gifs(fixture: Path, batch_dir: Path, out_dir: Path) -> list[Path]:
    """Copy GIFs from ``batch_dir`` into ``out_dir`` in fixture order.

    Returns the list of written paths. Raises ``ValueError`` with a clear
    message if the batch has not been rendered or does not match the fixture.
    """
    if not fixture.is_file():
        raise ValueError(f"Song fixture not found: {fixture}")
    manifest_path = batch_dir / "batch_manifest.json"
    if not manifest_path.is_file():
        raise ValueError(
            f"Batch manifest not found: {manifest_path}. "
            f"Run: song-sprite batch \"{fixture}\" --out \"{batch_dir}\""
        )

    songs = json.loads(fixture.read_text(encoding="utf-8"))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    entries = manifest.get("songs") or []
    if len(entries) != len(songs):
        raise ValueError(
            f"Batch manifest lists {len(entries)} song(s) but the fixture lists {len(songs)}. "
            "Re-run the batch for this fixture."
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.gif"):
        old.unlink()

    written: list[Path] = []
    for index, (song, entry) in enumerate(zip(songs, entries), start=1):
        title = song.get("title", "")
        artist = song.get("artist", "")
        if (entry.get("title"), entry.get("artist")) != (title, artist):
            raise ValueError(
                f"Track {index} mismatch: fixture has {title!r} / {artist!r} but the batch "
                f"manifest has {entry.get('title')!r} / {entry.get('artist')!r}."
            )
        if entry.get("status") != "ok" or not entry.get("gif"):
            raise ValueError(
                f"Track {index} ({title} - {artist}) did not render: {entry.get('error')}"
            )
        source = batch_dir / entry["gif"]
        if not source.is_file():
            raise ValueError(f"Rendered GIF is missing for track {index}: {source}")
        destination = out_dir / f"{index:02d} - {safe_name(artist)} - {safe_name(title)}.gif"
        shutil.copyfile(source, destination)
        written.append(destination)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fixture", type=Path, default=DEFAULT_FIXTURE, help="Ordered song list JSON.")
    parser.add_argument(
        "--batch-dir", type=Path, default=DEFAULT_BATCH_DIR, help="Folder written by song-sprite batch."
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Destination folder for the copied GIFs.")
    args = parser.parse_args(argv)

    try:
        written = export_gifs(args.fixture, args.batch_dir, args.out)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(f"Copied {len(written)} GIFs to {args.out}")
    for path in written[:3]:
        print(f"  {path.name}")
    if len(written) > 3:
        print("  ...")
        print(f"  {written[-1].name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
