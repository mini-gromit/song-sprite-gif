# Song Sprite GIF

Turn songs into tiny, expressive, animated pixel-art sprites.

Song Sprite GIF is a Python CLI that turns song titles and optional artists into distinctive 16x16 pixel-art icons and seamless transparent GIF animations. AI makes the creative artwork decisions; Python handles validation, animation, rendering, and reproducibility.

## Features

- Native **16x16** pixel-art icons designed for the small canvas, not downscaled from larger drawings.
- Polished, subject-specific motion: blinking snowy owl, flickering candle flame, flapping butterfly wings, a sun that shimmers and winks.
- AI-assisted authoring through the coding-agent workflow, plus a fully deterministic authoring alternative.
- One shared, versioned sprite asset contract for both strategies (schema 1.1; legacy 1.0 assets stay valid).
- Per-frame animation timing (`frame_durations_ms`) for natural holds and quick action beats.
- Reusable library of approved artwork that is never overwritten silently.
- Transparent, infinitely looping GIF output verified by reopening the saved file.
- Crisp nearest-neighbor previews and all-frame contact sheets at the same scale.
- Offline operation: no runtime AI APIs, paid services, or network access.
- Batch processing for song collections.

## Installation

Requires Python 3.10+ and Pillow.

```bash
python -m pip install -e ".[dev]"
```

Run the tests:

```bash
pytest
```

## Quick Start

The repository ships approved examples in `assets/sprites/`, including the four-icon visual benchmark. Render them immediately:

```bash
song-sprite list
song-sprite batch fixtures/benchmark_songs.json --out output/benchmark
song-sprite batch fixtures/playlist_slice_01.json --out output/playlist_slice_01
song-sprite batch fixtures/playlist_all_49.json --out output/playlist_all
song-sprite generate "Here Comes the Sun" --artist "The Beatles"
```

Each song writes to `<out>/<asset-id>/`:

- `<asset-id>.gif` - native 16x16 (or legacy canvas size), transparent, infinitely looping GIF.
- `<asset-id>_preview.png` - first frame enlarged 8x with nearest-neighbor scaling on a checkerboard.
- `<asset-id>_frames.png` - every frame enlarged 8x on a contact sheet, in loop order.
- `manifest.json` - asset metadata, per-frame timing, quality metrics, GIF hash, and verification results.

## Visual Benchmark

The benchmark demonstrates the project's visual standard at native 16x16. Each icon was designed in one focused pass, refined at most once, validated, inspected at native and enlarged sizes, and approved.

| Song | Strategy | Subject and action | Frames | Per-frame durations (ms) |
| --- | --- | --- | --- | --- |
| Here Comes the Sun - The Beatles | Deterministic | Golden sun flares its coral rays and winks with a laughing mouth | 4 | 620, 110, 280, 110 |
| Hedwig's Theme - John Williams | AI-assisted | Snowy owl glances sideways, then blinks and reopens | 5 | 700, 420, 70, 150, 70 |
| Candle in the Wind - Elton John | AI-assisted | Ivory candle on a brass dish; only its flame sways, flares, dips, and leaps | 5 | 380, 110, 130, 110, 120 |
| Butterfly - Crazy Town | AI-assisted | Violet butterfly with gold and coral spots opens, half-folds, and closes its wings | 4 | 220, 90, 140, 90 |

The approved artwork is stored in `assets/sprites/`; the song list is `fixtures/benchmark_songs.json`. See `docs/VISUAL_GUIDE.md` for the reference study and the repeatable quality criteria.

## Playlist Slice Test: First 5 Songs

The first five entries of `C:\yoto-songbuilder\output\playlists\draft_full_49.txt` were run through the full AI-assisted workflow (context, library check, authoring, validation, preview, approval, batch render). They are mirrored in `fixtures/playlist_slice_01.json`:

