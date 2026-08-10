---
name: travel-destination-roulette
description: Use when the user wants random travel destination inspiration or idea generation — "surprise me with a trip idea", "spin a destination roulette", "pick me a random beach destination in Asia", "give me 3 city-break ideas in Europe" — given trip-type preferences (beach, nature_outdoor, culture_history, city_urban, adventure, food, nightlife, relaxation, romantic, family, budget_backpacking, luxury) and a geographic region (africa, asia, europe, north_america, south_america, oceania, middle_east, or any). Draws 1-5 destinations from a curated, offline, 146-entry pool of real well-known cities/places, each with a real one-line fact. Deterministic and reproducible when an explicit integer seed is supplied; real randomness otherwise. Offline, zero API key, zero network. NOT for: booking flights/hotels, live pricing or availability, visa/entry requirements, or travel-advisory/safety information — it is honestly an idea-generation tool over a static snapshot, not a live travel-data service.
---

# Travel Destination Roulette

「旅行目的地轮盘」— given trip-type preferences and a geographic region, this
Skill randomly draws one or more real-world travel destinations from a
curated pool, as **inspiration / idea-generation**, never as a booking tool.

## What this Skill IS and IS NOT

**IS:**
- An idea-generation tool over a hand-curated, static pool of 146 real,
  well-known cities/places spanning 7 world regions.
- Deterministic and reproducible when you pass an explicit `seed`.
- Fully offline, zero API key, zero network call, zero filesystem write.

**IS NOT:**
- A flight/hotel search or booking engine.
- A source of current prices, availability, opening hours, visa/entry
  requirements, or travel-advisory/safety information. None of that is in
  the output, ever.
- A live data feed. The pool is a fixed snapshot bundled inside
  `travel_destination_roulette.py`; it does not grow, shrink, or change
  between runs (only the Skill's own version bumps would change it).
- A source that will ever invent a destination not in the curated pool to
  satisfy a requested `count`.

## Fixed enums (read this before calling)

**`trip_types`** — required, non-empty list, 1 or more values from this
exact 12-value enum:

```
beach, nature_outdoor, culture_history, city_urban, adventure,
food, nightlife, relaxation, romantic, family, budget_backpacking, luxury
```

A destination matches the request if it shares **at least one** tag with
the requested `trip_types` (set overlap, not "must match every tag"). An
unrecognized value is `BAD_INPUT`.

**`region`** — required, exactly one value from this enum:

```
africa, asia, europe, north_america, south_america, oceania, middle_east, any
```

`any` means worldwide (matches every region). An unrecognized value is
`BAD_INPUT`, never a silent fallback to `any`.

Region classification notes (documented, not a bug):
- Turkey (Istanbul, Cappadocia) is tagged `middle_east`, a common
  travel-industry grouping, even though Istanbul geographically straddles
  Europe and Asia.
- Russia's Moscow and Saint Petersburg are tagged `europe` (both cities sit
  in European Russia).
- Egypt is tagged `africa`, its standard continental classification.

## Fixed Flow

1. Validate `mode` (`"draw"` is the only mode), `trip_types` (non-empty,
   every item in the enum, deduped order-preserving), `region` (in the
   enum), `count` (integer 1-5, default 1), `seed` (optional integer).
2. Filter the 146-entry pool: keep destinations where
   `region == "any" or destination.region == region`, **and** the
   destination's own trip-type tags overlap the requested `trip_types` by
   at least one value.
3. If the filtered pool is **empty**, return `NO_MATCHING_DESTINATIONS`
   (an error, `ok:false`) — never a guess.
4. If the filtered pool is **non-empty but smaller than `count`**, draw as
   many *distinct* destinations as the pool has and say so plainly in
   `data.notes` — never pad the list with an invented or repeated entry.
5. Draw: `random.Random(seed).sample(filtered_pool, k)` when `seed` is
   given (byte-identical stdout across repeated runs of the same input);
   `random.Random().sample(filtered_pool, k)` (real randomness, no seed)
   otherwise.
6. Return the drawn destinations plus `requested`, `counts`, `deterministic`,
   a rendered `digest`, and `notes`.

## How to call travel_destination_roulette.py

```bash
python3 travel_destination_roulette.py examples/draw_seeded.json
```

```bash
echo '{"mode":"draw","trip_types":["beach","relaxation"],"region":"asia","count":3,"seed":42}' | python3 travel_destination_roulette.py
```

### Input shape

```jsonc
{
  "mode": "draw",                       // required — the only mode
  "trip_types": ["beach", "relaxation"], // required, 1+ from the 12-value enum
  "region": "asia",                      // required — one of the 8-value enum (incl. "any")
  "count": 3,                            // optional, default 1, max 5
  "seed": 42                             // optional int — omit for real randomness
}
```

### Output

