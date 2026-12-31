"""Allow running the CLI with ``python -m song_sprite_gif``."""

from .cli import main

if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