| # | Song | Strategy | Subject and action | Frames | Per-frame durations (ms) |
| --- | --- | --- | --- | --- | --- |
| 1 | Chattermax - The Bluey Music Team | AI-assisted | Lavender-and-green robotic toy bird flaps its purple wings and snaps its yellow beak in quick chatter beats | 4 | 300, 90, 100, 90 |
| 2 | Walking on Sunshine - Katrina and the Waves | AI-assisted | Cool golden sun in dark shades steps left and right in red high-top sneakers | 4 | 180, 110, 180, 110 |
| 3 | Don't Stop Me Now - Queen | AI-assisted | White rocket with coral nose, fins, and teal porthole blasts upward on a flickering flame while stars twinkle | 4 | 240, 90, 140, 90 |
| 4 | September - Earth, Wind & Fire | AI-assisted | Red-headed tear-off calendar shows 21 while a golden autumn leaf flips and drifts beside it | 4 | 190, 130, 190, 130 |
| 5 | Beat It - Michael Jackson | AI-assisted | Red electric guitar with white pickguard crackles with golden lightning that jumps left, both, right, left | 4 | 230, 90, 150, 90 |

Rendered GIFs, previews, frame sheets, and manifests are in `output/playlist_slice_01/` (gitignored); approved artwork is in `assets/sprites/`.

The library holds **58 approved assets**: the four benchmark icons (one of which, *Here Comes the Sun*, is also track 34 of the playlist), the other 48 playlist icons, and six earlier approved assets (`fixtures/example_songs.json`). The six earlier assets remain valid schema 1.0 legacy examples: they still render and are reused, but new artwork follows the native-16x16 standard.

## Full Playlist: All 49 Songs

All 49 tracks from `C:\yoto-songbuilder\output\playlists\draft_full_49.txt` are now playable as approved 16x16 animated sprites, in playlist order, mirrored in `fixtures/playlist_all_49.json`. Tracks 1-5 reuse the slice assets, track 34 (`Here Comes the Sun`) reuses the existing deterministic benchmark asset, and the other 43 were authored in one AI-assisted pass, validated, previewed, approved without replacing anything, and batch-rendered.