```jsonc
{
  "ok": true, "skill": "travel-destination-roulette", "version": "0.1.0", "mode": "draw",
  "data": {
    "destinations": [
      { "name", "country", "region", "trip_types", "matched_trip_types", "why_visit" }
    ],
    "requested": { "trip_types", "region", "count", "seed" },
    "counts": { "pool_size_total", "pool_size_filtered", "count_requested", "count_returned" },
    "deterministic": true,
    "digest": "…verbatim rendered text…",
    "notes": [ "…curated-snapshot disclaimer, graceful-shortfall note, determinism note…" ]
  }
}
```

## Modes

| mode | what it does |
|---|---|
| `draw` | The only mode. Validates input, filters the 146-entry pool by `region` + `trip_types` overlap, draws `count` distinct destinations (seeded or real-random), and returns `destinations` + `requested` + `counts` + `deterministic` + `digest` + `notes`. |

Any other value of `mode` is `UNKNOWN_MODE`, exit `1`.

## Success

On success the runner prints one JSON object and exits `0`:

```text
result.ok == true
result.skill == "travel-destination-roulette"
result.version == "0.1.0"
result.mode == "draw"
result.data.destinations / .requested / .counts / .deterministic / .digest / .notes present
```

Machine-checkable:

```text
len(data.destinations) == data.counts.count_returned
data.counts.count_returned <= data.counts.count_requested
data.counts.count_returned <= data.counts.pool_size_filtered <= data.counts.pool_size_total == 146
every destination in data.destinations exists in the bundled DESTINATIONS pool by (name, country)
every destination.matched_trip_types is a non-empty subset of both destination.trip_types and the requested trip_types
no two destinations in one response share the same (name, country) pair
data.deterministic == (seed was supplied)
same seed + same other inputs => byte-for-byte identical stdout across repeated runs
different seed (or no seed) with the same other inputs => draw MAY differ, and with no seed SHOULD be allowed to differ
```

## Error handling

The whole program is wrapped so a Python traceback is never printed. On any
error the Skill prints a structured envelope and exits `1`:

```json
{
  "ok": false,
  "skill": "travel-destination-roulette",
  "version": "0.1.0",
  "error": {"code": "NO_MATCHING_DESTINATIONS", "message": "No destination in the curated pool of 146 matches region='middle_east' with trip_types=['budget_backpacking']. Try a broader region (e.g. 'any') or a different / additional trip_type."}
}
```

Error codes:

- `BAD_INPUT` — input is not valid JSON, is missing `mode` / `trip_types` /
  `region`, `trip_types` is empty or contains an unrecognized value,
  `region` is unrecognized, `count` is out of `[1, 5]` or not an integer,
  or `seed` is not an integer.
- `UNKNOWN_MODE` — `mode` is not `draw`.
- `NO_MATCHING_DESTINATIONS` — the `region` + `trip_types` filter matched
  **zero** entries in the curated pool. This is the honest outcome instead
  of inventing a destination; the message suggests broadening the filter.
- `INTERNAL` — any unexpected failure (still returned as a clean envelope).

A filtered pool that is **non-empty but smaller than `count`** is NOT an
error — it is a successful, `ok:true` response with fewer distinct
destinations than requested, documented in `data.notes`.

## Examples

- `examples/draw_seeded.json` — **the offline-safe, deterministic example
  the benchmark's hard constraints run against.** `region: "asia"`,
  `trip_types: ["beach", "relaxation"]`, `count: 3`, `seed: 42`. Running it
  twice produces byte-for-byte identical stdout.
- `examples/draw_basic.json` — a normal call with no `seed`
  (`region: "europe"`, `trip_types: ["culture_history", "romantic"]`,
  `count: 2`) — real randomness, expected to vary run to run.
- `examples/draw_empty_filter.json` — a deliberately empty-match combination
  (`region: "middle_east"`, `trip_types: ["budget_backpacking"]` — no
  Middle East entry in the pool carries that tag), exercising
  `NO_MATCHING_DESTINATIONS` with zero network and zero randomness needed.

## Grounding rules (what this Skill will never do)

- Never invent a destination, country, region tag, or fact that is not one
  of the 146 hand-curated entries in `travel_destination_roulette.py`.
- Never pad a short result up to the requested `count` with a repeated or
  fabricated destination — a shortfall is documented in `data.notes`
  instead.
- Never present its output as current pricing, availability, visa
  requirements, or travel-advisory/safety information — `data.notes`
  states plainly that this is a static reference snapshot for inspiration.
- Never produce a different result for the same `seed` and the same other
  inputs — determinism uses `random.Random(seed)`, never the global
  `random` module, and no timestamp is ever embedded in the output.
- Never require an API key, token, or credential, and never make a network
  call (`permissions.network: false`).
- Never write to the filesystem (`permissions.filesystem_write: false`).
