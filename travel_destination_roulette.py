#!/usr/bin/env python3
"""
FinChip Studio Skill: travel-destination-roulette

「旅行目的地轮盘」— given a set of trip-type preferences and a geographic
region, randomly draws one or more real-world travel destinations from a
curated, static reference pool of well-known cities and places.

This is an INSPIRATION / IDEA-GENERATION tool, not a booking engine and not
a live-data service:

- The destination pool below is a hand-curated SNAPSHOT of well-known real
  places (real cities, real countries, real landmarks/UNESCO status/famous
  specialties). It is bundled with the Skill, not fetched from any API.
- It carries NO current prices, NO flight/hotel availability, NO visa or
  entry requirements, and NO live travel-advisory/safety information. All
  of that changes constantly and must be verified independently before
  booking or traveling.
- It will NEVER invent a destination that is not in the curated pool to
  hit a requested `count` — a filtered pool smaller than `count` returns
  fewer (documented) results instead of fabricating extras.

Determinism: pass an integer `seed` and identical input ALWAYS produces
byte-identical stdout (uses `random.Random(seed)`, never the global
`random` module). Omit `seed` and the draw uses real randomness, which is
expected to differ run to run.

Output envelope:
  success -> {"ok": true,  "skill": ..., "version": ..., "mode": ..., "data": {...}}
  error   -> {"ok": false, "skill": ..., "version": ..., "error": {"code", "message"}}

Zero network. Zero API key. Nothing is written to the filesystem.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from typing import Any, Dict, List, Optional

SKILL_NAME = "travel-destination-roulette"
SKILL_VERSION = "0.1.0"

VALID_MODES = ("draw",)

# ---------------------------------------------------------------------------
# Fixed enums (documented in SKILL.md / README.md — keep in sync)
# ---------------------------------------------------------------------------

# 12 trip-type tags. Every destination in DESTINATIONS carries a subset of
# these as its `trip_types`. `trip_types` in the input is a non-empty list
# drawn from this exact set; an unrecognized value is BAD_INPUT.
TRIP_TYPES = (
    "beach",
    "nature_outdoor",
    "culture_history",
    "city_urban",
    "adventure",
    "food",
    "nightlife",
    "relaxation",
    "romantic",
    "family",
    "budget_backpacking",
    "luxury",
)

# 7 real geographic regions used as the `region` tag on every destination,
# plus "any" (worldwide, matches every region) as a valid INPUT value only —
# "any" is never used as a destination's own region tag.
REGIONS = (
    "africa",
    "asia",
    "europe",
    "north_america",
    "south_america",
    "oceania",
    "middle_east",
)
VALID_REGION_INPUTS = REGIONS + ("any",)

DEFAULT_COUNT = 1
MAX_COUNT = 5

# Region-classification notes (documented, not an omission):
# - Turkey (Istanbul, Cappadocia) is tagged "middle_east" here, a common
#   travel-industry grouping, even though Istanbul geographically straddles
#   Europe and Asia.
# - Russia's Moscow and Saint Petersburg are tagged "europe" (both cities
#   sit in European Russia).
# - Egypt is tagged "africa" (its standard continental classification),
#   including Red Sea coastal areas.


class RouletteError(Exception):
    """Raised for user-facing errors. `code` becomes the error envelope code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


# ---------------------------------------------------------------------------
# The curated destination pool
# ---------------------------------------------------------------------------
# Static reference data, NOT a live feed. Every `why_visit` line is a real,
# well-known, checkable fact (a landmark, a UNESCO listing, a well-known
# specialty) about a real place — nothing here is invented. Prices,
# availability, opening hours, visa rules and safety advisories are NOT
# included and change constantly; verify those independently.