| # | Song | Strategy | Subject and action | Frames | Per-frame durations (ms) |
| --- | --- | --- | --- | --- | --- |
| 1 | Chattermax - The Bluey Music Team | AI-assisted | Chatty lavender-and-green robotic toy bird with dark purple flapping wings, yellow beak, big eyes, and a coral-tipped crest | 4 | 300, 90, 100, 90 |
| 2 | Walking on Sunshine - Katrina and the Waves | AI-assisted | Cool golden sun in dark sunglasses and red sneakers stepping jauntily through the air | 4 | 180, 110, 180, 110 |
| 3 | Don't Stop Me Now - Queen | AI-assisted | White rocket with a coral nose cone, coral fins, and a big teal porthole blasting upward on a flickering golden flame | 4 | 240, 90, 140, 90 |
| 4 | September - Earth, Wind & Fire | AI-assisted | Tear-off desk calendar with a red header and bold 21 date, while a golden autumn leaf flutters beside it | 4 | 190, 130, 190, 130 |
| 5 | Beat It - Michael Jackson | AI-assisted | Upright red electric guitar with a maple neck, white pickguard, dark pickups, and crackling golden lightning bolts | 4 | 230, 90, 150, 90 |
| 6 | Blame It on the Boogie - The Jacksons | AI-assisted | Faceted purple disco ball with lavender, cyan, and gold mirror tiles and twinkling corner stars | 4 | 280, 90, 110, 90 |
| 7 | ABC - Michael Jackson and the Jackson 5 | AI-assisted | Three chunky alphabet blocks A, B, and C in coral, gold, and teal that hop up one at a time | 4 | 280, 90, 100, 90 |
| 8 | I Want You Back - The Jackson Five | AI-assisted | Coral-red heart with pink highlights, encircled by a golden U-turn arrow whose glints travel around it | 4 | 220, 100, 130, 100 |
| 9 | Sir Duke - Stevie Wonder | AI-assisted | Golden brass trumpet with coral valve caps, blowing out tiny musical notes and white sound flashes | 4 | 240, 100, 130, 90 |
| 10 | Dancing In The Street - Martha Reeves & The Vandellas | AI-assisted | Purple-and-indigo retro boombox with coral speakers, a teal cassette deck, golden handle, and floating notes | 4 | 220, 100, 220, 100 |
| 11 | Best of My Love - The Emotions | AI-assisted | Cream love letter with a coral heart seal while tiny red and pink hearts rise and sparkle above it | 4 | 260, 110, 130, 110 |
| 12 | We Are Family - Sister Sledge | AI-assisted | Three smiling faces with different skin tones, hair colours, and teal, gold, and coral shirts, huddled together and winking in turn | 4 | 280, 100, 100, 180 |
| 13 | Canned Heat (Radio Edit) - Jamiroquai | AI-assisted | Red tin can with a silver lid, a golden flame label, and little heat sparks popping above it while the lid rattles open | 4 | 220, 100, 130, 90 |
| 14 | Let's Go Back - Jungle | AI-assisted | Purple retro cassette tape with a cream label, coral and teal stripes, and two white reels whose spokes spin | 4 | 170, 90, 170, 90 |
| 15 | Tongue Tied - GROUPLOVE | AI-assisted | Big grinning coral mouth with white teeth and a long pink tongue that wiggles left, right, and flicks at the tip | 4 | 220, 100, 120, 90 |
| 16 | Electric Love - BORNS | AI-assisted | Bright magenta heart with pink highlights, struck through by a golden lightning bolt outlined in dark indigo and ringed by cyan and gold sparks | 4 | 230, 100, 120, 100 |
| 17 | All Star - Smash Mouth | AI-assisted | Round gold medal embossed with a sparkle star, hanging from red and teal ribbons, with white glints flashing across it | 4 | 240, 100, 120, 90 |
| 18 | Treasure - Bruno Mars | AI-assisted | Wooden treasure chest with gold straps that creaks open to reveal a pile of gold coins and a teal gem, with white sparkles | 4 | 220, 100, 300, 100 |
| 19 | Baby feat. Ludacris - Justin Bieber | AI-assisted | Pastel pink baby rattle with a teal handle, a white sparkle emblem, and tiny golden ring-marks shaking side to side | 4 | 220, 100, 110, 100 |
| 20 | I Knew It, I Knew You - Taylor Swift | AI-assisted | Six-point golden sheriff-star badge with a coral heart in its centre and small gold sparkles around it | 4 | 240, 100, 120, 100 |
| 21 | Man I Need - Olivia Dean | AI-assisted | Crisp white shirt collar topped with a wide coral bow tie, while a pink heart floats and shifts above it with gold sparkles | 4 | 230, 100, 120, 100 |
| 22 | Choosin' Texas - Ella Langley | AI-assisted | Brown leather cowboy boot with a golden star on its shaft, tapping its toe and heel with little gold sparkles | 4 | 230, 100, 100, 120 |
| 23 | Ripple - Good Neighbours | AI-assisted | Big blue water drop falling into an oval blue pond, splashing up a white crown and sending concentric aqua ripples outward | 4 | 170, 130, 170, 200 |
| 24 | Sophie's House - half alive | AI-assisted | Tiny crooked cream house with a coral roof, teal door, glowing yellow windows, a brick chimney, and curling periwinkle smoke | 4 | 240, 110, 130, 110 |
| 25 | Young Folks - Peter Bjorn and John | AI-assisted | Round blue songbird with a pale belly, dark wing, open orange beak, and tiny golden musical notes popping out as it whistles | 4 | 220, 100, 130, 100 |
| 26 | Ophelia - The Lumineers | AI-assisted | Pink water lily with a golden heart resting on a round lily pad, surrounded by little aqua ripples on a teal pond | 4 | 240, 120, 140, 120 |
| 27 | Send Me On My Way - Rusted Root | AI-assisted | White paper airplane with a cool grey underside gliding up-right, leaving a dotted teal trail and small gold sparkles | 4 | 200, 100, 120, 100 |
| 28 | Riptide - Vance Joy | AI-assisted | Big curling ocean wave in deep blue, ocean blue, and teal with a white foam crest, spray droplets, and little sparkles | 4 | 220, 120, 150, 120 |
| 29 | Saturday Sun - Vance Joy | AI-assisted | Lazy golden sun peeking from behind a soft white-and-periwinkle cloud, with coral rays and a sleepy, winking face | 4 | 250, 110, 180, 110 |
| 30 | Rock With You - Michael Jackson | AI-assisted | Retro silver microphone with dark grille bands and a dark collar, accompanied by a little pink heart and golden glints | 4 | 230, 100, 130, 100 |
| 31 | The Way You Make Me Feel - Michael Jackson | AI-assisted | Red rose with a pink-highlighted spiral bloom, green leaves and stem, while a tiny pink heart and gold sparkles float around it | 4 | 230, 120, 140, 110 |
| 32 | Better Together - Jack Johnson | AI-assisted | Coral-red left heart half and teal right heart half that float apart and click together into one glowing heart | 4 | 230, 100, 300, 100 |
| 33 | Lovely Day - Bill Withers | AI-assisted | Cheerful yellow daisy with a round golden face, rosy cheeks, a green stem and leaves, and petals that open outward while gold sparkles pop | 4 | 230, 120, 150, 130 |
| 34 | Here Comes the Sun - The Beatles | Deterministic | Radiant golden sun with chunky coral rays, rosy cheeks, and a playful wink | 4 | 620, 110, 280, 110 |
| 35 | Mr. Blue Sky - Electric Light Orchestra | AI-assisted | Fluffy sky-blue cloud with a white-lit top, indigo outline, white eyes, orange cheeks, and a smiling face, with a small golden sun peeking behind it | 4 | 240, 110, 150, 110 |
| 36 | Everybody Wants To Rule The World - Tears For Fears | AI-assisted | Blue-and-green globe with indigo rim and a three-pointed golden crown set with red rubies and white jewels, continents shifting as the crown wobbles | 4 | 230, 110, 140, 110 |
| 37 | Mr. Jones - Counting Crows | AI-assisted | Dapper charcoal crow with a big white eye, orange beak, red bow tie, and orange feet, while a gold coin flips and peeks in the upper-left corner | 4 | 230, 100, 140, 100 |
| 38 | Lavender Girl - Caamp | AI-assisted | Smiling lavender-purple blossom with round buds, a green stem, two leaves, and a pink ribbon bow, with gold sparkles | 4 | 240, 120, 140, 120 |
| 39 | Bloom - The Paper Kites | AI-assisted | Pink flower on a green stem with two leaves that opens from a tight bud to a wide full bloom with a golden heart and closes halfway again | 4 | 240, 130, 300, 130 |
| 40 | Little Bitty Pretty One - Thurston Harris, The Sharps | AI-assisted | Tiny round red ladybug with black spots, a dark head, big white eyes, pink cheeks, wiggling antennae, and gold sparkles | 4 | 230, 110, 130, 110 |
| 41 | Back Pocket - Vulfpeck | AI-assisted | Blue denim back pocket with dark rim, orange contrast stitching, and a gold coin peeking out of the top and flipping up, up, and down | 4 | 200, 100, 160, 110 |
| 42 | God Made Me - Andrew Peterson & Randall Goodgame | AI-assisted | Cheerful child with a brown bowl of hair, rosy cheeks, big white eyes, a green shirt, and a tiny golden star shining nearby | 4 | 240, 110, 140, 110 |
| 43 | Tractor Tractor - Andrew Peterson & Randall Goodgame | AI-assisted | Chunky green farm tractor with a white-windowed cab, an exhaust stack puffing, and big and small yellow wheels whose spokes rotate | 4 | 170, 90, 170, 90 |
| 44 | Settle In, My Child, And Sleep - Andrew Peterson | AI-assisted | Sleeping golden crescent moon with a closed eye, rosy cheek, and gentle smile resting over a soft white-and-periwinkle cloud, while white Zzz letters and little stars drift nearby | 4 | 320, 140, 170, 140 |
| 45 | The Lord Bless and Keep You - Andrew Peterson | AI-assisted | White dove in flight with a raised wing, orange beak, and a small olive sprig, with two golden stars shining above it | 4 | 240, 110, 150, 110 |
| 46 | Baby Beluga - Raffi | AI-assisted | Round white baby beluga whale with a bulbous head, rosy cheek, tiny smile, and a spout of white-aqua droplets in blue waves | 4 | 230, 110, 150, 110 |
| 47 | Follow The Light - Brandon Engman; Phil Wickham; Angel | AI-assisted | Red-and-cream striped lighthouse on dark rocks, its yellow lantern sweeping a golden beam up, level, and down across the night sky while stars twinkle | 4 | 220, 110, 150, 110 |
| 48 | GIRL DAD - Zoe Levert | AI-assisted | Crisp white shirt collar with a navy necktie bearing a pink heart emblem; the tie blade sways while the heart pulses and gold stars twinkle | 4 | 230, 110, 130, 110 |
| 49 | Spooky Scary Skeletons (Radio Edit) BREAK - Andrew Gold | AI-assisted | Cute white skull with dark eye sockets glowing gold or orange, a chattering jaw, and pale crossed bones behind it, with purple spooky sparks | 4 | 210, 100, 130, 100 |

