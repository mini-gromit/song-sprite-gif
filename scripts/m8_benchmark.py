#!/usr/bin/env python3
"""Generate the M8 representative artwork benchmark and preview gallery.

Reads ``fixtures/m8_benchmark_songs.json``, authors deterministic native 16x16
animations with the current engine into a *temporary* library (never the
approved ``assets/sprites`` library), renders verified GIFs, and builds:

- ``output/m8_benchmark/after/<asset-id>/...`` (GIF, preview, frames, manifest)
- ``output/m8_benchmark/after/gallery.html`` (browsable local gallery)
- ``output/m8_benchmark/after/contact_sheet.png`` (review contact sheet)
- ``output/m8_benchmark/after/benchmark_results.json`` (structured evaluation)

If a pre-M8 snapshot exists at ``output/m8_benchmark/before/summary.json`` it is
included in the results document for before/after comparison.
"""

from __future__ import annotations

import argparse
import html
import json
import shutil
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from song_sprite_gif.animation import generate_frames
from song_sprite_gif.context import SongContextResolver
from song_sprite_gif.diversity import evaluate_diversity, format_diversity_text, profile_for_asset
from song_sprite_gif.motifs import build_motif
from song_sprite_gif.planner import plan_deterministic
from song_sprite_gif.renderer import frame_to_rgba, render_preview_image
from song_sprite_gif.service import SongSpriteService
from song_sprite_gif.storage import AssetStore