DESTINATIONS: List[Dict[str, Any]] = [
    # ---- Africa ----------------------------------------------------------
    {"name": "Marrakech", "country": "Morocco", "region": "africa",
     "trip_types": ("culture_history", "food", "city_urban"),
     "why_visit": "Historic medina is a UNESCO World Heritage Site, famed for the Jemaa el-Fnaa square and its maze of souks."},
    {"name": "Cape Town", "country": "South Africa", "region": "africa",
     "trip_types": ("nature_outdoor", "city_urban", "beach", "adventure"),
     "why_visit": "Table Mountain National Park rises directly above the city; a short drive reaches the Cape of Good Hope."},
    {"name": "Cairo", "country": "Egypt", "region": "africa",
     "trip_types": ("culture_history",),
     "why_visit": "Home to the Giza Pyramid Complex and the Great Sphinx, the last surviving Wonder of the Ancient World."},
    {"name": "Zanzibar", "country": "Tanzania", "region": "africa",
     "trip_types": ("beach", "relaxation", "romantic"),
     "why_visit": "Stone Town is a UNESCO World Heritage Site; the island is known for spice plantations and white-sand beaches."},
    {"name": "Serengeti National Park", "country": "Tanzania", "region": "africa",
     "trip_types": ("nature_outdoor", "adventure", "luxury"),
     "why_visit": "UNESCO World Heritage Site famous for the annual Great Migration of over a million wildebeest."},
    {"name": "Victoria Falls", "country": "Zambia / Zimbabwe", "region": "africa",
     "trip_types": ("nature_outdoor", "adventure"),
     "why_visit": "UNESCO World Heritage Site (Mosi-oa-Tunya) and one of the world's largest waterfalls by combined width and height."},
    {"name": "Fes", "country": "Morocco", "region": "africa",
     "trip_types": ("culture_history", "budget_backpacking"),
     "why_visit": "Home to the University of Al Quaraouiyine, recognized by Guinness World Records as the oldest existing degree-granting university, founded in 859 AD."},
    {"name": "Luxor", "country": "Egypt", "region": "africa",
     "trip_types": ("culture_history",),
     "why_visit": "Site of the Valley of the Kings and Karnak Temple Complex, part of the Ancient Thebes UNESCO World Heritage Site."},
    {"name": "Maasai Mara", "country": "Kenya", "region": "africa",
     "trip_types": ("nature_outdoor", "adventure", "luxury"),
     "why_visit": "Renowned for its exceptional population of lions, leopards and cheetahs, and the annual wildebeest migration from the Serengeti."},
    {"name": "Nairobi", "country": "Kenya", "region": "africa",
     "trip_types": ("city_urban", "adventure", "family"),
     "why_visit": "One of the only capital cities with a national park inside its limits, home to black rhinos and giraffes minutes from downtown."},
    {"name": "Seychelles", "country": "Seychelles", "region": "africa",
     "trip_types": ("beach", "luxury", "romantic"),
     "why_visit": "Granite-island archipelago whose Aldabra Atoll is a UNESCO World Heritage Site and one of the world's largest coral atolls."},
    {"name": "Mauritius", "country": "Mauritius", "region": "africa",
     "trip_types": ("beach", "luxury", "romantic", "family"),
     "why_visit": "Indian Ocean island nation ringed by coral reefs, known for Le Morne Brabant and turquoise lagoons."},
    {"name": "Essaouira", "country": "Morocco", "region": "africa",
     "trip_types": ("beach", "budget_backpacking", "culture_history"),
     "why_visit": "UNESCO-listed medina known for its 18th-century sea-facing ramparts and strong Atlantic winds that draw windsurfers."},
    {"name": "Kruger National Park", "country": "South Africa", "region": "africa",
     "trip_types": ("nature_outdoor", "adventure", "family"),
     "why_visit": "One of Africa's largest game reserves, home to the Big Five across roughly two million hectares."},
    {"name": "Addis Ababa", "country": "Ethiopia", "region": "africa",
     "trip_types": ("culture_history", "food", "budget_backpacking"),
     "why_visit": "Gateway to the rock-hewn churches of Lalibela and home to the National Museum's early hominid fossils."},
    {"name": "Lalibela", "country": "Ethiopia", "region": "africa",
     "trip_types": ("culture_history",),
     "why_visit": "Famous for 11 medieval monolithic rock-cut churches, a UNESCO World Heritage Site carved directly into volcanic bedrock."},
    {"name": "Cape Coast", "country": "Ghana", "region": "africa",
     "trip_types": ("culture_history",),
     "why_visit": "Home to Cape Coast Castle, part of a UNESCO World Heritage Site documenting the transatlantic slave trade."},
    {"name": "Dakar", "country": "Senegal", "region": "africa",
     "trip_types": ("culture_history", "city_urban", "food"),
     "why_visit": "Gateway to Gorée Island, a UNESCO World Heritage Site and memorial to the Atlantic slave trade."},
    {"name": "Sossusvlei", "country": "Namibia", "region": "africa",
     "trip_types": ("nature_outdoor", "adventure"),
     "why_visit": "Namib-Naukluft Park is home to some of the tallest sand dunes on Earth, some rising over 300 meters."},
    {"name": "Sal Island", "country": "Cape Verde", "region": "africa",
     "trip_types": ("beach", "relaxation", "budget_backpacking"),
     "why_visit": "Volcanic island off West Africa known for constant trade winds that make it a top windsurfing and kitesurfing destination."},

    # ---- Asia --------------------------------------------------------------
    {"name": "Kyoto", "country": "Japan", "region": "asia",
     "trip_types": ("culture_history", "food", "relaxation"),
     "why_visit": "Former imperial capital with 17 UNESCO World Heritage sites, including Kinkaku-ji, plus thousands of vermilion torii gates at Fushimi Inari Shrine."},
    {"name": "Tokyo", "country": "Japan", "region": "asia",
     "trip_types": ("city_urban", "food", "nightlife", "luxury"),
     "why_visit": "World's most populous metropolitan area, known for blending centuries-old temples with neon-lit districts like Shibuya and Shinjuku."},
    {"name": "Bali", "country": "Indonesia", "region": "asia",
     "trip_types": ("beach", "relaxation", "romantic", "nature_outdoor"),
     "why_visit": "Known for terraced rice paddies, volcanic peaks, and Hindu temples like Tanah Lot and Uluwatu."},
    {"name": "Bangkok", "country": "Thailand", "region": "asia",
     "trip_types": ("city_urban", "food", "nightlife", "budget_backpacking"),
     "why_visit": "Famous for ornate temples such as Wat Arun and Wat Phra Kaew, and one of the world's most active street-food scenes."},
    {"name": "Chiang Mai", "country": "Thailand", "region": "asia",
     "trip_types": ("culture_history", "budget_backpacking", "nature_outdoor"),
     "why_visit": "Old city ringed by a centuries-old moat and walls, home to hundreds of Buddhist temples including Wat Phra That Doi Suthep."},
    {"name": "Siem Reap", "country": "Cambodia", "region": "asia",
     "trip_types": ("culture_history", "adventure"),
     "why_visit": "Gateway to Angkor Wat, the largest religious monument in the world and centerpiece of a UNESCO World Heritage Site."},
    {"name": "Hanoi", "country": "Vietnam", "region": "asia",
     "trip_types": ("culture_history", "food", "city_urban", "budget_backpacking"),
     "why_visit": "Thousand-year-old Old Quarter of narrow streets, each historically named for the trade once sold there."},
    {"name": "Ha Long Bay", "country": "Vietnam", "region": "asia",
     "trip_types": ("nature_outdoor", "adventure", "romantic"),
     "why_visit": "UNESCO World Heritage Site famous for thousands of limestone karsts and isles rising from emerald waters."},
    {"name": "Ho Chi Minh City", "country": "Vietnam", "region": "asia",
     "trip_types": ("city_urban", "food", "nightlife", "budget_backpacking"),
     "why_visit": "Vietnam's largest city, known for French colonial landmarks like the Notre-Dame Cathedral Basilica and its street-food culture."},
    {"name": "Kathmandu", "country": "Nepal", "region": "asia",
     "trip_types": ("culture_history", "adventure", "budget_backpacking"),
     "why_visit": "Kathmandu Valley holds seven UNESCO World Heritage Sites and serves as the main gateway to Himalayan trekking."},
    {"name": "Everest Base Camp", "country": "Nepal", "region": "asia",
     "trip_types": ("adventure", "nature_outdoor"),
     "why_visit": "Trekking route to the base of Mount Everest, the world's highest peak at 8,849 meters."},
    {"name": "Jaipur", "country": "India", "region": "asia",
     "trip_types": ("culture_history", "city_urban"),
     "why_visit": "Known as the 'Pink City'; the Amber Fort and Hawa Mahal are part of the Jaipur City UNESCO World Heritage Site."},
    {"name": "Agra", "country": "India", "region": "asia",
     "trip_types": ("culture_history", "romantic"),
     "why_visit": "Home to the Taj Mahal, a UNESCO World Heritage Site and a New7Wonders of the World monument completed in 1653."},
    {"name": "Alleppey", "country": "India", "region": "asia",
     "trip_types": ("nature_outdoor", "relaxation", "romantic"),
     "why_visit": "Famous for palm-lined Kerala backwaters explored by traditional houseboats."},
    {"name": "Goa", "country": "India", "region": "asia",
     "trip_types": ("beach", "nightlife", "budget_backpacking", "relaxation"),
     "why_visit": "Former Portuguese colony known for its beaches, baroque churches, and laid-back nightlife."},
    {"name": "Beijing", "country": "China", "region": "asia",
     "trip_types": ("culture_history", "city_urban"),
     "why_visit": "Home to the Forbidden City and gateway to the Great Wall of China, both UNESCO World Heritage Sites."},
    {"name": "Xi'an", "country": "China", "region": "asia",
     "trip_types": ("culture_history",),
     "why_visit": "Home to the Terracotta Army, thousands of life-sized clay soldiers discovered in 1974 near the tomb of China's first emperor."},
    {"name": "Shanghai", "country": "China", "region": "asia",
     "trip_types": ("city_urban", "food", "nightlife", "luxury"),
     "why_visit": "China's largest city, known for the Bund's riverfront skyline and the classical Yu Garden."},
    {"name": "Guilin", "country": "China", "region": "asia",
     "trip_types": ("nature_outdoor", "romantic"),
     "why_visit": "Renowned for its dramatic karst-mountain landscape along the Li River, a scene reproduced on the 20-yuan banknote."},
    {"name": "Seoul", "country": "South Korea", "region": "asia",
     "trip_types": ("city_urban", "food", "nightlife", "culture_history"),
     "why_visit": "Home to five grand Joseon-dynasty palaces, including Gyeongbokgung; nearby Changdeokgung is a UNESCO World Heritage Site."},
    {"name": "Jeju Island", "country": "South Korea", "region": "asia",
     "trip_types": ("nature_outdoor", "romantic", "beach"),
     "why_visit": "Volcanic island and UNESCO World Heritage Site centered on Hallasan, South Korea's tallest mountain."},
    {"name": "Singapore", "country": "Singapore", "region": "asia",
     "trip_types": ("city_urban", "food", "luxury", "family"),
     "why_visit": "City-state known for the futuristic Gardens by the Bay and its hawker centers, several with Michelin-starred stalls."},
    {"name": "Kuala Lumpur", "country": "Malaysia", "region": "asia",
     "trip_types": ("city_urban", "food", "culture_history"),
     "why_visit": "Home to the Petronas Towers, the tallest twin towers in the world and once the tallest buildings on Earth."},
    {"name": "Luang Prabang", "country": "Laos", "region": "asia",
     "trip_types": ("culture_history", "relaxation", "budget_backpacking"),
     "why_visit": "UNESCO World Heritage town known for its saffron-robed monks' morning alms procession and French colonial architecture."},
    {"name": "Yangon", "country": "Myanmar", "region": "asia",
     "trip_types": ("culture_history",),
     "why_visit": "Home to the Shwedagon Pagoda, a gilded stupa widely regarded as the most sacred Buddhist site in Myanmar."},
    {"name": "Maldives", "country": "Maldives", "region": "asia",
     "trip_types": ("beach", "luxury", "romantic"),
     "why_visit": "Archipelago of coral islands in the Indian Ocean known for overwater bungalows and among the world's lowest average elevations."},
    {"name": "Sigiriya", "country": "Sri Lanka", "region": "asia",
     "trip_types": ("culture_history", "nature_outdoor", "adventure"),
     "why_visit": "Ancient rock fortress and UNESCO World Heritage Site, its summit reached via stairways past 5th-century frescoes."},
    {"name": "Paro", "country": "Bhutan", "region": "asia",
     "trip_types": ("nature_outdoor", "culture_history", "adventure"),
     "why_visit": "Home to Paro Taktsang (Tiger's Nest Monastery), built into a cliff face roughly 900 meters above the valley floor."},
    {"name": "Hong Kong", "country": "Hong Kong SAR, China", "region": "asia",
     "trip_types": ("city_urban", "food", "nightlife", "luxury"),
     "why_visit": "Known for its dense skyline over Victoria Harbour, best seen from Victoria Peak or during the nightly Symphony of Lights."},

    # ---- Europe --------------------------------------------------------------
    {"name": "Paris", "country": "France", "region": "europe",
     "trip_types": ("city_urban", "culture_history", "romantic", "luxury", "food"),
     "why_visit": "Home to the Louvre, the world's most-visited art museum, and the Eiffel Tower, completed in 1889."},
    {"name": "Rome", "country": "Italy", "region": "europe",
     "trip_types": ("culture_history", "city_urban", "food", "romantic"),
     "why_visit": "Historic centre is a UNESCO World Heritage Site anchored by the Colosseum and neighboring Vatican City."},
    {"name": "Venice", "country": "Italy", "region": "europe",
     "trip_types": ("romantic", "culture_history", "luxury"),
     "why_visit": "Built across more than 100 small islands linked by canals; its historic centre is a UNESCO World Heritage Site."},
    {"name": "Florence", "country": "Italy", "region": "europe",
     "trip_types": ("culture_history", "romantic", "food"),
     "why_visit": "Birthplace of the Renaissance; its historic centre, home to the Uffizi Gallery, is a UNESCO World Heritage Site."},
    {"name": "Amalfi Coast", "country": "Italy", "region": "europe",
     "trip_types": ("romantic", "beach", "luxury", "nature_outdoor"),
     "why_visit": "UNESCO World Heritage Site known for cliffside towns like Positano strung along a dramatic Tyrrhenian coastline."},
    {"name": "Cinque Terre", "country": "Italy", "region": "europe",
     "trip_types": ("romantic", "nature_outdoor", "beach"),
     "why_visit": "UNESCO World Heritage Site made up of five colorful cliffside fishing villages linked by coastal trails."},
    {"name": "Barcelona", "country": "Spain", "region": "europe",
     "trip_types": ("city_urban", "culture_history", "nightlife", "beach"),
     "why_visit": "Home to Antoni Gaudí's unfinished Sagrada Família basilica, under construction since 1882."},
    {"name": "Seville", "country": "Spain", "region": "europe",
     "trip_types": ("culture_history", "romantic", "food"),
     "why_visit": "Home to the Alcázar of Seville, a UNESCO World Heritage Site and one of the oldest royal palaces still in use in Europe."},
    {"name": "Santorini", "country": "Greece", "region": "europe",
     "trip_types": ("romantic", "beach", "luxury"),
     "why_visit": "Famous for whitewashed, blue-domed buildings perched on cliffs above a volcanic caldera."},
    {"name": "Athens", "country": "Greece", "region": "europe",
     "trip_types": ("culture_history", "city_urban"),
     "why_visit": "Home to the Acropolis and Parthenon, monumental structures dating to the 5th century BC."},
    {"name": "Mykonos", "country": "Greece", "region": "europe",
     "trip_types": ("nightlife", "beach", "luxury"),
     "why_visit": "Known for whitewashed windmills, Cycladic architecture, and one of the Mediterranean's liveliest nightlife scenes."},
    {"name": "Lisbon", "country": "Portugal", "region": "europe",
     "trip_types": ("city_urban", "culture_history", "food", "budget_backpacking"),
     "why_visit": "Known for the Belém Tower, a UNESCO World Heritage Site, and its historic hillside tram lines."},
    {"name": "Porto", "country": "Portugal", "region": "europe",
     "trip_types": ("food", "culture_history", "budget_backpacking"),
     "why_visit": "Birthplace of Port wine; its riverside historic centre is a UNESCO World Heritage Site."},
    {"name": "Amsterdam", "country": "Netherlands", "region": "europe",
     "trip_types": ("city_urban", "culture_history", "nightlife"),
     "why_visit": "Known for its 17th-century canal ring, a UNESCO World Heritage Site lined with narrow gabled houses."},
    {"name": "London", "country": "United Kingdom", "region": "europe",
     "trip_types": ("city_urban", "culture_history", "luxury", "food"),
     "why_visit": "Home to the Tower of London and Westminster Abbey, both UNESCO World Heritage Sites."},
    {"name": "Edinburgh", "country": "United Kingdom", "region": "europe",
     "trip_types": ("culture_history", "city_urban"),
     "why_visit": "Its Old and New Towns form a UNESCO World Heritage Site, overlooked by the medieval Edinburgh Castle."},
    {"name": "Reykjavik", "country": "Iceland", "region": "europe",
     "trip_types": ("nature_outdoor", "adventure", "romantic"),
     "why_visit": "Gateway to the Blue Lagoon geothermal spa and the Golden Circle route of geysers and waterfalls."},
    {"name": "Prague", "country": "Czech Republic", "region": "europe",
     "trip_types": ("culture_history", "romantic", "nightlife", "budget_backpacking"),
     "why_visit": "Its historic centre, overlooked by Prague Castle, is a UNESCO World Heritage Site."},
    {"name": "Vienna", "country": "Austria", "region": "europe",
     "trip_types": ("culture_history", "luxury", "romantic"),
     "why_visit": "Historic centre is a UNESCO World Heritage Site, home to the Habsburgs' Schönbrunn Palace."},
    {"name": "Budapest", "country": "Hungary", "region": "europe",
     "trip_types": ("culture_history", "nightlife", "relaxation", "budget_backpacking"),
     "why_visit": "Known for its thermal baths and the Danube riverbanks lined with the Buda Castle Quarter, a UNESCO World Heritage Site."},
    {"name": "Berlin", "country": "Germany", "region": "europe",
     "trip_types": ("city_urban", "culture_history", "nightlife"),
     "why_visit": "Home to the Brandenburg Gate and preserved sections of the Berlin Wall."},
    {"name": "Munich", "country": "Germany", "region": "europe",
     "trip_types": ("culture_history", "food", "nightlife"),
     "why_visit": "Home to the annual Oktoberfest, the world's largest Volksfest and beer festival."},
    {"name": "Interlaken", "country": "Switzerland", "region": "europe",
     "trip_types": ("adventure", "nature_outdoor", "luxury"),
     "why_visit": "Base for exploring the Jungfrau region, including the Jungfraujoch, Europe's highest-altitude railway station."},
    {"name": "Dubrovnik", "country": "Croatia", "region": "europe",
     "trip_types": ("culture_history", "beach", "romantic"),
     "why_visit": "Its walled old town is a UNESCO World Heritage Site, nicknamed the 'Pearl of the Adriatic'."},
    {"name": "Plitvice Lakes", "country": "Croatia", "region": "europe",
     "trip_types": ("nature_outdoor", "adventure"),
     "why_visit": "UNESCO World Heritage Site known for a chain of 16 terraced lakes connected by waterfalls."},
    {"name": "Copenhagen", "country": "Denmark", "region": "europe",
     "trip_types": ("city_urban", "food", "family"),
     "why_visit": "Home to Tivoli Gardens, opened in 1843 and one of the oldest still-operating amusement parks in the world."},
    {"name": "Stockholm", "country": "Sweden", "region": "europe",
     "trip_types": ("city_urban", "culture_history", "luxury"),
     "why_visit": "Built across 14 islands; home to the Vasa Museum, displaying a nearly intact 17th-century warship."},
    {"name": "Bergen", "country": "Norway", "region": "europe",
     "trip_types": ("nature_outdoor", "adventure"),
     "why_visit": "Gateway to the Norwegian fjords; its Bryggen wharf district is a UNESCO World Heritage Site."},
    {"name": "Geiranger", "country": "Norway", "region": "europe",
     "trip_types": ("nature_outdoor", "adventure", "romantic"),
     "why_visit": "Geirangerfjord is part of the West Norwegian Fjords UNESCO World Heritage Site, framed by waterfalls like the Seven Sisters."},
    {"name": "Dublin", "country": "Ireland", "region": "europe",
     "trip_types": ("culture_history", "nightlife", "city_urban"),
     "why_visit": "Home to Trinity College and the 9th-century illuminated manuscript the Book of Kells."},
    {"name": "Moscow", "country": "Russia", "region": "europe",
     "trip_types": ("culture_history", "city_urban"),
     "why_visit": "Home to the Kremlin and Red Square, a UNESCO World Heritage Site at the historic heart of the city."},
    {"name": "Saint Petersburg", "country": "Russia", "region": "europe",
     "trip_types": ("culture_history", "luxury"),
     "why_visit": "Home to the Hermitage Museum, one of the largest and oldest museums in the world with over three million items."},

    # ---- North America ---------------------------------------------------
    {"name": "New York City", "country": "United States", "region": "north_america",
     "trip_types": ("city_urban", "culture_history", "nightlife", "food", "luxury"),
     "why_visit": "Home to the Statue of Liberty, a UNESCO World Heritage Site, and the 843-acre Central Park."},
    {"name": "San Francisco", "country": "United States", "region": "north_america",
     "trip_types": ("city_urban", "food", "culture_history"),
     "why_visit": "Known for the Golden Gate Bridge, completed in 1937, and its historic cable car system."},
    {"name": "Los Angeles", "country": "United States", "region": "north_america",
     "trip_types": ("city_urban", "nightlife", "luxury", "beach"),
     "why_visit": "Home to Hollywood and the Getty Center, with beaches like Santa Monica and Venice nearby."},
    {"name": "Las Vegas", "country": "United States", "region": "north_america",
     "trip_types": ("nightlife", "luxury", "adventure"),
     "why_visit": "Famous for its casino resorts and entertainment along the Las Vegas Strip, and a common gateway to the Grand Canyon."},
    {"name": "Miami", "country": "United States", "region": "north_america",
     "trip_types": ("beach", "nightlife", "luxury"),
     "why_visit": "Known for the Art Deco Historic District in South Beach and a large Latin American cultural influence."},
    {"name": "New Orleans", "country": "United States", "region": "north_america",
     "trip_types": ("food", "nightlife", "culture_history"),
     "why_visit": "Known for its French Quarter architecture, birthplace-of-jazz heritage, and Mardi Gras celebrations."},
    {"name": "Grand Canyon", "country": "United States", "region": "north_america",
     "trip_types": ("nature_outdoor", "adventure"),
     "why_visit": "UNESCO World Heritage Site carved by the Colorado River, reaching depths of over 1,800 meters."},
    {"name": "Yellowstone National Park", "country": "United States", "region": "north_america",
     "trip_types": ("nature_outdoor", "adventure", "family"),
     "why_visit": "World's first national park, established in 1872; a UNESCO World Heritage Site known for the Old Faithful geyser."},
    {"name": "Maui", "country": "United States", "region": "north_america",
     "trip_types": ("beach", "nature_outdoor", "romantic", "relaxation"),
     "why_visit": "Hawaiian island home to Haleakalā National Park and the winding, waterfall-lined Road to Hana."},
    {"name": "Banff National Park", "country": "Canada", "region": "north_america",
     "trip_types": ("nature_outdoor", "adventure", "romantic"),
     "why_visit": "Canada's oldest national park (1885), part of the Canadian Rocky Mountain Parks UNESCO World Heritage Site."},
    {"name": "Toronto", "country": "Canada", "region": "north_america",
     "trip_types": ("city_urban", "food", "family"),
     "why_visit": "Home to the CN Tower, which held the record for the world's tallest freestanding structure from 1975 to 2007."},
    {"name": "Vancouver", "country": "Canada", "region": "north_america",
     "trip_types": ("city_urban", "nature_outdoor", "food"),
     "why_visit": "Consistently ranked among the world's most livable cities, framed by the Coast Mountains and the Pacific."},
    {"name": "Quebec City", "country": "Canada", "region": "north_america",
     "trip_types": ("culture_history", "romantic"),
     "why_visit": "Its historic district is a UNESCO World Heritage Site and the only North American city north of Mexico to retain its fortified walls."},
    {"name": "Whistler", "country": "Canada", "region": "north_america",
     "trip_types": ("adventure", "nature_outdoor", "luxury"),
     "why_visit": "Home to Whistler Blackcomb, one of the largest ski resorts in North America."},
    {"name": "Mexico City", "country": "Mexico", "region": "north_america",
     "trip_types": ("culture_history", "food", "city_urban"),
     "why_visit": "Built atop the ancient Aztec capital Tenochtitlan; its historic centre is a UNESCO World Heritage Site."},
    {"name": "Cancun", "country": "Mexico", "region": "north_america",
     "trip_types": ("beach", "family", "luxury", "nightlife"),
     "why_visit": "Caribbean coastline of white-sand beaches and a common gateway to the ancient Maya city of Chichén Itzá."},
    {"name": "Chichen Itza", "country": "Mexico", "region": "north_america",
     "trip_types": ("culture_history", "adventure"),
     "why_visit": "Ancient Maya city and UNESCO World Heritage Site, home to the step-pyramid El Castillo, a New7Wonders monument."},
    {"name": "Tulum", "country": "Mexico", "region": "north_america",
     "trip_types": ("beach", "culture_history", "budget_backpacking"),
     "why_visit": "Known for Maya ruins perched on cliffs directly above the Caribbean Sea."},
    {"name": "Oaxaca", "country": "Mexico", "region": "north_america",
     "trip_types": ("food", "culture_history", "budget_backpacking"),
     "why_visit": "Renowned for its cuisine and historic centre, a UNESCO World Heritage Site with Zapotec and Mixtec heritage."},
    {"name": "Arenal", "country": "Costa Rica", "region": "north_america",
     "trip_types": ("nature_outdoor", "adventure", "family"),
     "why_visit": "Home to the Arenal Volcano and cloud forests; Costa Rica's national tourism board cites the country as holding roughly 5% of the world's known species on 0.03% of its landmass."},
    {"name": "Ambergris Caye", "country": "Belize", "region": "north_america",
     "trip_types": ("beach", "adventure", "nature_outdoor"),
     "why_visit": "Fronts the Belize Barrier Reef, a UNESCO World Heritage Site and the second-largest barrier reef system in the world."},
    {"name": "Havana", "country": "Cuba", "region": "north_america",
     "trip_types": ("culture_history", "nightlife", "city_urban"),
     "why_visit": "Old Havana is a UNESCO World Heritage Site known for colonial architecture and vintage American cars."},

    # ---- South America -----------------------------------------------------
    {"name": "Rio de Janeiro", "country": "Brazil", "region": "south_america",
     "trip_types": ("beach", "nightlife", "city_urban", "adventure"),
     "why_visit": "Home to Christ the Redeemer, a New7Wonders of the World monument overlooking Copacabana and Ipanema beaches."},
    {"name": "Sao Paulo", "country": "Brazil", "region": "south_america",
     "trip_types": ("city_urban", "food", "nightlife"),
     "why_visit": "Brazil's largest city and one of the most populous in the world, known for its diverse dining scene."},
    {"name": "Iguazu Falls", "country": "Argentina / Brazil", "region": "south_america",
     "trip_types": ("nature_outdoor", "adventure", "family"),
     "why_visit": "UNESCO World Heritage Site comprising roughly 275 individual waterfalls along a 2.7-kilometer cliff."},
    {"name": "Buenos Aires", "country": "Argentina", "region": "south_america",
     "trip_types": ("city_urban", "nightlife", "culture_history", "food"),
     "why_visit": "Known for tango, European-style architecture, and the historic Teatro Colón opera house."},
    {"name": "El Calafate", "country": "Argentina", "region": "south_america",
     "trip_types": ("nature_outdoor", "adventure"),
     "why_visit": "Gateway to the Perito Moreno Glacier, one of the few glaciers in the world still advancing."},
    {"name": "Torres del Paine", "country": "Chile", "region": "south_america",
     "trip_types": ("nature_outdoor", "adventure"),
     "why_visit": "Chilean national park famous for its granite towers and network of turquoise glacial lakes."},
    {"name": "Machu Picchu", "country": "Peru", "region": "south_america",
     "trip_types": ("culture_history", "adventure"),
     "why_visit": "15th-century Inca citadel, a UNESCO World Heritage Site and New7Wonders of the World monument."},
    {"name": "Cusco", "country": "Peru", "region": "south_america",
     "trip_types": ("culture_history", "adventure"),
     "why_visit": "Former capital of the Inca Empire and UNESCO World Heritage Site, the main gateway to Machu Picchu."},
    {"name": "Lima", "country": "Peru", "region": "south_america",
     "trip_types": ("food", "culture_history", "city_urban"),
     "why_visit": "Widely regarded as one of the world's leading culinary capitals, with several restaurants ranked among the World's 50 Best."},
    {"name": "Cartagena", "country": "Colombia", "region": "south_america",
     "trip_types": ("beach", "culture_history", "romantic"),
     "why_visit": "Its walled colonial old town is a UNESCO World Heritage Site on the Caribbean coast."},
    {"name": "Bogota", "country": "Colombia", "region": "south_america",
     "trip_types": ("city_urban", "culture_history", "food"),
     "why_visit": "Home to the Gold Museum, housing the world's largest collection of pre-Hispanic gold artifacts."},
    {"name": "Galapagos Islands", "country": "Ecuador", "region": "south_america",
     "trip_types": ("nature_outdoor", "adventure", "luxury"),
     "why_visit": "UNESCO World Heritage Site whose unique wildlife helped inspire Charles Darwin's theory of evolution."},
    {"name": "Quito", "country": "Ecuador", "region": "south_america",
     "trip_types": ("culture_history", "city_urban"),
     "why_visit": "Its historic centre was among the first sites ever inscribed on the UNESCO World Heritage list, in 1978."},
    {"name": "Uyuni Salt Flat", "country": "Bolivia", "region": "south_america",
     "trip_types": ("nature_outdoor", "adventure"),
     "why_visit": "World's largest salt flat, covering roughly 10,580 square kilometers of the Bolivian Altiplano."},
    {"name": "Santiago", "country": "Chile", "region": "south_america",
     "trip_types": ("city_urban", "food", "nature_outdoor"),
     "why_visit": "Framed by the Andes, and a common gateway to Chile's Central Valley wine country."},
    {"name": "Easter Island", "country": "Chile", "region": "south_america",
     "trip_types": ("culture_history", "adventure"),
     "why_visit": "Rapa Nui National Park, a UNESCO World Heritage Site, holds nearly 900 monumental moai statues."},
    {"name": "Montevideo", "country": "Uruguay", "region": "south_america",
     "trip_types": ("beach", "city_urban", "relaxation"),
     "why_visit": "Known for its historic Ciudad Vieja quarter and the Rambla, one of the world's longest continuous waterfront promenades."},

    # ---- Oceania -----------------------------------------------------------
    {"name": "Sydney", "country": "Australia", "region": "oceania",
     "trip_types": ("city_urban", "beach", "culture_history", "nightlife"),
     "why_visit": "Home to the Sydney Opera House, a UNESCO World Heritage Site opened in 1973."},
    {"name": "Melbourne", "country": "Australia", "region": "oceania",
     "trip_types": ("city_urban", "food", "culture_history"),
     "why_visit": "Consistently ranked among the world's most livable cities, known for its laneway cafe culture."},
    {"name": "Great Barrier Reef", "country": "Australia", "region": "oceania",
     "trip_types": ("nature_outdoor", "adventure", "luxury"),
     "why_visit": "World's largest coral reef system, a UNESCO World Heritage Site stretching over 2,300 kilometers."},
    {"name": "Uluru", "country": "Australia", "region": "oceania",
     "trip_types": ("culture_history", "nature_outdoor", "adventure"),
     "why_visit": "Sacred sandstone monolith to the Anangu people and a UNESCO World Heritage Site."},
    {"name": "Gold Coast", "country": "Australia", "region": "oceania",
     "trip_types": ("beach", "family", "adventure"),
     "why_visit": "Known for its surf beaches and high-rise skyline along Australia's eastern coast."},
    {"name": "Auckland", "country": "New Zealand", "region": "oceania",
     "trip_types": ("city_urban", "nature_outdoor", "adventure"),
     "why_visit": "Built on and around 53 volcanic cones, giving it the nickname 'City of Sails' for its harbor culture."},
    {"name": "Queenstown", "country": "New Zealand", "region": "oceania",
     "trip_types": ("adventure", "nature_outdoor", "luxury"),
     "why_visit": "Known as the adventure capital of the world and birthplace of commercial bungee jumping in 1988."},
    {"name": "Milford Sound", "country": "New Zealand", "region": "oceania",
     "trip_types": ("nature_outdoor", "romantic", "adventure"),
     "why_visit": "Fiord within Fiordland National Park, part of the Te Wahipounamu UNESCO World Heritage Site."},
    {"name": "Rotorua", "country": "New Zealand", "region": "oceania",
     "trip_types": ("culture_history", "nature_outdoor", "family"),
     "why_visit": "Known for geothermal geysers and mud pools alongside a strong living Maori cultural heritage."},
    {"name": "Mamanuca Islands", "country": "Fiji", "region": "oceania",
     "trip_types": ("beach", "luxury", "romantic", "relaxation"),
     "why_visit": "Archipelago of over 330 islands in the South Pacific known for coral reefs and overwater bungalows."},
    {"name": "Bora Bora", "country": "French Polynesia", "region": "oceania",
     "trip_types": ("beach", "luxury", "romantic"),
     "why_visit": "Volcanic island ringed by a turquoise lagoon and barrier reef, famous for its overwater bungalow resorts."},
    {"name": "Tahiti", "country": "French Polynesia", "region": "oceania",
     "trip_types": ("beach", "romantic", "luxury"),
     "why_visit": "Largest island of French Polynesia, known for black-sand beaches and the extinct volcano Mount Orohena."},
    {"name": "Rarotonga", "country": "Cook Islands", "region": "oceania",
     "trip_types": ("beach", "relaxation", "budget_backpacking"),
     "why_visit": "Known for the Muri Lagoon and traditional Polynesian culture in the South Pacific."},

    # ---- Middle East ---------------------------------------------------------
    {"name": "Istanbul", "country": "Turkey", "region": "middle_east",
     "trip_types": ("culture_history", "city_urban", "food"),
     "why_visit": "The only city in the world spanning two continents; home to the 6th-century Hagia Sophia."},
    {"name": "Cappadocia", "country": "Turkey", "region": "middle_east",
     "trip_types": ("adventure", "romantic", "nature_outdoor"),
     "why_visit": "Famous for fairy-chimney rock formations and sunrise hot-air balloon flights over the valley."},
    {"name": "Dubai", "country": "United Arab Emirates", "region": "middle_east",
     "trip_types": ("city_urban", "luxury", "adventure", "nightlife"),
     "why_visit": "Home to the Burj Khalifa, the tallest building in the world at 828 meters."},
    {"name": "Abu Dhabi", "country": "United Arab Emirates", "region": "middle_east",
     "trip_types": ("culture_history", "luxury", "family"),
     "why_visit": "Home to the Sheikh Zayed Grand Mosque, one of the largest mosques in the world, completed in 2007."},
    {"name": "Petra", "country": "Jordan", "region": "middle_east",
     "trip_types": ("culture_history", "adventure"),
     "why_visit": "Ancient rock-cut city and UNESCO World Heritage Site, a New7Wonders of the World monument."},
    {"name": "Wadi Rum", "country": "Jordan", "region": "middle_east",
     "trip_types": ("adventure", "nature_outdoor"),
     "why_visit": "Desert valley and UNESCO World Heritage Site known as the 'Valley of the Moon' for its red-sand landscape."},
    {"name": "Jerusalem", "country": "Israel / Palestinian Territories", "region": "middle_east",
     "trip_types": ("culture_history",),
     "why_visit": "Its Old City is a UNESCO World Heritage Site sacred to Judaism, Christianity, and Islam."},
    {"name": "Tel Aviv", "country": "Israel", "region": "middle_east",
     "trip_types": ("city_urban", "beach", "nightlife"),
     "why_visit": "Known for its 'White City' collection of Bauhaus architecture, a UNESCO World Heritage Site."},
    {"name": "Muscat", "country": "Oman", "region": "middle_east",
     "trip_types": ("culture_history", "adventure", "nature_outdoor"),
     "why_visit": "Known for the Sultan Qaboos Grand Mosque and easy access to the rugged Hajar Mountains."},
    {"name": "Doha", "country": "Qatar", "region": "middle_east",
     "trip_types": ("city_urban", "luxury", "culture_history"),
     "why_visit": "Home to the Museum of Islamic Art, designed by architect I. M. Pei."},
    {"name": "Beirut", "country": "Lebanon", "region": "middle_east",
     "trip_types": ("food", "nightlife", "culture_history"),
     "why_visit": "Known for its Mediterranean cuisine and one of the region's most vibrant nightlife scenes."},
    {"name": "Riyadh", "country": "Saudi Arabia", "region": "middle_east",
     "trip_types": ("city_urban", "culture_history"),
     "why_visit": "Gateway to AlUla and the Nabataean tombs of Hegra, Saudi Arabia's first UNESCO World Heritage Site."},
    {"name": "AlUla", "country": "Saudi Arabia", "region": "middle_east",
     "trip_types": ("culture_history", "adventure", "nature_outdoor"),
     "why_visit": "Home to Hegra, with over 100 preserved Nabataean rock-cut tombs dating to the 1st century."},
]