Rendered GIFs, previews, frame sheets, and manifests are in `output/playlist_all/` (gitignored). All 49 final GIFs are also copied into one folder, `output/final_gifs/`, with ordered filenames like `01 - The Bluey Music Team - Chattermax.gif`.

Playlist metadata notes:

- **Track 41 (`Back Pocket` - Vulfpeck):** the playlist header was `Unknown Artist - (missing title)`; the audio path `Thrill of the Arts/02 Back Pocket.flac` identifies the track, and the recovered title and artist are recorded in the sprite provenance and catalog entry.
- **Track 24 (`Sophie's House`):** the source header's artist contained a control character and was sanitized to `half alive`.
- **Track 20 (`I Knew It, I Knew You` - Taylor Swift):** the title omits the `- From "Toy Story 5"` suffix from the raw header.
- **Track 49 (`Spooky Scary Skeletons (Radio Edit) BREAK` - Andrew Gold):** title kept as listed in the playlist.

## How It Works

1. Resolve useful song context from the offline catalog or cached metadata.
2. Select one strong subject and a clear action it can perform at 16x16.
3. Author or load pixel artwork in the shared sprite contract - authored poses when the subject changes shape, procedural motion only for natural secondary movement such as twinkling.
4. Validate geometry, palette, transparency, color limits, per-frame timing, and animation-safe boundaries.
5. Generate deterministic animation frames with their durations.
6. Render a transparent GIF, previews, and a manifest, then reopen the GIF to verify every frame and duration.

