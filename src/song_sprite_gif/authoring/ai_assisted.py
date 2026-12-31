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
        f"  2. Author one design: follow skills/song-context-resolver/SKILL.md,\n"
        f"     skills/pixel-art-authoring/SKILL.md, and skills/pixel-motion-renderer/SKILL.md.\n"
        f"     Write one native 16x16 sprite JSON (with authored poses for a real action) to\n"
        f"     output/staging/{slug}/sprite.json\n"
        f"  3. Validate:          song-sprite validate output/staging/{slug}/sprite.json\n"
        f"  4. Inspect previews:  song-sprite preview output/staging/{slug}/sprite.json\n"
        f"     Check the native 16x16 GIF/preview and the enlarged frame sheet before approving.\n"
        f"  5. Approve + store:   song-sprite approve output/staging/{slug}/sprite.json\n"
        f"  6. Generate the GIF:  song-sprite generate \"{title_arg}\"{artist_flag}\n"
        f"Approved artwork is reused automatically on later runs. Pass --replace to approve\n"
        f"only when you have explicit permission to replace an existing approved sprite."
    )
