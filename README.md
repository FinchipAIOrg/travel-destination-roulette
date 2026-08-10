# travel-destination-roulette

「旅行目的地轮盘」— random travel destination **inspiration**, drawn from a
curated offline pool of 146 real, well-known cities and places spanning 7
world regions. This is an idea-generation tool, not a booking engine: it
returns names and a real one-line fact, never prices, availability, visas,
or travel-advisory information.

```bash
python3 travel_destination_roulette.py examples/draw_seeded.json
echo '{"mode":"draw","trip_types":["beach","relaxation"],"region":"asia","count":3,"seed":42}' | python3 travel_destination_roulette.py
```

Python 3.9+. No `pip install`. No API key. No network call. Nothing is
written to disk.

---

## What this is / is not

| | |
|---|---|
| **Is** | A curated, static, hand-built pool of 146 real destinations, filterable by trip-type interest and region, drawn 1-5 at a time. |
| **Is** | Deterministic when you pass a `seed` — same input, same draw, every time. |
| **Is not** | A flight/hotel search, a booking engine, or a price/availability checker. |
| **Is not** | A visa/entry-requirement or travel-advisory/safety source. |
| **Is not** | A live feed — the pool ships inside the Python file and only changes with a new Skill version. |

## Input

| Field | Type | Meaning |
|---|---|---|
| `mode` | string | `"draw"` (the only mode). Required. |
| `trip_types` | array of strings | Required, non-empty. 1+ values from the fixed 12-value enum (below). A destination matches if it shares **at least one** tag with this list. |
| `region` | string | Required. One of the fixed 8-value enum (below), including `"any"` for worldwide. |
| `count` | integer | Optional, default `1`, max `5`. How many distinct destinations to draw. |
| `seed` | integer | Optional. Supply it for a fully reproducible draw; omit it for real randomness. |

### `trip_types` enum (12 values)

```
beach, nature_outdoor, culture_history, city_urban, adventure,
food, nightlife, relaxation, romantic, family, budget_backpacking, luxury
```

### `region` enum (8 values)

```
africa, asia, europe, north_america, south_america, oceania, middle_east, any
```

`any` = worldwide, matches every region. Region classification notes:
Turkey is grouped under `middle_east` (common travel-industry convention);
Russia's Moscow / Saint Petersburg are grouped under `europe`; Egypt is
under `africa`.

An unrecognized value in either enum field is `BAD_INPUT` — never a silent
fallback or a silently dropped item.

## Output

```jsonc
{
  "ok": true, "skill": "travel-destination-roulette", "version": "0.1.0", "mode": "draw",
  "data": {
    "destinations": [
      {
        "name": "Zanzibar", "country": "Tanzania", "region": "africa",
        "trip_types": ["beach", "relaxation", "romantic"],
        "matched_trip_types": ["beach", "relaxation"],
        "why_visit": "Stone Town is a UNESCO World Heritage Site; the island is known for spice plantations and white-sand beaches."
      }
    ],
    "requested": { "trip_types": [...], "region": "...", "count": 1, "seed": null },
    "counts": { "pool_size_total": 146, "pool_size_filtered": 7, "count_requested": 1, "count_returned": 1 },
    "deterministic": false,
    "digest": "…verbatim rendered text…",
    "notes": [ "…curated-snapshot disclaimer…", "…determinism note…" ]
  }
}
```

Errors print `{"ok": false, …, "error": {"code", "message"}}` and exit `1`.
Codes: `BAD_INPUT`, `UNKNOWN_MODE`, `NO_MATCHING_DESTINATIONS`, `INTERNAL`.
A Python traceback is never printed.

## Determinism

Pass an integer `seed` and the draw is fully reproducible — the Skill uses
`random.Random(seed)`, never the shared global `random` module, and never
embeds a timestamp in its output. Two runs of the identical input then
produce byte-for-byte identical stdout:

```bash
python3 travel_destination_roulette.py examples/draw_seeded.json > run1.json
python3 travel_destination_roulette.py examples/draw_seeded.json > run2.json
diff run1.json run2.json   # empty
```

Omit `seed` and the Skill uses real randomness (`random.Random()`,
self-seeded from OS entropy) — different runs of the same input are
expected to return different destinations. That is intended behavior, not
a bug.

## The curated pool

146 hand-picked, real, well-known destinations across the 7 region tags:

| Region | Count |
|---|---|
| `europe` | 32 |
| `asia` | 29 |
| `north_america` | 22 |
| `africa` | 20 |
| `south_america` | 17 |
| `oceania` | 13 |
| `middle_east` | 13 |

Every entry carries a real one-line `why_visit` fact — a named landmark, a
UNESCO World Heritage listing, or a well-known specialty — sourced from
general knowledge at build time. This is a **static snapshot**, not a live
feed: no prices, no current opening hours, no visa rules, no
travel-advisory data. Verify all of that independently before booking or
traveling.

## Never fabricates

If the `region` + `trip_types` filter matches **zero** entries, the Skill
returns a `NO_MATCHING_DESTINATIONS` error instead of guessing:

```bash
echo '{"mode":"draw","trip_types":["budget_backpacking"],"region":"middle_east","count":1}' | python3 travel_destination_roulette.py
```

```json
{"ok": false, "skill": "travel-destination-roulette", "version": "0.1.0", "error": {"code": "NO_MATCHING_DESTINATIONS", "message": "No destination in the curated pool of 146 matches region='middle_east' with trip_types=['budget_backpacking']. Try a broader region (e.g. 'any') or a different / additional trip_type."}}
```

If the filter matches **fewer** entries than the requested `count`, the
Skill returns as many *distinct* destinations as it has and says so in
`data.notes` — it never repeats or invents an entry to pad the count.

## Examples

| File | What it is |
|---|---|
| `examples/draw_seeded.json` | **The benchmark's deterministic example.** `region: asia`, `trip_types: [beach, relaxation]`, `count: 3`, `seed: 42`. Byte-identical stdout on every run. |
| `examples/draw_basic.json` | A normal call with no `seed` (`region: europe`, `trip_types: [culture_history, romantic]`, `count: 2`) — real randomness, varies run to run. |
| `examples/draw_empty_filter.json` | A deliberately empty-match filter (`region: middle_east`, `trip_types: [budget_backpacking]`) that exercises `NO_MATCHING_DESTINATIONS`. |

## License

MIT — see [LICENSE](LICENSE). Copyright (c) 2026 FinChip.