## AI-Assisted Authoring Workflow

AI-assisted authoring is the primary strategy. The Python application does not call an AI model at runtime: the coding agent authors one structured sprite, and Python validates, previews, stores, and renders it.

For a new song:

1. **Get context** (offline catalog plus optional cached research JSON):

   ```bash
   song-sprite context "Song Title" --artist "Artist"
   song-sprite context "Song Title" --artist "Artist" --json
   ```

2. **Author one design.** Follow `skills/song-context-resolver/SKILL.md`, `skills/pixel-art-authoring/SKILL.md`, and `skills/pixel-motion-renderer/SKILL.md`. Decide the action, then write one complete native-16x16 sprite JSON (palette, pixel grid, animation, and authored frames with per-frame durations when needed) to:

   ```text
   output/staging/<asset-id>/sprite.json
   ```

3. **Validate and preview:**

   ```bash
   song-sprite validate output/staging/<asset-id>/sprite.json
   song-sprite preview output/staging/<asset-id>/sprite.json
   ```

   Inspect the native 16x16 result first, then the enlarged `preview.png` and `frames.png` in `output/previews/<asset-id>/`. Technical validity is not visual quality. Make at most one targeted refinement if needed.

4. **Approve and store permanently:**

   ```bash
   song-sprite approve output/staging/<asset-id>/sprite.json
   ```

   Approval stores the sprite at `assets/sprites/<asset-id>/sprite.json`. It never overwrites an existing approved sprite unless you explicitly pass `--replace`.

