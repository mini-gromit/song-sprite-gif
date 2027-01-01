"""Authoring interface shared by every artwork strategy."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Sequence

from ..context import SongContext
from ..diversity import AnimationProfile
from ..models import SpriteAsset


@dataclass(frozen=True)
class AuthoringRequest:
    """Everything an authoring strategy needs to produce a sprite asset."""

    context: SongContext
    recent: Sequence[AnimationProfile] = ()


class AuthoringStrategy(ABC):
    """Turns song context into a sprite asset in the shared contract.

    Downstream validation, animation, and rendering depend only on the
    returned ``SpriteAsset``, never on the concrete strategy.
    """

    name: str

    @abstractmethod
    def author(self, request: AuthoringRequest) -> SpriteAsset:
        """Return a complete (not yet validated) sprite asset for the request."""
