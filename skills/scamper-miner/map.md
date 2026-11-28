# The miner's map: fog of war, ledger, archive, dashboards

The miner is not amnesiac. Its state lives in the workspace under `scamper/_mining/_map/` and, for what the user
should see in the app, in the Saved library. Three problems, three mechanisms:
- **Re-digging the same channels** → the **seen-channel ledger** (`seen-channels.json`): every channel ever
  SURFACED (not just analysed) is remembered and skipped. You never get the same gem twice.
- **Scratching only the surface** → the **depth dial**: a first visit to a tile is a shallow sweep (the main
  path); fertile tiles escalate to a deep re-sweep later (the side rooms). Each tile tracks its own depth.
- **Covering the whole territory** → the **tile map** (`territory-map.json`) over the markets grid, with
  frontier-aware seed choice and an explore/exploit budget.

**The fog creeps back.** Unlike a game map, a swept YouTube tile regenerates gems (new dormancies, new
breakouts). Tiles cool down for 30 days, then are eligible again.

## Files
| File | What | Written |
|---|---|---|
| `_map/seen-channels.json` | the dedup ledger and the archive's data, every channel ever surfaced | appended every run |
| `_map/territory-map.json` | tile states (open-search runs only) | merged every run |
| `_map/coverage-map.html` | the rendered fog-of-war map | overwritten every run |
| `_map/archive.html` | the rendered Inspiration Archive (whole ledger) | overwritten every run |
| `{run-folder}/shortlist.md` | the ranked list + all telemetry and discards | every run |
| `{run-folder}/mining-dashboard.html` | the shortlist dashboard | only when there are survivors |

Saved library mirror (survives a lost workspace; also what the user browses in the app): PURSUE channels in
"SCAMPER: Miner shortlist", archived and long-tail channels in "SCAMPER: Miner archive", open relics (videos) in
"SCAMPER: Miner relics" (`create_folder` once, then `save_channel` with UC ids / `save_video`). Before saving,
`list_saved_channels` on the folder so nothing is saved twice. If the ledger file is lost, rebuild its ids from
these folders.

## The ledger record (`seen-channels.json`)
One record per channel id (relics: per video id):
`{first_seen, last_seen, verdict, mode, seed, tile, subs, ratio, url, banner, avatar, opportunity, hook, axes, trig, gaps}`
- `verdict` ∈ `pursue` / `long-tail` / `archived:<tag>` / `perennial-incumbent`.
- `opportunity` (the tag) and `hook` (the one-line inspiration note + angle / belief) for archived and long-tail
  entries: they are what make the archive worth keeping.
- `axes` (Wave 1 mini vector), `trig` (`"{slug} — \"{quote}\""` or `"UNVERIFIED"`), `gaps` (array of Wave 2 gap
  flags): write what the run produced, omit the rest. They turn the ledger into a labeled, bendable, gap-mapped
  corpus over time.
- Relic records add `video_id`, `peak_views`, `published`, `mode: "relic"`.
- Existing channel: update `last_seen` and the verdict / opportunity if they changed. STATUS-FLIP channels: update
  with the new situation.
- Wave 1 sub-agents never read this file: pass each one its tile's seen ids inline.

## The tile map (`territory-map.json`)
- **Bootstrap** (missing or broken file): one tile per sub-niche of the scamper skill's `ref-markets.md` (25
  markets, 165 sub-niches), all `unexplored`. Tiles already covered by a `scamper/<Niche>/` working folder are
  `swept-deep` (a full SCAMPER session effectively mined them).
- **States:** `unexplored` (black) → `swept-shallow` (gray) → `swept-deep` (green) → `exhausted` (dry, red).
- **Per tile:** `state`, `last_swept`, `cooldown_until`, `depth`, `modes`, `found`, `survivors`, `archived`,
  `overlap_last`. Off-grid veins go in `discovered_tiles` with the same fields.
- **Coverage %** = tiles not `unexplored` ÷ all tiles.
- **Cooldown:** a `swept-*` tile whose `last_swept` is over 30 days old is eligible for re-sweep; `exhausted`
  tiles are benched 90 days.
- **After a run** (open search only): each swept tile gets `last_swept = today`, `cooldown_until = today + 30`,
  its depth, the modes appended, updated counts and `overlap_last`; state `swept-shallow` or `swept-deep` by the
  visit, or `exhausted` (cooldown + 90) per the exhaustion rule. Stamp `updated = today`. Create `_map/` if
  missing.
- **Exhaustion** ("is the hole dry?"): overlap = already_seen ÷ raw_unique from Wave 1's COVERAGE line. > 0.70
  with ≈0 new survivors → exhausted. < 0.40 with healthy survivors → fertile.