# Freeze each destination's trip_types as a tuple (defensive — literals above
# are already tuples, this just guards against future edits swapping in a
# mutable list, which would still serialize fine via json but should stay a
# tuple to signal "fixed tag set" at the type level).
for _dest in DESTINATIONS:
    _dest["trip_types"] = tuple(_dest["trip_types"])

POOL_SIZE = len(DESTINATIONS)


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------

def collapse(text: Any) -> str:
    if text is None:
        return ""
    return " ".join(str(text).split())


# ---------------------------------------------------------------------------
# Input readers
# ---------------------------------------------------------------------------

def read_trip_types(obj: Dict[str, Any]) -> List[str]:
    value = obj.get("trip_types")
    if value is None:
        raise RouletteError("BAD_INPUT", "Missing required field 'trip_types' (a non-empty list).")
    if not isinstance(value, list) or len(value) == 0:
        raise RouletteError("BAD_INPUT", "'trip_types' must be a non-empty list of strings.")
    result: List[str] = []
    for item in value:
        if not isinstance(item, str):
            raise RouletteError("BAD_INPUT", f"Each 'trip_types' entry must be a string, got {type(item).__name__}.")
        normalized = item.strip().lower()
        if normalized not in TRIP_TYPES:
            raise RouletteError(
                "BAD_INPUT",
                f"Unknown trip_type '{item}'. Expected one of: {', '.join(TRIP_TYPES)}.",
            )
        if normalized not in result:
            result.append(normalized)
    return result