5. **Generate the GIF:**

   ```bash
   song-sprite generate "Song Title" --artist "Artist"
   ```

   Every later `generate` or `batch` reuses the approved asset without AI involvement. If `generate` is called with the default AI strategy and no approved sprite exists, it exits with an error explaining this workflow instead of fabricating artwork.

Cached research can be supplied with `--metadata file.json` to `context`, `author`, or `generate`. Metadata can add verified associations, concepts, direction, rationale, and confidence. Facts and creative interpretations stay clearly separated. See `docs/SPRITE_CONTRACT.md` for the field reference.

## Deterministic Authoring

The deterministic strategy implements the same authoring interface using curated native-16x16 templates and authored frames:

```bash
song-sprite author "Here Comes the Sun" --artist "The Beatles"
song-sprite generate "Here Comes the Sun" --artist "The Beatles" --strategy deterministic
```

- `author --strategy deterministic` writes a staged JSON file for inspection and approval.
- `generate --strategy deterministic` authors, validates, approves, and renders in one step when no approved sprite exists for the song.
- If an approved sprite already exists for the song, it is reused no matter which strategy authored it. Use `author` followed by `approve --replace` only with explicit permission to replace approved artwork.

Templates are chosen from literal title keywords: tiger, star, sun, and sea/ocean/fish match the `tiger`, `star`, `sun`, and `fish` icons; any other title falls back to a sparkling eighth note.

| Template | Canvas | Animation | Timing (ms) |
| --- | --- | --- | --- |
| tiger | 16x16 | Authored glare, half-blink, closed, half-open | 820, 70, 130, 70 |
| star | 16x16 | Procedural sparkle, 8 frames | 140 each |
| sun | 16x16 | Authored glow, shimmer, wink, wink-glow | 620, 110, 280, 110 |
| fish | 16x16 | Authored tail-center, up, center, down | 240, 110, 100, 110 |
| note | 16x16 | Procedural sparkle around a violet eighth note, 8 frames | 360, 110, 110, 110 per half |

## Commands

| Command | Purpose |
| --- | --- |
| `song-sprite context TITLE [--artist A] [--metadata F] [--json]` | Resolve offline song context. |
| `song-sprite author TITLE [--artist A] [--strategy deterministic] [--out F]` | Stage a deterministic sprite JSON file. |
| `song-sprite validate ASSET [--max-colors N] [--json]` | Technical validation plus advisory quality metrics. |
| `song-sprite preview ASSET [--out DIR] [--scale N]` | Validate and render enlarged preview and frame sheet. |
| `song-sprite approve ASSET [--replace]` | Validate and permanently store approved artwork. |
| `song-sprite generate TITLE [--artist A] [--strategy ai_assisted\|deterministic] [--out DIR] [--scale N] [--json]` | Reuse or author an asset, then render GIF, previews, and manifest. |
| `song-sprite batch SONGS.json [--strategy ...] [--out DIR] [--scale N]` | Render a JSON list of songs and write `batch_manifest.json`. |
| `song-sprite list [--json]` | List approved sprites. |

