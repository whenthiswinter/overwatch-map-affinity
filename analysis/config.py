import datetime
import json
import os

import snapshots

SEASON_MAP = {
    1: 21,
    2: 22,
    3: 23,
    4: 24,
    5: 25,
}

# The patch in progress lives in data/snapshots/state.json, which
# detect_patch.py updates when Blizzard's numbers reset. Each patch has an id
# ("S5", "S5-mid", "S5-mid-2" for a later reset in the same half) plus the
# season / midseason label its slices are filed under.
SNAPSHOT_DIR = snapshots.SNAPSHOT_DIR
PATCH_STATE_PATH = os.path.join(SNAPSHOT_DIR, "state.json")


def load_patch_state():
    with open(PATCH_STATE_PATH, encoding="utf-8") as f:
        return json.load(f)


def current_patch(state=None):
    state = state or load_patch_state()
    return next(p for p in state["patches"] if p["id"] == state["current"])


# The patch currently in progress (a season or a midseason half). Until it has
# run long enough for its data to settle, its slices are left out of every
# hero-map pair that has data from earlier patches. Pairs whose only data is
# this patch (new or reworked heroes, new maps, in a season's first half) still
# use it, flagged as provisional.
#
# "Settled" = MATURITY_DAYS since the patch started, counted to the newest
# snapshot. Measured on S5's 22 daily snapshots (analysis/check_maturity.py,
# 2026-11-04): from day 14 on, adding the patch never made the all-seasons
# numbers worse at predicting a left-out half (days 7-13: within noise, but
# above zero), and day 14 is the first day S5's own numbers were closer to
# their final values than two whole halves are to each other. Was a 21-day
# placeholder. Rerun the check when each patch ends.
MATURITY_DAYS = 14

def latest_snapshot_date():
    dates = [f[:10] for f in os.listdir(SNAPSHOT_DIR) if f.endswith(".json.gz")] if os.path.isdir(SNAPSHOT_DIR) else []
    return max(dates) if dates else None


_state = load_patch_state()
_current = current_patch(_state)
CURRENT_PATCH = _current
CURRENT_SEASON = _current["season"]
CURRENT_IS_MIDSEASON = _current["is_midseason"]
DATA_THROUGH = latest_snapshot_date()
DAYS_INTO_PATCH = (
    (datetime.date.fromisoformat(DATA_THROUGH) - datetime.date.fromisoformat(_current["started"])).days
    if DATA_THROUGH else 0
)
CURRENT_PATCH_MATURE = DAYS_INTO_PATCH >= MATURITY_DAYS

# Map slices with a pick rate below this (%) are dropped. Checked 2026-10-21:
# such slices scatter 3-5x more than normal ones and sit systematically lower
# (heroes get dropped where they're losing). Of the options tested, 1% gave the
# most reproducible pair averages (split-half r 0.547; no cut 0.543, 2% 0.459,
# 3% 0.379, pick-rate weighting 0.519), and its selection bias averages 0.08.
MIN_PICK_RATE = 1.0

# A hero-map pair needs at least this many qualifying season/tier/region
# slices before we'll report a delta for it (unless fewer are even possible,
# see build_dataset.max_possible_slices). Checked 2026-10-21: pairs it hides
# are thin because the hero is rarely played there, their slices are much
# noisier than the noise model assumes, and there's too little held-out data
# to validate the model on them. In the main view it hides nothing.
MIN_SAMPLE_SIZE = 3

# Earliest season we accept data from for a hero: their release, or their
# most recent rework. Keyed by canonical slug (see canonical_slug). Use x.5
# for a midseason release or rework (5.5 = from S5 midseason on).
# Heroes and maps that first appear in the snapshots don't need an entry:
# detect_patch.py records when it first saw them (state.json "first_seen") and
# that's used instead. Entries here are for what the data can't tell:
# reworks, and OWTics' fake pre-release rows (Doctrine).
HERO_VALID_FROM_SEASON = {
    "sierra": 2,
    "shion": 3,
    "dmon": 4,
    "doctrine": 5,
    "sombra": 5,   # reworked, Damage -> Support
    "roadhog": 5,  # reworked
}

MAP_VALID_FROM_SEASON = {
    "watchpoint-gibraltar": 1,
    "antarctic-peninsula": 2,
    "neon-junction": 3,
    "paraiso": 4,
    "eichenwalde": 4,
    "busan": 4,
    "blizzard-world": 6,  # reworked for Season 6 (user, 2026-12-09)
}

FIRST_SEEN = _state.get("first_seen", {"heroes": {}, "maps": {}})

# Roles, names and map modes come from the newest snapshot (Blizzard's own
# listing, see the bottom of this file). These hand-written tables are only the
# fallback for heroes and maps that are no longer in it.
_FALLBACK_MAP_MODES = {
    "circuit-royal": "Escort", "dorado": "Escort", "grimsvotn": "Escort", "havana": "Escort", "junkertown": "Escort",
    "rialto": "Escort", "route-66": "Escort", "shambali-monastery": "Escort", "watchpoint-gibraltar": "Escort",
    "blizzard-world": "Hybrid", "eichenwalde": "Hybrid", "hollywood": "Hybrid", "kings-row": "Hybrid",
    "midtown": "Hybrid", "neon-junction": "Hybrid", "numbani": "Hybrid", "paraiso": "Hybrid",
    "antarctic-peninsula": "Control", "busan": "Control", "ilios": "Control", "lijiang-tower": "Control",
    "nepal": "Control", "oasis": "Control", "samoa": "Control",
    "colosseo": "Push", "esperanca": "Push", "new-queen-street": "Push", "runasapi": "Push",
    "aatlis": "Flashpoint", "new-junk-city": "Flashpoint", "suravasa": "Flashpoint",
}