def read_region(obj: Dict[str, Any]) -> str:
    value = obj.get("region")
    if value is None:
        raise RouletteError("BAD_INPUT", "Missing required field 'region'.")
    if not isinstance(value, str):
        raise RouletteError("BAD_INPUT", f"'region' must be a string, got {type(value).__name__}.")
    normalized = value.strip().lower()
    if normalized not in VALID_REGION_INPUTS:
        raise RouletteError(
            "BAD_INPUT",
            f"Unknown region '{value}'. Expected one of: {', '.join(VALID_REGION_INPUTS)}.",
        )
    return normalized


def read_count(obj: Dict[str, Any]) -> int:
    value = obj.get("count", DEFAULT_COUNT)
    if value is None:
        return DEFAULT_COUNT
    if isinstance(value, bool) or not isinstance(value, int):
        raise RouletteError("BAD_INPUT", f"'count' must be an integer, got {type(value).__name__}.")
    if value < 1:
        raise RouletteError("BAD_INPUT", f"'count' must be >= 1, got {value}.")
    if value > MAX_COUNT:
        raise RouletteError("BAD_INPUT", f"'count' must be <= {MAX_COUNT}, got {value}.")
    return value


def read_seed(obj: Dict[str, Any]) -> Optional[int]:
    if "seed" not in obj or obj["seed"] is None:
        return None
    value = obj["seed"]
    if isinstance(value, bool) or not isinstance(value, int):
        raise RouletteError("BAD_INPUT", f"'seed' must be an integer, got {type(value).__name__}.")
    return value