Global option `--assets-dir DIR` (before the command) points at a different approved asset library; the default is `assets/sprites`.

## Sprite Asset Format

The canonical asset is JSON built around a character grid and explicit RGBA palette. Here is an authored-timing example:

```json
{
  "schema_version": "1.1",
  "song": {"title": "Here Comes the Sun", "artist": "The Beatles"},
  "authoring_strategy": "deterministic",
  "visual_subject": "Radiant golden sun with chunky coral rays, rosy cheeks, and a playful wink",
  "source_rationale": "The song's title is taken literally as a beaming sun; authored rays and a wink give it warmth and personality.",
  "confidence": "high",
  "canvas": {"width": 16, "height": 16},
  "palette": {"K": [76, 40, 44, 255], "Y": [255, 211, 78, 255], "R": [242, 104, 64, 255]},
  "grid": ["................", ".......RR.......", "..."],
  "animation": {
    "type": "authored",
    "frame_count": 4,
    "frame_duration_ms": 110,
    "frame_durations_ms": [620, 110, 280, 110],
    "params": {}
  },
  "frames": [
    {"name": "glow", "grid": ["..."]},
    {"name": "shimmer", "grid": ["..."]},
    {"name": "wink", "grid": ["..."]},
    {"name": "wink-glow", "grid": ["..."]}
  ]
}
```

- `.` is always transparent; every other grid character must be a palette key.
- Palette colors are opaque RGBA values (alpha 255).
- Artwork must keep a 1px transparent border on every side, including every authored frame and generated frame.
- Native 16x16 is the default; target 5-12 opaque colors. The default hard limit is 12 (`--max-colors` changes it, up to 255).
- `animation.frame_durations_ms` is optional; when omitted, every frame uses `frame_duration_ms`. Each duration is a multiple of 10 ms.

See `docs/SPRITE_CONTRACT.md` for full validation rules, animation parameters, quality metrics, storage layout, and GIF verification details.

## Project Structure

- `src/song_sprite_gif/` - Application code: contract, context resolver, planner, authoring strategies, 16x16 templates, validation, animation, renderer, storage, service, CLI.
- `assets/sprites/` - Approved, reusable sprite assets (JSON only): 58 icons (four benchmark, the full 49-song playlist including the reused benchmark sun, and six legacy 1.0 examples).
- `skills/` - Specialized agent instructions, loaded in OpenCode via `opencode.json`.
- `docs/` - Architecture, sprite contract reference, and visual guide.
- `tests/` - Automated tests.
- `fixtures/` - Offline song lists (`playlist_all_49.json`, `playlist_slice_01.json`, `benchmark_songs.json`, `example_songs.json`).
- `output/` - Generated GIFs, previews, staging files, and manifests (not committed). `output/final_gifs/` holds the ordered copies of all 49 final GIFs.

## Project Status

**Full 49-song playlist complete.** The pipeline defaults to native 16x16 artwork, supports authored multi-frame animation with per-frame timing, renders and verifies every saved GIF frame, and ships four inspected benchmark icons, the full 49-song playlist from `fixtures/playlist_all_49.json`, and the valid legacy examples.

Known limitations:

- The offline catalog covers 58 songs (the full playlist plus the earlier examples); other songs fall back to title-only concepts unless cached metadata or coding-agent research is supplied.
- AI-assisted authoring requires a coding agent working in the repository; Python intentionally cannot generate AI artwork on its own.
- The deterministic planner matches whole title words only and has five curated templates.
- GIF frame delays must be multiples of 10 ms (GIF timing resolution), and artwork is limited to 255 opaque colors (254 when consecutive identical frames need a duplicate palette slot).
- Visual quality beyond the advisory metrics still requires inspecting native-size and enlarged previews.
- Legacy 1.0 examples remain at their original 32x32 (or earlier 16x16) designs; the new 16x16 standard applies to new and refined artwork.