## The explore/exploit split
| Coverage | Split | new-ground / re-sweep / wildcard |
|---|---|---|
| < 25% | Explorer | 70 / 20 / 10 |
| 25–60% | Balanced | 50 / 35 / 15 |
| > 60% | Prospector | 30 / 60 / 10 |
The user can force one. A user seed skips the split.
- **New ground → frontier tiles:** `unexplored` tiles ADJACENT to explored ones (explore the edge of the
  unlocked region, not the random middle), plus one second-order adjacency leap off a nearby explored tile each
  (squirrel rule) so the run jumps INTO new fog.
- **Re-sweep → cooled tiles:** past the 30-day cooldown, oldest `last_swept` first, never `exhausted`. A
  `swept-shallow` tile that had survivors escalates to deep; a cooled `swept-deep` tile gets a fresh shallow
  re-sweep to harvest regenerated gems.
- **Wildcard → far fog:** ONE `unexplored` tile deliberately far from everything explored (`brain-16` volatile
  band). Rotate the pick run to run (e.g. the least-recently considered tile) so it isn't the same corner.
- Whatever the split, phrase each pick as a narrow vein (SKILL.md Step 1.4). Once coverage is high and the
  eligible tiles are cooling, the real new ground is off-grid veins the grid doesn't contain.
- Map fully explored / nothing eligible: say so, re-sweep the oldest cooled tiles, ask for a manual vein.

## Run folder naming
`scamper/_mining/{YYYY-MM-DD}__{source-theme}__{outcome}/`, descriptive and unique, never a bare "auto".
- `source-theme`: the source (`fog` for open search, `lib`, `perennial`, `relic`) + a 1–3 word kebab tag for the
  run's defining seed cluster: `fog-frontier`, `fog-frequency-audio`, `fog-newground`, `lib-saved-enriched`,
  `perennial-self-sufficiency`. Derived from what was actually mined.
- `outcome`, once verdicts are in: `{N}pursue` optionally + a 1–3 word standout (`4pursue-masc-collapse-deepsea`,
  `1pursue`, `0pursue`), `go` / `nogo` (perennial), or a status when unfinished (`wave2-blocked`, `partial`,
  `visual-down`). No shortlist: the outcome may be left off.
- Same name exists: append `-2`, `-3`. Always under `_mining/`.
- One session = one folder. A resumed run writes its final files into the same folder (keep the superseded one as
  `round1-partial-shortlist.md`).

## The three dashboards (write the HTML yourself; show with `show_visual`, check with `preview_visual`)
Self-contained pages (no outside scripts); channel and video names are links built from ids; thumbnails load
from `https://i.ytimg.com/vi/<video_id>/hqdefault.jpg`.

**Mining shortlist** (`mining-dashboard.html`, light theme). Title "Mining Shortlist — {modes · seed · date}".
A sticky control bar: text search, sort (score, ratio, subs, peak views), mode chips (dormant / terminated /
live) and a result count. A grid of cards sorted by conviction score, one per PURSUE (and optionally the
top archived): the peak video's thumbnail with mode badges top-left and the ratio (e.g. "75×") bottom-right; a
thin score bar; channel name + subs; the peak title with views and date; signal pills for demand (LIVE / ALIVE /
MIGRATED / DEAD), supply (WIDE OPEN / OPEN / NARROW / SATURATED), footage and death cause; the angle and the
latent belief; "why not obvious"; and the handoff line (next: scamper-analyze {handle}).

**Coverage map** (`coverage-map.html`, dark theme). Header with the date and a big coverage % next to a meter bar
split into shallow / deep / exhausted, plus a legend. Filter chips by state. Then one row per market of small
tiles (one per sub-niche, coloured by state, with a badge for survivors). Clicking a tile opens a side panel:
market, sub-niche, state, last swept, depth, cooldown date, found / survivors / archived counts, the list of its
channels (name link, subs, ratio, mode, verdict) and the request that mines it ("mine <sub-niche> deep"). The
"come back to the start and see what's unlocked, then click to go there" screen. Built from the tile map + the
ledger.

**Inspiration Archive** (`archive.html`, dark theme). Built from the WHOLE ledger (cumulative, all runs): every
`archived:*` and `long-tail` entry, never pursued ones (they are in shortlists). A search box (name, niche, tag,
hook, axes, trigger), a mode select, a sort select (newest seen, ratio, subs), clickable tag chips with counts
and a result count. Cards: a face strip (the channel banner, else the avatar, else the channel's initials on a
gradient), name link, ratio, subs · mode · niche, the opportunity tag, the inspiration hook, and when present
the axes string, the trigger and the gap flags. When the user asks for the archive filtered ("show the archive
for maritime"), pre-fill the search with it. This is the database you mine instead of researching cold.

Show the map or archive on request without mining. On a 0-survivor run skip the shortlist dashboard but still
refresh the map and archive.
