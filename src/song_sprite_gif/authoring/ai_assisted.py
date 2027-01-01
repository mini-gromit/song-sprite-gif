"""AI-assisted authoring workflow.

The Python application deliberately does not call an AI model at runtime. The
coding agent creates the structured sprite JSON (using the project's
``pixel-art-authoring`` skill), then imports it through validate -> preview ->
approve. This module documents that workflow and implements the shared
authoring interface so an attempt to author with AI inside Python fails
clearly instead of pretending to generate artwork.
"""

from __future__ import annotations

from ..errors import AuthoringUnavailableError
from ..models import STRATEGY_AI, SongInfo, SpriteAsset
from .base import AuthoringRequest, AuthoringStrategy


class AIAssistedAuthoring(AuthoringStrategy):
    """Workflow-backed strategy for coding-agent authored artwork."""

    name = STRATEGY_AI

    def author(self, request: AuthoringRequest) -> SpriteAsset:
        raise AuthoringUnavailableError(workflow_guidance(request.context.title, request.context.artist))

    def stage_path(self, song: SongInfo, staging_root: str = "output/staging") -> str:
        from pathlib import Path

        return str(Path(staging_root) / song.slug / "sprite.json")


def workflow_guidance(title: str, artist: str | None = None) -> str:
    """Explain how a coding agent authors and approves artwork outside the CLI."""
    song = SongInfo(title=title, artist=artist)
    artist_flag = f' --artist "{artist}"' if artist else ""
    title_arg = title.replace('"', '\\"')
    slug = song.slug
    return (
        f"AI-assisted authoring is performed by the coding agent, not by Python at runtime.\n"
        f"To author one sprite for '{title}'{f' by {artist}' if artist else ''}:\n"
        f"  1. Provide context:   song-sprite context \"{title_arg}\"{artist_flag}\n"
        f"  2. Write a brief:     follow skills/song-context-resolver/SKILL.md,\n"
        f"     skills/pixel-art-authoring/SKILL.md, and docs/NATIVE_AUTHORING.md; create a\n"
        f"     structured CreativeBrief for one strong subject.\n"
        f"  3. Author the pixels: use song_sprite_gif.pixel_toolkit (Palette, NativeCanvas,\n"
        f"     NativeSprite) to draw a native 16x16 grid with four individually authored poses.\n"
        f"     Write output/staging/{slug}/sprite.json (and keep the brief as provenance).\n"
        f"     Do not generate a large raster image and downsample it; native-grid artwork goes\n"
        f"     straight to validation and deterministic rendering with no destructive processing.\n"
        f"  4. Validate:          song-sprite validate output/staging/{slug}/sprite.json\n"
        f"  5. Inspect previews:  song-sprite preview output/staging/{slug}/sprite.json\n"
        f"     Inspect actual 16x16 pixels first, then enlarged preview and frame sheet.\n"
        f"  6. Approve + store:   song-sprite approve output/staging/{slug}/sprite.json\n"
        f"  7. Generate the GIF:  song-sprite generate \"{title_arg}\"{artist_flag}\n"
        f"Approved artwork is reused automatically on later runs. Pass --replace to approve\n"
        f"only when you have explicit permission to replace an existing approved sprite."
    )