# ---------------------------------------------------------------------------
# Mode: draw
# ---------------------------------------------------------------------------

def filter_pool(region: str, trip_types: List[str]) -> List[Dict[str, Any]]:
    """Filter DESTINATIONS by region (or 'any') and by ANY overlap with the
    requested trip_types. Iterates DESTINATIONS in its fixed source order, so
    the result list order is fully deterministic (never depends on set/hash
    iteration order)."""
    requested = set(trip_types)  # membership test only — never iterated
    matches: List[Dict[str, Any]] = []
    for dest in DESTINATIONS:
        if region != "any" and dest["region"] != region:
            continue
        if not any(t in requested for t in dest["trip_types"]):
            continue
        matches.append(dest)
    return matches


def render_destination(dest: Dict[str, Any], requested_trip_types: List[str]) -> Dict[str, Any]:
    requested = set(requested_trip_types)  # membership test only
    # Canonical TRIP_TYPES order, never set-iteration order, so this list is
    # byte-identical across processes for the same inputs.
    matched = [t for t in TRIP_TYPES if t in dest["trip_types"] and t in requested]
    return {
        "name": dest["name"],
        "country": dest["country"],
        "region": dest["region"],
        "trip_types": list(dest["trip_types"]),
        "matched_trip_types": matched,
        "why_visit": dest["why_visit"],
    }