def _font(size: int):
    for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _contact_sheet(records: list[dict], out_path: Path) -> tuple[int, int]:
    title_font = _font(15)
    small_font = _font(11)
    row_h = 178
    width = 1120
    gap = 10
    columns = 2
    rows = (len(records) + columns - 1) // columns
    sheet = Image.new("RGB", (width, gap + rows * (row_h + gap)), (26, 28, 40))
    draw = ImageDraw.Draw(sheet)
    for index, record in enumerate(records):
        col = index % columns
        row = index // columns
        x = gap + col * (width // columns)
        y = gap + row * (row_h + gap)
        card_w = width // columns - gap * 2
        draw.rounded_rectangle((x, y, x + card_w, y + row_h), radius=10, fill=(38, 41, 58))
        draw.text((x + 10, y + 8), record["title"][:46], font=title_font, fill=(255, 255, 255))
        draw.text((x + 10, y + 28), record["artist"][:52] if record["artist"] else "", font=small_font, fill=(168, 176, 204))
        subject = record["visual_subject"]
        action = record["action"]
        for line_index, chunk in enumerate(_wrap(subject, 46)[:2]):
            draw.text((x + 10, y + 46 + line_index * 13), chunk, font=small_font, fill=(220, 228, 248))
        for line_index, chunk in enumerate(_wrap(action, 46)[:2]):
            draw.text((x + 10, y + 74 + line_index * 13), chunk, font=small_font, fill=(160, 200, 220))
        draw.text(
            (x + 10, y + 104),
            f"{record['motif_id']} · {record['design']['animation_family']} · {record['design']['primary_motion']}",
            font=small_font,
            fill=(255, 208, 110),
        )
        # All-frames contact sheet tile
        frames_img = Image.open(record["frames_path"]).convert("RGB")
        frames_img.thumbnail((330, 150), Image.Resampling.NEAREST)
        sheet.paste(frames_img, (x + 10, y + 122))
        # Enlarged preview at nearest-neighbor
        preview_img = Image.open(record["preview_path"]).convert("RGB").resize((112, 112), Image.Resampling.NEAREST)
        sheet.paste(preview_img, (x + 360, y + 30))
        # Actual 16x16 output embedded at multiple of 1x is shown as a literal size marker
        native_img = Image.open(record["preview_path"]).convert("RGBA").resize((16, 16), Image.Resampling.NEAREST)
        checker = Image.new("RGB", (16, 16), (222, 225, 235))
        pixels = checker.load()
        for cy in range(16):
            for cx in range(16):
                if ((cx // 2) + (cy // 2)) % 2:
                    pixels[cx, cy] = (186, 190, 204)
        checker.paste(native_img, (0, 0), native_img)
        sheet.paste(checker, (x + 486, y + 34))
        draw.text((x + 478, y + 54), "16x16", font=small_font, fill=(168, 176, 204))
        draw.text(
            (x + 360, y + 148),
            f"{record['frame_count']} frames · {record['cycle_duration_ms']} ms",
            font=small_font,
            fill=(168, 176, 204),
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="PNG")
    return sheet.size


def _wrap(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _gallery_html(records: list[dict]) -> str:
    cards = []
    for record in records:
        rel = record["output_dir"]
        frames = "".join(
            f"<figure><img src='{rel}/{html.escape(record['frame_files'][i])}' width='96' height='96' style='image-rendering:pixelated'><figcaption>{name} · {duration} ms</figcaption></figure>"
            for i, (name, duration) in enumerate(zip(record["frame_names"], record["frame_durations_ms"]))
        )
        design = record["design"]
        cards.append(
            f"""
      <article class='card'>
        <header>
          <h2>{html.escape(record['title'])}</h2>
          <p class='artist'>{html.escape(record['artist'] or 'Unknown artist')}</p>
        </header>
        <div class='media'>
          <figure class='hero'><img src='{rel}/{html.escape(record['gif_file'])}' width='160' height='160' alt='Animated 16x16 GIF'><figcaption>Animated GIF (scaled ×10)</figcaption></figure>
          <figure class='native'><img src='{rel}/{html.escape(record['gif_file'])}' width='16' height='16' alt='Actual 16x16 native size'><figcaption>Actual 16×16</figcaption></figure>
          <figure><img src='{rel}/{html.escape(record['preview_file'])}' width='128' height='128' alt='Enlarged nearest-neighbor preview'><figcaption>Enlarged nearest-neighbor</figcaption></figure>
        </div>
        <p class='subject'><strong>Subject:</strong> {html.escape(record['visual_subject'])}</p>
        <p class='action'><strong>Animation:</strong> {html.escape(record['action'])}</p>
        <p class='meta'><span>{html.escape(design['subject_category'])}</span><span>{html.escape(design['animation_family'])}</span><span>{html.escape(design['primary_motion'])}</span>{f"<span>+{html.escape(design['secondary_motion'])}</span>" if design.get('secondary_motion') else ''}{f"<span>env: {html.escape(design['environment_motion'])}</span>" if design.get('environment_motion') else ''}<span>loop: {html.escape(design['loop_behavior'])}</span><span>{record['frame_count']} frames · {record['cycle_duration_ms']} ms</span><span>{record['quality']['opaque_colors']} colours</span><span>{round(record['quality']['occupancy']*100)}% canvas</span></p>
        <p class='sequence'>{html.escape(design.get('frame_sequence') or '')}</p>
        <div class='frames'>{frames}</div>
        <p class='path'>Asset: <code>{html.escape(rel)}</code></p>
      </article>"""
        )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Yoto Studio M8 artwork benchmark</title>
<style>
  body {{ font-family: 'Segoe UI', system-ui, sans-serif; background:#1b1d2b; color:#eef1ff; margin:0; padding:24px; }}
  h1 {{ margin:0 0 4px; font-size:24px; }}
  .lead {{ color:#aab3d6; max-width:980px; }}
  .grid {{ display:grid; grid-template-columns: repeat(auto-fill, minmax(500px, 1fr)); gap:18px; margin-top:18px; }}
  .card {{ background:#262a3d; border:1px solid #363b57; border-radius:14px; padding:16px; }}
  .card h2 {{ margin:0; font-size:17px; }}
  .artist {{ margin:2px 0 10px; color:#9ea8cc; font-size:13px; }}
  .media {{ display:flex; gap:12px; align-items:flex-end; flex-wrap:wrap; }}
  figure {{ margin:0; text-align:center; }}
  figcaption {{ font-size:11px; color:#9ea8cc; margin-top:4px; width:96px; }}
  .hero figcaption {{ width:160px; }}
  .native {{ background:repeating-conic-gradient(#dee1eb 0% 25%, #babecd 0% 50%) 50% / 8px 8px; padding:4px; border-radius:6px; }}
  img {{ image-rendering: pixelated; }}
  .subject, .action, .sequence {{ font-size:13px; margin:8px 0 0; }}
  .action {{ color:#c6d8ff; }}
  .sequence {{ color:#9ea8cc; font-size:12px; }}
  .meta {{ display:flex; flex-wrap:wrap; gap:6px; margin:10px 0 0; }}
  .meta span {{ font-size:11px; padding:2px 7px; border-radius:999px; background:#333955; color:#dbe3ff; }}
  .frames {{ display:flex; gap:6px; flex-wrap:wrap; margin-top:10px; }}
  .frames figure img {{ background:repeating-conic-gradient(#dee1eb 0% 25%, #babecd 0% 50%) 50% / 8px 8px; border-radius:4px; }}
  .path {{ font-size:11px; color:#7f89ae; margin:10px 0 0; word-break:break-all; }}
</style>
</head>
<body>
  <h1>Yoto Studio — M8 artwork benchmark</h1>
  <p class='lead'>Native 16×16 animated pixel art generated deterministically from the current artwork engine for {len(records)} representative songs. The actual-size 16×16 GIF is the primary quality reference; enlarged views are nearest-neighbor only.</p>
  <div class='grid'>
    {''.join(cards)}
  </div>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fixture", type=Path, default=REPO_ROOT / "fixtures" / "m8_benchmark_songs.json")
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "output" / "m8_benchmark" / "after")
    parser.add_argument("--scale", type=int, default=8)
    args = parser.parse_args(argv)

    out_root: Path = args.out
    if out_root.exists():
        shutil.rmtree(out_root)
    out_root.mkdir(parents=True, exist_ok=True)
    songs = json.loads(args.fixture.read_text(encoding="utf-8"))
    library_dir = Path(tempfile.mkdtemp(prefix="m8_benchmark_library_"))
    try:
        service = SongSpriteService(store=AssetStore(library_dir))
        batch = service.batch(args.fixture, strategy="deterministic", out_root=out_root, scale=args.scale)
        batch_manifest = json.loads(batch.manifest_path.read_text(encoding="utf-8"))
        from song_sprite_gif.models import SpriteAsset

        records: list[dict] = []
        profiles = []
        recent_profiles = []
        resolver = SongContextResolver()
        for entry, song in zip(batch_manifest["songs"], songs):
            if entry["status"] != "ok":
                raise SystemExit(f"Benchmark song failed: {song['title']}: {entry.get('error')}")
            folder = out_root / entry["output_dir"]
            manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            animation = manifest["animation"]
            design = manifest["design"] or {}
            asset_path = library_dir / entry["asset_id"] / "sprite.json"
            asset = SpriteAsset.load(asset_path)
            context = resolver.resolve(song["title"], song.get("artist"))
            plan = plan_deterministic(context, recent_profiles)
            motif = build_motif(plan.template_id)
            profile = profile_for_asset(asset, key=entry["asset_id"])
            profiles.append(profile)
            recent_profiles.append(profile)
            frame_names = [f.name for f in asset.frames] or ["base"]
            frame_files = []
            frame_dir = folder / "frame_pngs"
            frame_dir.mkdir(exist_ok=True)
            for frame_index, frame in enumerate(generate_frames(asset)):
                frame_img = render_preview_image(frame_to_rgba(asset, frame.grid), 4)
                frame_name = f"frame_{frame_index + 1}.png"
                frame_img.save(frame_dir / frame_name, format="PNG")
                frame_files.append(f"frame_pngs/{frame_name}")
            durations = animation["frame_durations_ms"] or [animation["frame_duration_ms"]] * animation["frame_count"]
            records.append(
                {
                    "title": song["title"],
                    "artist": song.get("artist"),
                    "asset_id": entry["asset_id"],
                    "output_dir": entry["output_dir"],
                    "motif_id": plan.template_id,
                    "visual_subject": manifest["asset"]["visual_subject"],
                    "action": motif.action,
                    "gif_file": Path(entry["gif"]).name,
                    "preview_file": Path(entry["preview"]).name,
                    "frames_file": Path(entry["frames_preview"]).name,
                    "frames_path": str(folder / Path(entry["frames_preview"]).name),
                    "preview_path": str(folder / Path(entry["preview"]).name),
                    "frame_count": animation["frame_count"],
                    "cycle_duration_ms": sum(durations),
                    "frame_durations_ms": durations,
                    "frame_names": frame_names,
                    "frame_files": frame_files,
                    "animation": animation,
                    "design": design,
                    "quality": manifest["quality"],
                    "manifest_path": entry["manifest"],
                }
            )
        diversity = evaluate_diversity(profiles)
        results = {
            "song_count": len(records),
            "records": records,
            "diversity": diversity,
            "diversity_summary": format_diversity_text(diversity),
        }
        before_summary = REPO_ROOT / "output" / "m8_benchmark" / "before" / "summary.json"
        if before_summary.is_file():
            results["before_summary"] = json.loads(before_summary.read_text(encoding="utf-8"))
        (out_root / "benchmark_results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        (out_root / "gallery.html").write_text(_gallery_html(records), encoding="utf-8")
        sheet_size = _contact_sheet(records, out_root / "contact_sheet.png")
        print(f"Generated {len(records)} benchmark sprites in {out_root}")
        print(f"Contact sheet: {out_root / 'contact_sheet.png'} {sheet_size}")
        print(f"Gallery:       {out_root / 'gallery.html'}")
        print(format_diversity_text(diversity))
        return 0
    finally:
        shutil.rmtree(library_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
