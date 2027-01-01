"""Command-line interface for Song Sprite GIF."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from . import __version__
from .diversity import evaluate_diversity, format_diversity_text, load_profiles_from_paths
from .errors import ContractError, SongSpriteError
from .models import (
    DEFAULT_MAX_OPAQUE_COLORS,
    MAX_PALETTE_ENTRIES,
    STRATEGY_AI,
    STRATEGY_DETERMINISTIC,
    SpriteAsset,
)
from .quality import assess_quality
from .renderer import DEFAULT_PREVIEW_SCALE
from .service import SongSpriteService
from .storage import DEFAULT_ASSETS_DIR, AssetStore
from .validation import validate_asset

_MISSING = object()


def _max_colors_argument(text: str) -> int:
    try:
        value = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("must be an integer") from exc
    if not 1 <= value <= MAX_PALETTE_ENTRIES:
        raise argparse.ArgumentTypeError(f"must be between 1 and {MAX_PALETTE_ENTRIES}")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="song-sprite",
        description="Turn song titles and optional artists into animated pixel-art GIFs.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--assets-dir",
        default=_MISSING,
        help="Approved sprite library directory (default: assets/sprites).",
    )
    subparsers = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    context = subparsers.add_parser(
        "context", help="Resolve offline song context for authoring or review."
    )
    context.add_argument("title")
    context.add_argument("--artist")
    context.add_argument("--metadata", help="Optional cached-research JSON file to merge.")
    context.add_argument("--json", action="store_true", help="Print the context package as JSON.")

    validate = subparsers.add_parser(
        "validate", help="Technically validate a sprite JSON file and show quality metrics."
    )
    validate.add_argument("asset")
    validate.add_argument("--max-colors", type=_max_colors_argument, default=DEFAULT_MAX_OPAQUE_COLORS)
    validate.add_argument("--json", action="store_true")

    preview = subparsers.add_parser(
        "preview", help="Validate a sprite JSON file and render enlarged nearest-neighbour previews."
    )
    preview.add_argument("asset")
    preview.add_argument("--out", help="Output directory (default: output/previews/<asset-id>).")
    preview.add_argument("--scale", type=int, default=DEFAULT_PREVIEW_SCALE)
    preview.add_argument("--max-colors", type=_max_colors_argument, default=DEFAULT_MAX_OPAQUE_COLORS)

    approve = subparsers.add_parser(
        "approve", help="Validate and permanently store an approved sprite in the library."
    )
    approve.add_argument("asset")
    approve.add_argument(
        "--replace",
        action="store_true",
        help="Explicit permission to replace an existing approved sprite for the same song.",
    )
    approve.add_argument("--max-colors", type=_max_colors_argument, default=DEFAULT_MAX_OPAQUE_COLORS)

    author = subparsers.add_parser(
        "author", help="Author a staged sprite JSON file (deterministic strategy)."
    )
    author.add_argument("title")
    author.add_argument("--artist")
    author.add_argument(
        "--strategy",
        choices=("deterministic", STRATEGY_AI),
        default="deterministic",
        help="Authoring strategy (AI-assisted authoring happens in the coding agent workflow).",
    )
    author.add_argument("--out", help="Staging file path (default: output/staging/<asset-id>/sprite.json).")
    author.add_argument("--metadata", help="Optional cached-research JSON file to merge.")
    author.add_argument(
        "--history",
        action="append",
        default=[],
        metavar="PATH",
        help="Sprite file/directory of recent artwork used for diversity-aware motif selection (repeatable).",
    )
    author.add_argument("--max-colors", type=_max_colors_argument, default=DEFAULT_MAX_OPAQUE_COLORS)

    generate = subparsers.add_parser(
        "generate", help="Reuse an approved sprite (or author deterministically) and render its GIF."
    )
    generate.add_argument("title")
    generate.add_argument("--artist")
    generate.add_argument(
        "--strategy",
        choices=("ai_assisted", "deterministic"),
        default=STRATEGY_AI,
        help="Used only when no approved sprite exists yet (default: ai_assisted).",
    )
    generate.add_argument("--out", default="output", help="Output root directory (default: output).")
    generate.add_argument("--scale", type=int, default=DEFAULT_PREVIEW_SCALE)
    generate.add_argument("--metadata", help="Optional cached-research JSON for new deterministic assets.")
    generate.add_argument(
        "--history",
        action="append",
        default=[],
        metavar="PATH",
        help="Recent artwork used for diversity-aware motif selection when authoring (repeatable).",
    )
    generate.add_argument("--max-colors", type=_max_colors_argument, default=DEFAULT_MAX_OPAQUE_COLORS)
    generate.add_argument("--json", action="store_true", help="Print the render manifest as JSON.")

    batch = subparsers.add_parser(
        "batch", help="Generate GIFs for a JSON list of songs and write a batch manifest."
    )
    batch.add_argument("songs", help="JSON file: [{\"title\": ..., \"artist\": ...}, ...].")
    batch.add_argument(
        "--strategy",
        choices=("ai_assisted", "deterministic"),
        default=STRATEGY_AI,
        help="Used only for songs without an approved sprite (default: ai_assisted).",
    )
    batch.add_argument("--out", default="output", help="Output root directory (default: output).")
    batch.add_argument("--scale", type=int, default=DEFAULT_PREVIEW_SCALE)
    batch.add_argument("--max-colors", type=_max_colors_argument, default=DEFAULT_MAX_OPAQUE_COLORS)

    list_cmd = subparsers.add_parser("list", help="List approved sprites in the library.")
    list_cmd.add_argument("--json", action="store_true")

    diversity = subparsers.add_parser(
        "diversity",
        help="Evaluate animation and subject diversity across sprite files or libraries.",
    )
    diversity.add_argument(
        "paths",
        nargs="*",
        help="Sprite JSON files or directories (default: the approved library).",
    )
    diversity.add_argument("--json", action="store_true")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    assets_dir = DEFAULT_ASSETS_DIR if args.assets_dir is _MISSING else args.assets_dir
    service = SongSpriteService(store=AssetStore(assets_dir))

    try:
        if args.command == "context":
            return _cmd_context(service, args)
        if args.command == "validate":
            return _cmd_validate(args)
        if args.command == "preview":
            return _cmd_preview(service, args)
        if args.command == "approve":
            return _cmd_approve(service, args)
        if args.command == "author":
            return _cmd_author(service, args)
        if args.command == "generate":
            return _cmd_generate(service, args)
        if args.command == "batch":
            return _cmd_batch(service, args)
        if args.command == "list":
            return _cmd_list(service, args)
        if args.command == "diversity":
            return _cmd_diversity(args, assets_dir)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except SongSpriteError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    parser.error(f"Unknown command: {args.command}")  # pragma: no cover
    return 2


def _cmd_context(service: SongSpriteService, args: argparse.Namespace) -> int:
    context = service.resolve_context(args.title, args.artist, args.metadata)
    if args.json:
        print(json.dumps(context.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(context.format_text())
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    try:
        asset = SpriteAsset.load(args.asset)
    except ContractError as exc:
        if args.json:
            print(
                json.dumps(
                    {
                        "path": str(args.asset),
                        "valid": False,
                        "issues": [{"code": "contract", "message": str(exc), "location": ""}],
                        "quality": None,
                    },
                    indent=2,
                    ensure_ascii=False,
                )
            )
        else:
            print(f"INVALID: {exc}")
        return 1

    result = validate_asset(asset, max_opaque_colors=args.max_colors)
    quality = assess_quality(asset) if result.is_valid else None

    if args.json:
        payload = {
            "path": str(args.asset),
            "valid": result.is_valid,
            "issues": [
                {"code": issue.code, "message": issue.message, "location": issue.location}
                for issue in result.issues
            ],
            "quality": quality.to_dict() if quality else None,
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif result.is_valid and quality is not None:
        print(
            f"VALID: {asset.song.display_name()} | {asset.authoring_strategy} | "
            f"{asset.width}x{asset.height} | animation={asset.animation.type} "
            f"({asset.animation.frame_count} frames, {asset.animation.timing_summary()})"
        )
        print(quality.format_text())
    else:
        print(f"INVALID: {args.asset}")
        for issue in result.issues:
            location = f" ({issue.location})" if issue.location else ""
            print(f"  - [{issue.code}]{location} {issue.message}")
    return 0 if result.is_valid else 1


def _cmd_preview(service: SongSpriteService, args: argparse.Namespace) -> int:
    result = service.preview_file(
        args.asset,
        out_dir=args.out,
        scale=args.scale,
        max_opaque_colors=args.max_colors,
    )
    print(f"Rendered previews for: {result.asset.song.display_name()}")
    print(f"  Enlarged preview:  {result.preview_path}")
    print(f"  Frame sheet:       {result.contact_sheet_path}")
    if result.gif_path is not None:
        print(f"  Animation preview: {result.gif_path}")
    print(f"  Animation:         {result.asset.animation.type}, {result.frame_count} frames, "
          f"{result.asset.animation.timing_summary()}")
    print(result.quality.format_text())
    print("Inspect both PNG files before approving: technical validity is not visual quality.")
    return 0


def _cmd_approve(service: SongSpriteService, args: argparse.Namespace) -> int:
    _asset, quality = service.validate_file(args.asset, max_opaque_colors=args.max_colors)
    stored = service.approve(
        args.asset, replace=args.replace, max_opaque_colors=args.max_colors
    )
    print(f"Approved and stored: {stored.path}")
    print(quality.format_text())
    return 0


def _cmd_author(service: SongSpriteService, args: argparse.Namespace) -> int:
    recent = load_profiles_from_paths(args.history) if args.history else []
    result = service.author(
        args.title,
        args.artist,
        strategy=args.strategy,
        out_path=args.out,
        metadata_path=args.metadata,
        max_opaque_colors=args.max_colors,
        recent=recent,
    )
    print(f"Staged {result.asset.authoring_strategy} sprite: {result.path}")
    print(f"  Subject:   {result.asset.visual_subject}")
    if result.asset.design is not None:
        print(
            f"  Design:    {result.asset.design.subject_category} / "
            f"{result.asset.design.animation_family} / {result.asset.design.primary_motion}"
        )
    print(f"  Animation: {result.asset.animation.type}, {result.asset.animation.frame_count} frames, "
          f"{result.asset.animation.timing_summary()}")
    print(result.quality.format_text())
    quoted = f'"{result.path}"'
    print(f"Next: song-sprite validate {quoted}")
    print(f"      song-sprite preview {quoted}")
    print(f"      song-sprite approve {quoted}")
    return 0


def _cmd_generate(service: SongSpriteService, args: argparse.Namespace) -> int:
    recent = load_profiles_from_paths(args.history) if args.history else []
    result = service.generate(
        args.title,
        args.artist,
        strategy=args.strategy,
        out_root=args.out,
        scale=args.scale,
        metadata_path=args.metadata,
        max_opaque_colors=args.max_colors,
        recent=recent,
    )
    if args.json:
        print(json.dumps(result.render.manifest, indent=2, ensure_ascii=False))
        return 0

    action = "Reused approved sprite" if result.reused else "Authored and approved new sprite"
    print(f"{action}: {result.asset.song.display_name()}")
    print(f"  Authoring strategy: {result.asset.authoring_strategy}")
    print(f"  Subject:            {result.asset.visual_subject}")
    print(f"  Stored asset:       {result.stored_path}")
    print(f"  GIF:                {result.render.gif_path}")
    print(f"  Enlarged preview:   {result.render.preview_path}")
    print(f"  Frame sheet:        {result.render.contact_sheet_path}")
    print(f"  Manifest:           {result.render.manifest_path}")
    print(
        f"  Animation:          {result.asset.animation.type}, "
        f"{result.asset.animation.frame_count} frames, "
        f"{result.asset.animation.timing_summary()} (verified after reopening)"
    )
    quality = result.render.manifest["quality"]
    if quality["findings"]:
        print("  Advisory findings:")
        for finding in quality["findings"]:
            print(f"    - {finding}")
    return 0


def _cmd_batch(service: SongSpriteService, args: argparse.Namespace) -> int:
    result = service.batch(
        args.songs,
        strategy=args.strategy,
        out_root=args.out,
        scale=args.scale,
        max_opaque_colors=args.max_colors,
    )
    for entry in result.entries:
        label = f"{entry.title}" + (f" - {entry.artist}" if entry.artist else "")
        if entry.status == "ok":
            reused = "reused" if entry.reused else "new"
            print(f"OK    {label} -> {entry.gif} ({reused})")
        else:
            print(f"ERROR {label}: {entry.error}")
    print(
        f"Batch complete: {result.succeeded} succeeded, {result.failed} failed. "
        f"Manifest: {result.manifest_path}"
    )
    return 0 if result.failed == 0 else 1


def _cmd_list(service: SongSpriteService, args: argparse.Namespace) -> int:
    stored = service.list_assets()
    if args.json:
        payload = [
            {
                "asset_id": item.asset_id,
                "path": str(item.path),
                "song": item.asset.song.to_dict(),
                "authoring_strategy": item.asset.authoring_strategy,
                "visual_subject": item.asset.visual_subject,
                "confidence": item.asset.confidence,
                "canvas": {"width": item.asset.width, "height": item.asset.height},
                "animation": item.asset.animation.to_dict(),
            }
            for item in stored
        ]
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    if not stored:
        print(f"No approved sprites in {service.store.root}.")
        return 0
    print(f"Approved sprites in {service.store.root}:")
    for item in stored:
        asset = item.asset
        print(
            f"  - {asset.song.display_name()} [{asset.authoring_strategy}] "
            f"{asset.animation.type}, {asset.animation.frame_count} frames | {item.path}"
        )
    return 0


def _cmd_diversity(args: argparse.Namespace, default_library: str) -> int:
    paths = list(args.paths) or [default_library]
    profiles = load_profiles_from_paths(paths)
    report = evaluate_diversity(profiles)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(format_diversity_text(report))
    return 0