def render_digest(
    drawn: List[Dict[str, Any]],
    region: str,
    trip_types: List[str],
    count_requested: int,
    seed: Optional[int],
    pool_size_filtered: int,
) -> str:
    lines: List[str] = []
    lines.append("Travel Destination Roulette / 旅行目的地轮盘")
    lines.append(f"Region: {region}   Trip types: {', '.join(trip_types)}")
    lines.append(f"Requested count: {count_requested}   Filtered pool size: {pool_size_filtered}")
    lines.append(f"Seed: {seed if seed is not None else '(none — real randomness)'}")
    lines.append("")
    if not drawn:
        lines.append("No destinations matched this region / trip_types combination.")
    for index, dest in enumerate(drawn, start=1):
        lines.append(f"{index}. {dest['name']}, {dest['country']} ({dest['region']})")
        lines.append(f"   Matched: {', '.join(dest['matched_trip_types']) or '(none)'}")
        lines.append(f"   Why visit: {dest['why_visit']}")
    lines.append("")
    lines.append(
        "Curated static reference pool for inspiration only — not live pricing, "
        "availability, or travel-advisory data. Verify current details independently "
        "before booking or traveling."
    )
    return "\n".join(lines)


def mode_draw(obj: Dict[str, Any]) -> Dict[str, Any]:
    trip_types = read_trip_types(obj)
    region = read_region(obj)
    count = read_count(obj)
    seed = read_seed(obj)

    matches = filter_pool(region, trip_types)
    pool_size_filtered = len(matches)

    if pool_size_filtered == 0:
        raise RouletteError(
            "NO_MATCHING_DESTINATIONS",
            (
                f"No destination in the curated pool of {POOL_SIZE} matches region="
                f"'{region}' with trip_types={trip_types}. Try a broader region "
                f"(e.g. 'any') or a different / additional trip_type."
            ),
        )

    rng = random.Random(seed) if seed is not None else random.Random()
    count_returned = min(count, pool_size_filtered)
    chosen = rng.sample(matches, k=count_returned)

    drawn = [render_destination(dest, trip_types) for dest in chosen]

    notes: List[str] = [
        "This is a curated, static reference pool of well-known real-world destinations "
        "for inspiration and idea generation — not a booking engine and not a live-data "
        "service. It carries no current prices, no flight/hotel availability, and no "
        "travel-advisory or visa information; verify all of that independently before "
        "booking or traveling.",
    ]
    if count_returned < count:
        notes.append(
            f"Only {pool_size_filtered} destination(s) in the pool matched region='{region}' "
            f"with trip_types={trip_types}, fewer than the requested count={count}. "
            f"{count_returned} distinct destination(s) were returned rather than inventing "
            f"additional ones to fill the count."
        )
    if seed is None:
        notes.append(
            "No 'seed' was supplied — this draw used real randomness and will differ on "
            "the next run with the same input. Pass an explicit integer 'seed' for a "
            "reproducible draw."
        )
    else:
        notes.append(
            f"'seed'={seed} was supplied — running this exact input again will always "
            f"produce this identical draw, in this identical order."
        )

    digest = render_digest(drawn, region, trip_types, count, seed, pool_size_filtered)

    return {
        "destinations": drawn,
        "requested": {
            "trip_types": trip_types,
            "region": region,
            "count": count,
            "seed": seed,
        },
        "counts": {
            "pool_size_total": POOL_SIZE,
            "pool_size_filtered": pool_size_filtered,
            "count_requested": count,
            "count_returned": count_returned,
        },
        "deterministic": seed is not None,
        "digest": digest,
        "notes": notes,
    }


