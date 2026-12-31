"""Project-specific error types with user-facing messages."""

from __future__ import annotations

from typing import Iterable, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .validation import ValidationIssue


class SongSpriteError(Exception):
    """Base class for all expected Song Sprite GIF failures."""


class ContractError(SongSpriteError):
    """Raised when sprite JSON cannot be parsed into the asset contract."""


class ValidationError(SongSpriteError):
    """Raised when a sprite asset violates the contract."""

    def __init__(self, issues: Iterable["ValidationIssue"]) -> None:
        self.issues = list(issues)
        lines = ["Sprite asset failed validation:"]
        lines.extend(f"  - [{issue.code}] {issue.message}" for issue in self.issues)
        super().__init__("\n".join(lines))


class AnimationError(SongSpriteError):
    """Raised when animation configuration is invalid or would clip artwork."""


class RenderingError(SongSpriteError):
    """Raised when GIF or preview output cannot be produced or verified."""


class AssetExistsError(SongSpriteError):
    """Raised when saving would overwrite an approved asset without permission."""


class AssetNotFoundError(SongSpriteError):
    """Raised when no approved asset exists for a song."""


class AuthoringUnavailableError(SongSpriteError):
    """Raised when authoring requires the external coding-agent workflow."""


class ContextError(SongSpriteError):
    """Raised when song context input or cached metadata is invalid."""


class BatchError(SongSpriteError):
    """Raised when a batch song list cannot be read or is malformed."""


class DrawingError(SongSpriteError):
    """Raised when a drawing helper would draw outside the canvas."""