# Canonical hero slugs follow Blizzard's rates page (overwatch.blizzard.com/rates),
# which is where live data comes from. Older OWTics caches use other spellings.
SLUG_ALIASES = {
    "jetpackcat": "jetpack-cat",
    "junkerqueen": "junker-queen",
    "soldier76": "soldier-76",
    "wreckingball": "wrecking-ball",
    "lúcio": "lucio",
    "torbjörn": "torbjorn",
}

HERO_NAMES = {
    "dmon": "D.Mon", "dva": "D.Va", "lucio": "Lúcio", "soldier-76": "Soldier: 76", "torbjorn": "Torbjörn",
}

_FALLBACK_HERO_ROLES = {
    "dmon": "Tank", "domina": "Tank", "doomfist": "Tank", "dva": "Tank", "hazard": "Tank",
    "junker-queen": "Tank", "mauga": "Tank", "orisa": "Tank", "ramattra": "Tank", "reinhardt": "Tank",
    "roadhog": "Tank", "sigma": "Tank", "winston": "Tank", "wrecking-ball": "Tank", "zarya": "Tank",

    "anran": "Damage", "ashe": "Damage", "bastion": "Damage", "cassidy": "Damage",
    "echo": "Damage", "emre": "Damage", "freja": "Damage", "genji": "Damage",
    "hanzo": "Damage", "junkrat": "Damage", "mei": "Damage", "pharah": "Damage",
    "reaper": "Damage", "shion": "Damage", "sierra": "Damage", "sojourn": "Damage",
    "soldier-76": "Damage", "symmetra": "Damage", "torbjorn": "Damage", "tracer": "Damage",
    "vendetta": "Damage", "venture": "Damage", "widowmaker": "Damage",

    "ana": "Support", "baptiste": "Support", "brigitte": "Support", "doctrine": "Support",
    "illari": "Support", "jetpack-cat": "Support", "juno": "Support", "kiriko": "Support",
    "lifeweaver": "Support", "lucio": "Support", "mercy": "Support", "mizuki": "Support",
    "moira": "Support", "sombra": "Support", "wuyang": "Support", "zenyatta": "Support",
}

_roster = snapshots.latest_roster()
HERO_ROLES = {**_FALLBACK_HERO_ROLES, **{h: v["role"] for h, v in _roster["heroes"].items()}}
MAP_MODES = {**_FALLBACK_MAP_MODES, **{m: v["mode"] for m, v in _roster["maps"].items()}}
_SNAPSHOT_NAMES = {h: v["name"] for h, v in _roster["heroes"].items()}
_SNAPSHOT_MAP_NAMES = {m: v["name"] for m, v in _roster["maps"].items()}

TIERS = ["MASTER", "GRANDMASTER_AND_CHAMPION"]
REGIONS = ["AMER", "EU", "ASIA", "KOREA"]


def canonical_slug(slug):
    key = slug.strip().lower().replace(" ", "-").replace("_", "-").replace(":", "").replace(".", "")
    return SLUG_ALIASES.get(key, key)


def hero_role(slug):
    return HERO_ROLES.get(canonical_slug(slug), "Damage")


def hero_name(slug):
    slug = canonical_slug(slug)
    return _SNAPSHOT_NAMES.get(slug) or HERO_NAMES.get(slug, slug.replace("-", " ").title())


_LOWERCASE_WORDS = {"of", "the", "and", "de", "du"}


def tidy_name(name):
    """Blizzard's listing has a few odd cases ("NEON JUNCTION", "Circuit royal")."""
    if name.isupper():
        name = name.title()
    words = name.split(" ")
    return " ".join(w if i and w in _LOWERCASE_WORDS else (w[:1].upper() + w[1:] if w.islower() else w) for i, w in enumerate(words))


def map_name(map_slug):
    """Blizzard's own map name (King's Row, Paraíso, Watchpoint: Gibraltar)."""
    name = _SNAPSHOT_MAP_NAMES.get(map_slug)
    return tidy_name(name) if name else map_slug.replace("-", " ").title()


def hero_valid_from(hero_slug):
    hero_slug = canonical_slug(hero_slug)
    return HERO_VALID_FROM_SEASON.get(hero_slug, FIRST_SEEN["heroes"].get(hero_slug, 1))


def map_valid_from(map_slug):
    return MAP_VALID_FROM_SEASON.get(map_slug, FIRST_SEEN["maps"].get(map_slug, 1))


def valid_from(hero_slug, map_slug):
    return max(hero_valid_from(hero_slug), map_valid_from(map_slug))


def period(season, is_midseason=False):
    """Seasons and their midseason halves on one scale: S5 = 5, S5 midseason = 5.5.
    Valid-from entries can use either, e.g. 5.5 for a midseason rework."""
    return season + (0.5 if is_midseason else 0)


CURRENT_PERIOD = period(CURRENT_SEASON, CURRENT_IS_MIDSEASON)


def is_provisional(hero_slug, map_slug):
    """True when a pair's only usable data is the still-immature current patch."""
    return not CURRENT_PATCH_MATURE and valid_from(hero_slug, map_slug) >= CURRENT_PERIOD


def in_current_patch(hero_slug, map_slug, season, is_midseason=False):
    """For the "this patch only" view: current-period slices the pair is valid for."""
    p = period(season, is_midseason)
    return p == CURRENT_PERIOD and p >= valid_from(hero_slug, map_slug)


def season_usable(hero_slug, map_slug, season, is_midseason=False):
    """Whether a slice from this season / half counts for this hero-map pair."""
    p = period(season, is_midseason)
    if p < valid_from(hero_slug, map_slug):
        return False
    if p == CURRENT_PERIOD and not CURRENT_PATCH_MATURE:
        return is_provisional(hero_slug, map_slug)
    return True
