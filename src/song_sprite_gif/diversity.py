"""Animation diversity metadata, profiling, and collection evaluation.

Every artwork has an :class:`AnimationProfile`: which kind of subject it shows,
which animation family and primary motion drive it, whether secondary or
environmental movement is present, and whether the only motion is decorative.
Assets authored with schema 1.2 carry this information in ``design``; older
assets are profiled by inferring attributes from their animation setup and
subject description so existing libraries remain evaluable.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

from .models import SpriteAsset, normalize_text
from .taxonomy import is_decorative_motion

# Heuristic keyword lists used only when profiling legacy assets (no design).
_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("celestial", ("sun", "moon", "star", "comet", "planet", "planet", "sunrise")),
    ("weather", ("cloud", "rainbow", "rain", "storm", "snow", "wind", "sky")),
    ("animal", ("fish", "whale", "beluga", "tiger", "bird", "owl", "crow", "dove", "butterfly", "duck", "ladybug", "cat", "dog", "shark", "crab", "dolphin", "frog", "bee", "animal")),
    ("plant", ("flower", "bloom", "blossom", "rose", "lily", "lavender", "daisy", "tree", "leaf", "leaves", "petal", "cactus", "plant", "sunflower")),
    ("vehicle", ("rocket", "tractor", "car", "truck", "boat", "ship", "train", "plane", "airplane", "bus", "bike", "vehicle")),
    ("place", ("house", "lighthouse", "castle", "tower", "home", "building", "beach")),
    ("environment", ("wave", "pond", "ocean", "sea", "river", "forest", "garden", "mountain", "waterfall", "ripple")),
    ("character", ("dancer", "zombie", "skeleton", "ghost", "robot", "child", "singer", "crooner", "owl with", "creature", "character", "face", "girl", "boy", "person")),
    ("food", ("cake", "pizza", "apple", "banana", "candy", "ice cream", "fruit", "burger", "cookie")),
    ("symbol", ("heart", "crown", "gem", "diamond", "medal", "badge", "star badge", "note", "letter")),
    ("object", ("guitar", "candle", "boombox", "microphone", "cassette", "calendar", "block", "ball", "rattle", "pocket", "boot", "tie", "gift", "present", "ring", "bell", "book", "lamp", "key", "coin", "chest")),
)


@dataclass(frozen=True)
class AnimationProfile:
    key: str
    title: str
    artist: str | None
    subject_category: str
    animation_family: str
    primary_motion: str
    secondary_motion: str | None
    environment_motion: str | None
    movement_direction: str
    loop_behavior: str
    animation_type: str
    frame_count: int
    cycle_duration_ms: int
    decorative_secondary: bool
    source: str = "design"

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "key": self.key,
            "title": self.title,
            "artist": self.artist,
            "subject_category": self.subject_category,
            "animation_family": self.animation_family,
            "primary_motion": self.primary_motion,
            "secondary_motion": self.secondary_motion,
            "environment_motion": self.environment_motion,
            "movement_direction": self.movement_direction,
            "loop_behavior": self.loop_behavior,
            "animation_type": self.animation_type,
            "frame_count": self.frame_count,
            "cycle_duration_ms": self.cycle_duration_ms,
            "decorative_secondary": self.decorative_secondary,
            "source": self.source,
        }
        return payload


def infer_subject_category(text: str) -> str:
    lowered = normalize_text(text)
    for category, keywords in _CATEGORY_KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return category
    return "symbol"


def _infer_legacy_motion(asset: SpriteAsset) -> tuple[str, str, str | None]:
    animation_type = asset.animation.type
    if animation_type == "none":
        return "static", "none", None
    if animation_type == "bob":
        return "ambient", "bob", None
    if animation_type == "sway":
        return "ambient", "sway", None
    if animation_type == "pulse":
        return "rhythm", "pulse", None
    if animation_type == "sparkle":
        return "ambient", "sparkle", None
    text = normalize_text(f"{asset.visual_subject} {asset.notes or ''}")
    if any(word in text for word in ("wink", "blink", "glare", "eye", "eyes")):
        return "expression", "blink_wink", None
    if any(word in text for word in ("dance", "shuffle", "boogie", "step")):
        return "dance", "dance_step", None
    if any(word in text for word in ("flap", "wing", "wings")):
        return "locomotion", "wing_flap", None
    if any(word in text for word in ("swim", "tail", "paddle")):
        return "locomotion", "tail_swim", None
    if any(word in text for word in ("flame", "flicker", "candle")):
        return "ambient", "flame_flicker", None
    if any(word in text for word in ("bloom", "open", "unfold")):
        return "growth_bloom", "open_bloom", None
    if any(word in text for word in ("spin", "rotate", "sweep")):
        return "rotation", "spin", None
    if any(word in text for word in ("wave", "ripple", "drift", "cloud")):
        return "environment", "drift_wave", None
    if any(word in text for word in ("shine", "shimmer", "ray", "glow", "sparkle", "twinkle")):
        return "ambient", "glow_shimmer", "sparkle" if "sparkle" in text or "twinkle" in text else None
    return "gesture", "authored_pose", None


def profile_for_asset(asset: SpriteAsset, key: str | None = None) -> AnimationProfile:
    """Build the animation profile for an asset (design metadata or inferred)."""
    durations = asset.animation.effective_durations()
    cycle = int(sum(durations)) if durations else 0
    profile_key = key or asset.song.slug
    design = asset.design
    if design is not None:
        return AnimationProfile(
            key=profile_key,
            title=asset.song.title,
            artist=asset.song.artist,
            subject_category=design.subject_category,
            animation_family=design.animation_family,
            primary_motion=design.primary_motion,
            secondary_motion=design.secondary_motion,
            environment_motion=design.environment_motion,
            movement_direction=design.movement_direction,
            loop_behavior=design.loop_behavior,
            animation_type=asset.animation.type,
            frame_count=asset.animation.frame_count,
            cycle_duration_ms=cycle,
            decorative_secondary=is_decorative_motion(design.secondary_motion)
            or is_decorative_motion(design.environment_motion)
            or is_decorative_motion(design.primary_motion),
            source="design",
        )
    family, primary, secondary = _infer_legacy_motion(asset)
    category = infer_subject_category(f"{asset.visual_subject} {asset.song.title}")
    return AnimationProfile(
        key=profile_key,
        title=asset.song.title,
        artist=asset.song.artist,
        subject_category=category,
        animation_family=family,
        primary_motion=primary,
        secondary_motion=secondary,
        environment_motion=None,
        movement_direction="none",
        loop_behavior="seamless",
        animation_type=asset.animation.type,
        frame_count=asset.animation.frame_count,
        cycle_duration_ms=cycle,
        decorative_secondary=is_decorative_motion(secondary) or is_decorative_motion(primary),
        source="inferred",
    )


def profiles_for_assets(assets: Iterable[SpriteAsset]) -> list[AnimationProfile]:
    return [profile_for_asset(asset) for asset in assets]


def _distribution(values: Sequence[str]) -> dict[str, int]:
    counts = Counter(values)
    return {key: counts[key] for key in sorted(counts, key=lambda item: (-counts[item], item))}


def _normalized_entropy(counts: dict[str, int], total: int) -> float:
    if total <= 1 or len(counts) <= 1:
        return 0.0
    entropy = -sum((count / total) * math.log2(count / total) for count in counts.values())
    return round(entropy / math.log2(total), 4)


def evaluate_diversity(profiles: Sequence[AnimationProfile]) -> dict[str, Any]:
    """Evaluate animation and subject variety across a collection of sprites."""
    total = len(profiles)
    categories = _distribution([p.subject_category for p in profiles])
    families = _distribution([p.animation_family for p in profiles])
    primary = _distribution([p.primary_motion for p in profiles])
    secondary = _distribution([p.secondary_motion for p in profiles if p.secondary_motion])
    environments = _distribution([p.environment_motion for p in profiles if p.environment_motion])
    directions = _distribution([p.movement_direction for p in profiles])
    loops = _distribution([p.loop_behavior for p in profiles])

    decorative_count = sum(1 for p in profiles if p.decorative_secondary)
    decorative_share = round(decorative_count / total, 4) if total else 0.0

    repeated_primary = [
        {"motion": motion, "count": count, "share": round(count / total, 4)}
        for motion, count in primary.items()
        if total and count >= 2
    ]
    repeated_families = [
        {"family": family, "count": count, "share": round(count / total, 4)}
        for family, count in families.items()
        if total and count >= 2
    ]

    warnings: list[str] = []
    if total >= 4:
        if len(families) < 3:
            warnings.append(
                f"Only {len(families)} animation famil{'y' if len(families) == 1 else 'ies'} across "
                f"{total} sprites; vary the kind of action, not just the subject."
            )
        if len(primary) < max(3, total // 4):
            warnings.append(
                f"Only {len(primary)} distinct primary motion(s) across {total} sprites."
            )
        if decorative_share > 0.3:
            warnings.append(
                f"Decorative secondary motion appears on {decorative_count} of {total} sprites "
                f"({decorative_share * 100:.0f}%); keep sparkle/twinkle as an accent, not the default."
            )
        if primary and next(iter(primary.values())) / total > 0.4:
            top_motion = next(iter(primary))
            warnings.append(
                f"Primary motion '{top_motion}' dominates {primary[top_motion]} of {total} sprites."
            )
        top_category = next(iter(categories))
        if categories[top_category] / total > 0.6:
            warnings.append(
                f"Subject category '{top_category}' dominates {categories[top_category]} of {total} sprites."
            )

    return {
        "total": total,
        "by_category": categories,
        "by_family": families,
        "by_primary_motion": primary,
        "by_secondary_motion": secondary,
        "by_environment_motion": environments,
        "by_direction": directions,
        "by_loop_behavior": loops,
        "unique_categories": len(categories),
        "unique_families": len(families),
        "unique_primary_motions": len(primary),
        "decorative_share": decorative_share,
        "family_entropy": _normalized_entropy(families, total),
        "primary_motion_entropy": _normalized_entropy(primary, total),
        "repeated_primary_motions": repeated_primary,
        "repeated_families": repeated_families,
        "warnings": warnings,
        "records": [profile.to_dict() for profile in profiles],
    }


def format_diversity_text(report: dict[str, Any]) -> str:
    lines = [
        f"Animation diversity: {report['total']} sprite(s), "
        f"{report['unique_categories']} subject categories, "
        f"{report['unique_families']} animation families, "
        f"{report['unique_primary_motions']} primary motions.",
    ]
    lines.append("By family: " + ", ".join(f"{k} {v}" for k, v in report["by_family"].items()))
    lines.append("By category: " + ", ".join(f"{k} {v}" for k, v in report["by_category"].items()))
    lines.append(
        "By primary motion: "
        + ", ".join(f"{k} {v}" for k, v in report["by_primary_motion"].items())
    )
    if report["by_environment_motion"]:
        lines.append(
            "Environment motion: "
            + ", ".join(f"{k} {v}" for k, v in report["by_environment_motion"].items())
        )
    lines.append(
        f"Decorative secondary motion: {report['decorative_share'] * 100:.0f}% · "
        f"family entropy {report['family_entropy']:.2f} · "
        f"motion entropy {report['primary_motion_entropy']:.2f}"
    )
    if report["warnings"]:
        lines.append("Diversity warnings:")
        lines.extend(f"  - {warning}" for warning in report["warnings"])
    else:
        lines.append("Diversity warnings: none")
    return "\n".join(lines)


def load_profiles_from_paths(paths: Sequence[str | Path]) -> list[AnimationProfile]:
    """Load profiles from sprite files or directories containing sprite assets."""
    profiles: list[AnimationProfile] = []
    for raw in paths:
        path = Path(raw)
        if path.is_file():
            asset = SpriteAsset.load(path)
            profiles.append(profile_for_asset(asset, key=path.parent.name if path.name == "sprite.json" else path.stem))
            continue
        if path.is_dir():
            if (path / "sprite.json").is_file():
                files = [path / "sprite.json"]
            else:
                files = sorted(path.glob("*/sprite.json"))
            if not files:
                continue
            for sprite_file in files:
                asset = SpriteAsset.load(sprite_file)
                profiles.append(profile_for_asset(asset, key=sprite_file.parent.name))
            continue
        raise FileNotFoundError(f"Sprite path not found: {path}")
    return profiles