# ---------------------------------------------------------------------------
# Dispatch / envelope
# ---------------------------------------------------------------------------

DISPATCH = {
    "draw": mode_draw,
}


def run(obj: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(obj, dict):
        raise RouletteError("BAD_INPUT", "Input must be a single JSON object.")
    mode = obj.get("mode")
    if mode is None:
        raise RouletteError("BAD_INPUT", "Missing required field 'mode'.")
    if mode not in VALID_MODES:
        raise RouletteError(
            "UNKNOWN_MODE",
            f"Unknown mode '{mode}'. Expected one of: {', '.join(VALID_MODES)}.",
        )
    data = DISPATCH[mode](obj)
    return {
        "ok": True,
        "skill": SKILL_NAME,
        "version": SKILL_VERSION,
        "mode": mode,
        "data": data,
    }


def read_input(path: Optional[str]) -> Dict[str, Any]:
    if path:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                raw = handle.read()
        except OSError as exc:
            raise RouletteError("BAD_INPUT", f"Could not read input file: {exc}")
    else:
        raw = sys.stdin.read()
    if raw.strip() == "":
        raise RouletteError("BAD_INPUT", "No input provided (empty stdin/file).")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RouletteError("BAD_INPUT", f"Input is not valid JSON: {exc}")


def emit_error(code: str, message: str) -> None:
    envelope = {
        "ok": False,
        "skill": SKILL_NAME,
        "version": SKILL_VERSION,
        "error": {"code": code, "message": message},
    }
    print(json.dumps(envelope, ensure_ascii=False))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="travel_destination_roulette.py",
        description=(
            "FinChip Studio travel-destination-roulette: draws real-world travel "
            "destination inspiration from a curated, offline reference pool, filtered "
            "by trip-type preferences and geographic region."
        ),
    )
    parser.add_argument(
        "input",
        nargs="?",
        default=None,
        help="Path to a JSON input file. If omitted, the JSON object is read from stdin.",
    )
    try:
        args = parser.parse_args(argv)
        obj = read_input(args.input)
        result = run(obj)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except RouletteError as exc:
        emit_error(exc.code, exc.message)
        return 1
    except Exception as exc:  # noqa: BLE001 - never leak a traceback
        emit_error("INTERNAL", f"Unexpected error: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
