"""End-to-end service and CLI tests: authoring, approval, reuse, batch, offline."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image

from song_sprite_gif.cli import main
from song_sprite_gif.errors import (
    AssetExistsError,
    AuthoringUnavailableError,
    BatchError,
    ContractError,
    SongSpriteError,
    ValidationError,
)
from song_sprite_gif.models import STRATEGY_AI, STRATEGY_DETERMINISTIC, SongInfo
from song_sprite_gif.service import SongSpriteService
from song_sprite_gif.storage import AssetStore

from support import make_asset


def run_cli(capsys, *args):
    try:
        code = main(list(args))
    except SystemExit as exc:  # argparse usage errors / --help / --version
        code = exc.code if isinstance(exc.code, int) else 1
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def write_staged(path, asset):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(asset.to_json(), encoding="utf-8")
    return path


# ===========================================================================
# Service tests
# ===========================================================================


def test_ai_workflow_validate_preview_approve_and_reuse(service, mini_asset, tmp_path):
    staged = write_staged(tmp_path / "staging" / "mini.json", mini_asset)

    asset, quality = service.validate_file(staged)
    assert asset == mini_asset
    assert quality.ok

    preview = service.preview_file(staged, out_dir=tmp_path / "previews", scale=8)
    assert preview.preview_path == tmp_path / "previews" / "preview.png"
    assert preview.contact_sheet_path == tmp_path / "previews" / "frames.png"
    assert open(preview.preview_path, "rb").read(8) == b"\x89PNG\r\n\x1a\n"
    assert open(preview.contact_sheet_path, "rb").read(8) == b"\x89PNG\r\n\x1a\n"
    assert preview.frame_count == 4
    assert preview.frame_duration_ms == 100
    assert preview.quality.ok
    with Image.open(preview.preview_path) as image:
        assert image.size == (80, 80)
    assert service.list_assets() == []  # previews never approve or store artwork

    stored = service.approve(staged)
    assert stored.path == service.store.root / "mini-song--test-artist" / "sprite.json"
    assert stored.asset_id == "mini-song--test-artist"
    assert stored.path.read_text(encoding="utf-8") == mini_asset.to_json()
    assert sorted(p.name for p in stored.path.parent.iterdir()) == ["sprite.json"]
    assert [item.asset for item in service.list_assets()] == [mini_asset]

    out_root = tmp_path / "out"
    first = service.generate("Mini Song", "Test Artist", out_root=out_root)
    assert first.reused is True
    assert first.asset == mini_asset
    assert first.asset_id == "mini-song--test-artist"
    assert first.stored_path == stored.path
    assert first.render.gif_path == out_root / "mini-song--test-artist" / "mini-song--test-artist.gif"
    assert first.render.gif_path.is_file()
    assert first.render.preview_path.is_file()
    assert first.render.contact_sheet_path.is_file()
    manifest = json.loads(first.render.manifest_path.read_text(encoding="utf-8"))
    assert manifest["asset_reused"] is True
    assert manifest["asset"]["authoring_strategy"] == "ai_assisted"
    assert manifest["gif"]["verified"] is True
    assert manifest["gif"]["frame_count"] == 4

    gif_bytes = first.render.gif_path.read_bytes()
    manifest_bytes = first.render.manifest_path.read_bytes()

    # Second run, using normalized spelling and the default AI strategy, reuses everything.
    second = service.generate("  mini   song! ", "TEST ARTIST", out_root=out_root)
    assert second.reused is True
    assert second.asset == mini_asset
    assert second.render.gif_path.read_bytes() == gif_bytes
    assert second.render.manifest_path.read_bytes() == manifest_bytes
    assert stored.path.read_text(encoding="utf-8") == mini_asset.to_json()


def test_ai_generate_without_approved_asset_fails_with_guidance(service, tmp_path):
    out_root = tmp_path / "out"
    with pytest.raises(AuthoringUnavailableError) as excinfo:
        service.generate("Fresh Song", "New Artist", out_root=out_root)
    message = str(excinfo.value)
    assert "No approved sprite exists for 'Fresh Song - New Artist'" in message
    assert "does not invoke AI at runtime" in message
    assert "song-sprite context" in message
    assert "song-sprite validate" in message
    assert "song-sprite preview" in message
    assert "song-sprite approve" in message
    assert "song-sprite generate" in message
    assert "skills/pixel-art-authoring/SKILL.md" in message
    assert "output/staging/fresh-song--new-artist/sprite.json" in message
    assert service.list_assets() == []
    assert not (service.store.root / "fresh-song--new-artist").exists()
    assert not out_root.exists()


def test_deterministic_generate_authors_stores_then_reuses(service, tmp_path):
    out_root = tmp_path / "out"
    first = service.generate(
        "Eye of the Tiger", "Survivor", strategy=STRATEGY_DETERMINISTIC, out_root=out_root
    )
    assert first.reused is False
    assert first.asset.authoring_strategy == STRATEGY_DETERMINISTIC
    assert first.asset_id == "eye-of-the-tiger--survivor"
    assert first.asset.animation.type == "authored"
    assert first.asset.animation.frame_count == 4
    assert first.asset.animation.effective_durations() == (820, 70, 130, 70)
    assert (first.asset.width, first.asset.height) == (16, 16)
    assert first.stored_path == service.store.root / first.asset_id / "sprite.json"
    assert first.stored_path.read_text(encoding="utf-8") == first.asset.to_json()
    assert sorted(p.name for p in first.stored_path.parent.iterdir()) == ["sprite.json"]

    assert first.render.manifest["asset_reused"] is False
    assert first.render.manifest["gif"]["width"] == 16
    assert first.render.manifest["gif"]["height"] == 16
    assert first.render.manifest["gif"]["frame_count"] == 4
    assert first.render.manifest["gif"]["frame_duration_ms"] == 70
    assert first.render.manifest["gif"]["frame_durations_ms"] == [820, 70, 130, 70]
    assert first.render.manifest["gif"]["cycle_duration_ms"] == 1090
    assert first.render.manifest["gif"]["verified"] is True

    gif_bytes = first.render.gif_path.read_bytes()
    preview_bytes = first.render.preview_path.read_bytes()
    sheet_bytes = first.render.contact_sheet_path.read_bytes()
    stored_text = first.stored_path.read_text(encoding="utf-8")

    second = service.generate(
        "Eye of the Tiger", "Survivor", strategy=STRATEGY_DETERMINISTIC, out_root=out_root
    )
    assert second.reused is True
    assert second.asset == first.asset
    assert second.stored_path.read_text(encoding="utf-8") == stored_text
    assert second.render.gif_path.read_bytes() == gif_bytes
    assert second.render.preview_path.read_bytes() == preview_bytes
    assert second.render.contact_sheet_path.read_bytes() == sheet_bytes

    changed = {
        key
        for key in first.render.manifest
        if first.render.manifest[key] != second.render.manifest[key]
    }
    assert changed == {"asset_reused"}
    assert second.render.manifest["asset_reused"] is True

    # The default AI strategy still reuses the approved deterministic sprite.
    third = service.generate("Eye of the Tiger", "Survivor", out_root=out_root)
    assert third.reused is True
    assert third.asset == first.asset
    assert third.render.gif_path.read_bytes() == gif_bytes


def test_existing_approved_asset_is_never_regenerated_for_a_different_strategy(service, mini_asset, tmp_path):
    approved = replace(mini_asset, song=SongInfo("Eye of the Tiger", "Survivor"))
    staged = write_staged(tmp_path / "approved.json", approved)
    service.approve(staged)

    result = service.generate(
        "Eye of the Tiger",
        "Survivor",
        strategy=STRATEGY_DETERMINISTIC,
        out_root=tmp_path / "out",
    )
    assert result.reused is True
    assert result.asset.authoring_strategy == STRATEGY_AI
    assert result.asset.visual_subject == "Small test badge"
    assert result.asset.animation.frame_count == 4
    assert service.list_assets()[0].asset == approved


def test_approve_refuses_overwrite_unless_explicitly_allowed(service, mini_asset, tmp_path):
    version_one = mini_asset
    version_two = replace(
        mini_asset, visual_subject="Revised badge", source_rationale="Explicit replacement."
    )
    staged_one = write_staged(tmp_path / "v1.json", version_one)
    staged_two = write_staged(tmp_path / "v2.json", version_two)

    service.approve(staged_one)
    target = service.store.root / "mini-song--test-artist" / "sprite.json"
    assert target.read_text(encoding="utf-8") == version_one.to_json()

    with pytest.raises(AssetExistsError) as excinfo:
        service.approve(staged_two)
    assert "--replace" in str(excinfo.value)
    assert target.read_text(encoding="utf-8") == version_one.to_json()

    replaced = service.approve(staged_two, replace=True)
    assert replaced.asset == version_two
    assert target.read_text(encoding="utf-8") == version_two.to_json()
    assert service.list_assets()[0].asset == version_two


def test_author_stages_deterministic_assets_and_rejects_runtime_ai(service, tmp_path):
    with pytest.raises(AuthoringUnavailableError, match="performed by the coding agent"):
        service.author("Here Comes the Sun", "The Beatles", strategy=STRATEGY_AI)

    staged = service.author("Here Comes the Sun", "The Beatles", strategy=STRATEGY_DETERMINISTIC)
    expected_relative = (
        Path("output") / "staging" / "here-comes-the-sun--the-beatles" / "sprite.json"
    )
    assert staged.path == expected_relative
    assert (tmp_path / staged.path).is_file()
    assert staged.asset.authoring_strategy == STRATEGY_DETERMINISTIC
    assert staged.asset.animation.type == "authored"
    assert (staged.asset.width, staged.asset.height) == (16, 16)
    assert staged.quality.ok
    assert service.list_assets() == []  # staging is not approval

    custom = service.author(
        "Eye of the Tiger", "Survivor", strategy=STRATEGY_DETERMINISTIC, out_path=tmp_path / "custom" / "tiger.json"
    )
    assert custom.path == tmp_path / "custom" / "tiger.json"
    assert custom.asset.animation.type == "authored"
    assert (custom.asset.width, custom.asset.height) == (16, 16)

    preview = service.preview_file(staged.path, out_dir=tmp_path / "pv", scale=4)
    assert preview.frame_count == 5
    assert preview.frame_durations_ms == (140, 180, 460, 170, 170)
    assert preview.gif_path is not None and preview.gif_path.is_file()
    assert preview.gif_path.read_bytes()[:6] in (b"GIF87a", b"GIF89a")
    with Image.open(preview.preview_path) as image:
        assert image.size == (64, 64)

    stored = service.approve(staged.path)
    assert stored.asset == staged.asset
    generated = service.generate("Here Comes the Sun", "The Beatles", out_root=tmp_path / "out")
    assert generated.reused is True
    assert generated.render.gif_path.is_file()


def test_validate_and_preview_report_invalid_assets(service, mini_asset, tmp_path):
    invalid_asset = replace(mini_asset, confidence="certain")
    invalid_path = tmp_path / "invalid.json"
    invalid_path.write_text(invalid_asset.to_json(), encoding="utf-8")

    with pytest.raises(ValidationError) as excinfo:
        service.validate_file(invalid_path)
    assert any(issue.code == "invalid_confidence" for issue in excinfo.value.issues)

    preview_dir = tmp_path / "previews"
    with pytest.raises(ValidationError):
        service.preview_file(invalid_path, out_dir=preview_dir)
    assert not preview_dir.exists()

    broken = tmp_path / "broken.json"
    broken.write_text("{oops", encoding="utf-8")
    with pytest.raises(ContractError):
        service.validate_file(broken)
    with pytest.raises(ContractError):
        service.preview_file(broken, out_dir=preview_dir)

    missing = tmp_path / "missing.json"
    with pytest.raises(ContractError, match="Cannot read sprite file"):
        service.validate_file(missing)


def test_invalid_scale_does_not_author_or_store_assets(service, tmp_path):
    with pytest.raises(SongSpriteError, match="scale"):
        service.generate(
            "Eye of the Tiger", "Survivor", strategy=STRATEGY_DETERMINISTIC, scale=0, out_root=tmp_path / "out"
        )
    assert service.list_assets() == []
    assert not (tmp_path / "out").exists()


def test_batch_deterministic_then_reuses_all_songs(service, tmp_path):
    songs_path = write_json(
        tmp_path / "songs.json",
        [
            {"title": "Eye of the Tiger", "artist": "Survivor"},
            {"title": "Twinkle Twinkle Little Star", "artist": "Traditional"},
            {"title": "Mystery Melody"},
        ],
    )
    out_root = tmp_path / "batch"

    first = service.batch(songs_path, strategy=STRATEGY_DETERMINISTIC, out_root=out_root)
    assert first.succeeded == 3 and first.failed == 0
    assert len(first.entries) == 3
    assert all(entry.status == "ok" and entry.reused is False for entry in first.entries)
    assert [entry.asset_id for entry in first.entries] == [
        "eye-of-the-tiger--survivor",
        "twinkle-twinkle-little-star--traditional",
        "mystery-melody",
    ]
    assert first.manifest_path == out_root / "batch_manifest.json"
    manifest = json.loads(first.manifest_path.read_text(encoding="utf-8"))
    assert manifest["strategy"] == "deterministic"
    assert manifest["total"] == 3 and manifest["succeeded"] == 3 and manifest["failed"] == 0

    gifs = {}
    for entry in first.entries:
        gif_path = out_root / entry.gif
        assert gif_path.is_file()
        assert (out_root / entry.preview).is_file()
        assert (out_root / entry.frames_preview).is_file()
        song_manifest = json.loads((out_root / entry.manifest).read_text(encoding="utf-8"))
        assert song_manifest["asset_reused"] is False
        assert song_manifest["gif"]["verified"] is True
        gifs[entry.asset_id] = gif_path.read_bytes()

    with Image.open(out_root / first.entries[0].preview) as image:
        assert image.size == (128, 128)  # 16x16 tiger at scale 8
    with Image.open(out_root / first.entries[1].preview) as image:
        assert image.size == (128, 128)  # 16x16 star at scale 8

    # Second run: every deterministic asset already exists and is reused.
    second = service.batch(songs_path, strategy=STRATEGY_DETERMINISTIC, out_root=out_root)
    assert second.succeeded == 3 and second.failed == 0
    assert all(entry.reused is True for entry in second.entries)
    for entry in second.entries:
        assert (out_root / entry.gif).read_bytes() == gifs[entry.asset_id]
        song_manifest = json.loads((out_root / entry.manifest).read_text(encoding="utf-8"))
        assert song_manifest["asset_reused"] is True
    manifest2 = json.loads(second.manifest_path.read_text(encoding="utf-8"))
    assert manifest2["succeeded"] == 3
    assert all(entry["reused"] is True for entry in manifest2["songs"])


def test_batch_reports_per_song_errors_without_blocking_other_songs(service, mini_asset, tmp_path):
    approved = replace(
        mini_asset,
        song=SongInfo("Mini Song", "Test Artist"),
    )
    service.approve(write_staged(tmp_path / "approved.json", approved))
    songs_path = write_json(
        tmp_path / "mixed.json",
        [
            {"title": "Mini Song", "artist": "Test Artist"},
            {"title": "Missing Song", "artist": "Nobody"},
        ],
    )
    out_root = tmp_path / "mixed_out"

    result = service.batch(songs_path, strategy=STRATEGY_AI, out_root=out_root)
    assert result.succeeded == 1 and result.failed == 1
    ok_entry, error_entry = result.entries
    assert ok_entry.status == "ok" and ok_entry.reused is True
    assert ok_entry.gif == "mini-song--test-artist/mini-song--test-artist.gif"
    assert error_entry.status == "error"
    assert error_entry.error and "No approved sprite exists for 'Missing Song - Nobody'" in error_entry.error
    assert "song-sprite context" in error_entry.error
    assert not (out_root / "missing-song--nobody").exists()

    manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
    assert manifest["total"] == 2 and manifest["succeeded"] == 1 and manifest["failed"] == 1
    assert manifest["songs"][0]["status"] == "ok"
    assert manifest["songs"][1]["status"] == "error"
    assert manifest["songs"][1]["error"] == error_entry.error


@pytest.mark.parametrize(
    "content, message",
    [
        (None, "Cannot read batch file"),
        ("{not json", "not valid JSON"),
        ([], "non-empty JSON list"),
        ({"songs": []}, "non-empty JSON list"),
        ({"songs": "nope"}, "non-empty JSON list"),
        ({"something": "else"}, "non-empty JSON list"),
        (["not an object"], "must be a JSON object"),
        ([{"artist": "Nobody"}], "non-empty string 'title'"),
        ([{"title": "   "}], "non-empty string 'title'"),
        ([{"title": "Song", "artist": 5}], "string or null"),
        ([{"title": "Song", "extra": True}], "unknown field"),
    ],
)
def test_batch_input_errors_are_clear(service, tmp_path, content, message):
    path = tmp_path / "songs.json"
    if content is None:
        pass  # leave the file missing
    elif isinstance(content, str):
        path.write_text(content, encoding="utf-8")
    else:
        write_json(path, content)
    with pytest.raises(BatchError, match=message):
        service.batch(path, strategy=STRATEGY_DETERMINISTIC, out_root=tmp_path / "out")
    assert not (tmp_path / "out" / "batch_manifest.json").exists()


def test_service_rejects_unknown_strategy(service, tmp_path):
    with pytest.raises(SongSpriteError, match="Unknown authoring strategy"):
        service.generate("Mini Song", strategy="magic")
    with pytest.raises(SongSpriteError, match="Unknown authoring strategy"):
        service.author("Mini Song", strategy="magic")


def test_generate_uses_cached_metadata_for_new_deterministic_songs(service, tmp_path):
    metadata = write_json(
        tmp_path / "meta.json",
        {
            "title": "Midnight Garden",
            "verified_associations": [
                {"note": "Used as the closing theme of a stage musical.", "source": "Cached note"}
            ],
            "rationale": "Cached research identifies a stage-musical theme song association.",
            "confidence": "medium",
        },
    )
    result = service.generate(
        "Midnight Garden",
        strategy=STRATEGY_DETERMINISTIC,
        metadata_path=metadata,
        out_root=tmp_path / "out",
    )
    assert result.reused is False
    verified = [entry for entry in result.asset.provenance if entry.type == "verified"]
    assert verified and verified[0].note == "Used as the closing theme of a stage musical."
    assert verified[0].source == "Cached note"
    assert "Cached research identifies" in result.asset.notes
    assert result.stored_path.is_file()


# ===========================================================================
# CLI tests
# ===========================================================================


def test_cli_full_workflow_author_validate_preview_approve_reuse(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sprites = tmp_path / "sprites"
    base = ("--assets-dir", str(sprites))
    slug = "twinkle-twinkle-little-star--traditional"
    staged = tmp_path / "output" / "staging" / slug / "sprite.json"

    code, out, err = run_cli(
        capsys,
        *base,
        "author",
        "Twinkle Twinkle Little Star",
        "--artist",
        "Traditional",
    )
    assert code == 0, err
    assert str(staged.relative_to(tmp_path)) in out
    assert "Staged deterministic sprite" in out
    assert "6 opaque colors" in out
    assert "song-sprite preview" in out
    assert staged.is_file()
    assert not (sprites / slug / "sprite.json").exists()

    code, out, err = run_cli(capsys, *base, "validate", str(staged), "--json")
    assert code == 0, err
    payload = json.loads(out)
    assert payload["valid"] is True
    assert payload["issues"] == []
    assert payload["quality"]["opaque_colors"] == 6
    assert payload["quality"]["findings"] == []

    code, out, err = run_cli(capsys, *base, "validate", str(staged))
    assert code == 0
    assert "VALID: Twinkle Twinkle Little Star - Traditional | deterministic | 16x16" in out
    assert "animation=sparkle (8 frames, 140 ms per frame)" in out
    assert "Advisory findings: none" in out

    code, out, err = run_cli(capsys, *base, "preview", str(staged))
    assert code == 0, err
    preview_dir = tmp_path / "output" / "previews" / slug
    assert (preview_dir / "preview.png").is_file()
    assert (preview_dir / "frames.png").is_file()
    assert "Rendered previews for: Twinkle Twinkle Little Star - Traditional" in out
    assert "Inspect both PNG files before approving" in out
    with Image.open(preview_dir / "preview.png") as image:
        assert image.size == (128, 128)

    code, out, err = run_cli(
        capsys, *base, "preview", str(staged), "--out", str(tmp_path / "custom_pv"), "--scale", "4"
    )
    assert code == 0, err
    with Image.open(tmp_path / "custom_pv" / "preview.png") as image:
        assert image.size == (64, 64)
    assert (tmp_path / "custom_pv" / "frames.png").is_file()

    code, out, err = run_cli(capsys, *base, "approve", str(staged))
    assert code == 0, err
    approved = sprites / slug / "sprite.json"
    assert approved.is_file()
    assert f"Approved and stored: {approved}" in out

    code, out, err = run_cli(capsys, *base, "approve", str(staged))
    assert code == 1
    assert out == ""
    assert "already exists" in err and "--replace" in err

    code, out, err = run_cli(capsys, *base, "approve", str(staged), "--replace")
    assert code == 0, err

    code, out, err = run_cli(
        capsys, *base, "generate", "Twinkle Twinkle Little Star", "--artist", "Traditional", "--json"
    )
    assert code == 0, err
    manifest = json.loads(out)
    assert manifest["asset_reused"] is True
    assert manifest["asset"]["authoring_strategy"] == "deterministic"
    assert manifest["asset"]["id"] == slug
    gif_path = tmp_path / "output" / slug / f"{slug}.gif"
    assert gif_path.is_file()
    assert manifest["gif"]["sha256"]
    assert manifest["gif"]["verified"] is True
    assert manifest["gif"]["frame_count"] == 8
    assert (tmp_path / "output" / slug / f"{slug}_preview.png").is_file()
    assert (tmp_path / "output" / slug / f"{slug}_frames.png").is_file()

    code, out, err = run_cli(
        capsys, *base, "generate", "Twinkle Twinkle Little Star", "--artist", "Traditional"
    )
    assert code == 0, err
    assert "Reused approved sprite: Twinkle Twinkle Little Star - Traditional" in out
    assert "verified after reopening" in out

    code, out, err = run_cli(capsys, *base, "list", "--json")
    assert code == 0, err
    listed = json.loads(out)
    assert len(listed) == 1
    assert listed[0]["asset_id"] == slug
    assert listed[0]["song"] == {"title": "Twinkle Twinkle Little Star", "artist": "Traditional"}
    assert listed[0]["canvas"] == {"width": 16, "height": 16}

    code, out, err = run_cli(capsys, *base, "list")
    assert code == 0
    assert "Twinkle Twinkle Little Star - Traditional [deterministic]" in out
    assert "sparkle, 8 frames" in out


def test_cli_ai_generate_without_approved_asset_gives_guidance(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sprites = tmp_path / "sprites"
    code, out, err = run_cli(
        capsys,
        "--assets-dir",
        str(sprites),
        "generate",
        "Thunderstruck",
        "--artist",
        "AC/DC",
    )
    assert code == 1
    assert out == ""
    assert "No approved sprite exists for 'Thunderstruck - AC/DC'" in err
    assert "does not invoke AI at runtime" in err
    assert 'song-sprite context "Thunderstruck" --artist "AC/DC"' in err
    assert "skills/pixel-art-authoring/SKILL.md" in err
    assert "song-sprite approve" in err
    assert "output/staging/thunderstruck--ac-dc/sprite.json" in err
    assert not (sprites / "thunderstruck--ac-dc").exists()
    assert not (tmp_path / "output").exists()


def test_cli_author_ai_strategy_reports_workflow(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    code, out, err = run_cli(
        capsys,
        "--assets-dir",
        str(tmp_path / "sprites"),
        "author",
        "Some Song",
        "--strategy",
        "ai_assisted",
    )
    assert code == 1
    assert out == ""
    assert "performed by the coding agent" in err
    assert "song-sprite preview" in err
    assert "output/staging/some-song/sprite.json" in err
    assert not (tmp_path / "output").exists()


def test_cli_generate_deterministic_with_output_and_scale_options(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sprites = tmp_path / "sprites"
    out_root = tmp_path / "custom_out"
    base = ("--assets-dir", str(sprites))

    code, out, err = run_cli(
        capsys,
        *base,
        "generate",
        "Eye of the Tiger",
        "--artist",
        "Survivor",
        "--strategy",
        "deterministic",
        "--out",
        str(out_root),
        "--scale",
        "4",
    )
    assert code == 0, err
    assert "Authored and approved new sprite: Eye of the Tiger - Survivor" in out
    assert "Authoring strategy: deterministic" in out
    slug = "eye-of-the-tiger--survivor"
    assert (out_root / slug / f"{slug}.gif").is_file()
    assert (out_root / slug / f"{slug}_preview.png").is_file()
    assert (out_root / slug / f"{slug}_frames.png").is_file()
    assert (out_root / slug / "manifest.json").is_file()
    assert "authored, 4 frames, per-frame 820, 70, 130, 70 ms (1090 ms loop) (verified after reopening)" in out

    manifest = json.loads((out_root / slug / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["asset_reused"] is False
    assert manifest["preview"]["scale"] == 4
    assert manifest["contact_sheet"]["scale"] == 4
    assert manifest["gif"]["frame_durations_ms"] == [820, 70, 130, 70]
    assert manifest["gif"]["cycle_duration_ms"] == 1090
    with Image.open(out_root / slug / f"{slug}_preview.png") as image:
        assert image.size == (64, 64)
    with Image.open(out_root / slug / f"{slug}_frames.png") as image:
        assert image.size == (296, 80)

    code, out, err = run_cli(
        capsys, *base, "generate", "Eye of the Tiger", "--artist", "Survivor", "--out", str(out_root)
    )
    assert code == 0, err
    assert "Reused approved sprite: Eye of the Tiger - Survivor" in out
    gif_after = (out_root / slug / f"{slug}.gif").read_bytes()
    assert manifest["gif"]["sha256"] == __import__("hashlib").sha256(gif_after).hexdigest()


def test_cli_validate_reports_contract_and_semantic_errors(tmp_path, capsys, monkeypatch, mini_asset):
    monkeypatch.chdir(tmp_path)
    base = ("--assets-dir", str(tmp_path / "sprites"))

    broken = tmp_path / "broken.json"
    broken.write_text("{nope", encoding="utf-8")
    code, out, err = run_cli(capsys, *base, "validate", str(broken), "--json")
    assert code == 1
    payload = json.loads(out)
    assert payload["valid"] is False
    assert payload["issues"][0]["code"] == "contract"
    assert "not valid JSON" in payload["issues"][0]["message"]
    assert payload["quality"] is None

    code, out, err = run_cli(capsys, *base, "validate", str(broken))
    assert code == 1
    assert "INVALID:" in out and "not valid JSON" in out

    code, out, err = run_cli(capsys, *base, "validate", str(tmp_path / "missing.json"))
    assert code == 1
    assert "INVALID:" in out and "Cannot read sprite file" in out

    invalid_asset = replace(mini_asset, confidence="certain")
    invalid_path = tmp_path / "invalid.json"
    invalid_path.write_text(invalid_asset.to_json(), encoding="utf-8")
    code, out, err = run_cli(capsys, *base, "validate", str(invalid_path), "--json")
    assert code == 1
    payload = json.loads(out)
    assert payload["valid"] is False
    assert payload["quality"] is None
    assert "invalid_confidence" in [issue["code"] for issue in payload["issues"]]
    assert any(issue["location"] == "confidence" for issue in payload["issues"])

    code, out, err = run_cli(capsys, *base, "validate", str(invalid_path))
    assert code == 1
    assert "INVALID:" in out and "[invalid_confidence]" in out

    color_limited = run_cli(capsys, *base, "validate", str(invalid_path), "--max-colors", "0")
    assert color_limited[0] == 2  # argparse rejects the out-of-range option


def test_cli_max_colors_limit_is_applied(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    base = ("--assets-dir", str(tmp_path / "sprites"))

    code, out, err = run_cli(
        capsys, *base, "author", "Eye of the Tiger", "--artist", "Survivor"
    )
    assert code == 0, err
    staged = tmp_path / "output" / "staging" / "eye-of-the-tiger--survivor" / "sprite.json"

    code, out, err = run_cli(capsys, *base, "validate", str(staged), "--max-colors", "5")
    assert code == 1
    assert "color_limit" in out
    assert "9 opaque colors" in out

    code, out, err = run_cli(
        capsys, *base, "author", "Eye of the Tiger", "--artist", "Survivor", "--max-colors", "5"
    )
    assert code == 1
    assert "color_limit" in err


def test_cli_preview_invalid_asset_fails_without_writing_output(tmp_path, capsys, monkeypatch, mini_asset):
    monkeypatch.chdir(tmp_path)
    base = ("--assets-dir", str(tmp_path / "sprites"))
    invalid_asset = replace(mini_asset, grid=mini_asset.grid[:-1])
    invalid_path = tmp_path / "invalid.json"
    invalid_path.write_text(invalid_asset.to_json(), encoding="utf-8")

    code, out, err = run_cli(capsys, *base, "preview", str(invalid_path))
    assert code == 1
    assert out == ""
    assert "failed validation" in err and "grid_shape" in err
    assert not (tmp_path / "output").exists()

    code, out, err = run_cli(capsys, *base, "preview", str(tmp_path / "missing.json"))
    assert code == 1
    assert "Cannot read sprite file" in err


def test_cli_context_text_and_json(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    base = ("--assets-dir", str(tmp_path / "sprites"))

    code, out, err = run_cli(capsys, *base, "context", "Eye of the Tiger", "--artist", "Survivor")
    assert code == 0, err
    assert "Song: Eye of the Tiger" in out
    assert "Rocky III" in out
    assert "Confidence: high" in out
    assert "Creative interpretations (not verified facts):" in out

    code, out, err = run_cli(
        capsys, *base, "context", "Eye of the Tiger", "--artist", "Survivor", "--json"
    )
    assert code == 0, err
    payload = json.loads(out)
    assert payload["title"] == "Eye of the Tiger"
    assert payload["artist"] == "Survivor"
    assert payload["confidence"] == "high"
    assert payload["catalog_match"] is True
    assert payload["verified_associations"][0]["source"] == "Wikipedia - Eye of the Tiger"

    code, out, err = run_cli(capsys, *base, "context", "Midnight Garden")
    assert code == 0
    assert "None verified; do not invent associations." in out
    assert "Confidence: low" in out

    code, out, err = run_cli(capsys, *base, "context", "Song", "--metadata", str(tmp_path / "missing.json"))
    assert code == 1
    assert "Cannot read metadata file" in err


def test_cli_batch_deterministic_then_mixed_failure(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sprites = tmp_path / "sprites"
    base = ("--assets-dir", str(sprites))
    songs = write_json(
        tmp_path / "songs.json",
        [
            {"title": "Eye of the Tiger", "artist": "Survivor"},
            {"title": "Here Comes the Sun", "artist": "The Beatles"},
        ],
    )
    out_root = tmp_path / "batch_out"

    code, out, err = run_cli(
        capsys, *base, "batch", str(songs), "--strategy", "deterministic", "--out", str(out_root)
    )
    assert code == 0, err
    assert out.count("OK    ") == 2
    assert "Batch complete: 2 succeeded, 0 failed." in out
    assert (out_root / "eye-of-the-tiger--survivor" / "eye-of-the-tiger--survivor.gif").is_file()
    assert (out_root / "here-comes-the-sun--the-beatles" / "here-comes-the-sun--the-beatles.gif").is_file()
    manifest = json.loads((out_root / "batch_manifest.json").read_text(encoding="utf-8"))
    assert manifest["strategy"] == "deterministic"
    assert manifest["succeeded"] == 2 and manifest["failed"] == 0
    assert all(entry["reused"] is False for entry in manifest["songs"])

    mixed = write_json(
        tmp_path / "mixed.json",
        [
            {"title": "Eye of the Tiger", "artist": "Survivor"},
            {"title": "Here Comes the Sun", "artist": "The Beatles"},
            {"title": "Missing Song", "artist": "Nobody"},
        ],
    )
    code, out, err = run_cli(capsys, *base, "batch", str(mixed), "--out", str(out_root))
    assert code == 1
    assert out.count("OK    ") == 2
    assert "ERROR Missing Song" in out
    assert "song-sprite approve" in out
    assert "Batch complete: 2 succeeded, 1 failed." in out
    manifest = json.loads((out_root / "batch_manifest.json").read_text(encoding="utf-8"))
    assert manifest["strategy"] == "ai_assisted"
    assert manifest["total"] == 3 and manifest["succeeded"] == 2 and manifest["failed"] == 1
    assert manifest["songs"][0]["reused"] is True
    assert manifest["songs"][2]["status"] == "error"


def test_cli_list_empty_and_generate_invalid_scale(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    sprites = tmp_path / "sprites"
    base = ("--assets-dir", str(sprites))

    code, out, err = run_cli(capsys, *base, "list")
    assert code == 0
    assert f"No approved sprites in {sprites}." in out

    code, out, err = run_cli(capsys, *base, "list", "--json")
    assert code == 0
    assert json.loads(out) == []

    code, out, err = run_cli(
        capsys,
        *base,
        "generate",
        "Eye of the Tiger",
        "--artist",
        "Survivor",
        "--strategy",
        "deterministic",
        "--out",
        str(tmp_path / "out"),
        "--scale",
        "0",
    )
    assert code == 1
    assert "scale" in err
    assert not (sprites / "eye-of-the-tiger--survivor").exists()
    assert not (tmp_path / "out").exists()
