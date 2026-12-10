"""Read daily snapshots from collect_live.py in the raw cache's slice format."""
import gzip
import json
import os
from collections import defaultdict

SNAPSHOT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "snapshots")


def snapshot_paths():
    if not os.path.isdir(SNAPSHOT_DIR):
        return []
    return sorted(os.path.join(SNAPSHOT_DIR, f) for f in os.listdir(SNAPSHOT_DIR) if f.endswith(".json.gz"))


def load_snapshot(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def save_snapshot(path, snapshot):
    tmp = path + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(snapshot, f, separators=(",", ":"))
    os.replace(tmp, path)


def latest_roster():
    """Heroes (name, role, subrole) and maps (name, mode) as Blizzard listed
    them in the newest snapshot; empty before the first snapshot exists."""
    paths = snapshot_paths()
    if not paths:
        return {"heroes": {}, "maps": {}}
    snapshot = load_snapshot(paths[-1])
    return {"heroes": snapshot["heroes"], "maps": snapshot["maps"]}


def patch_of(snapshot):
    # Snapshots from before patch ids existed (2026-10-13 to 10-20) are all S5.
    return snapshot.get("patch") or f"S{snapshot['season']}{'-mid' if snapshot.get('is_midseason') else ''}"


KOREA = "KOREA"


def has_korea(snapshot):
    return any(s["region"] == KOREA for s in snapshot["slices"])


def latest_per_patch():
    """The newest snapshot of every patch. Snapshots are cumulative since the
    patch started, so only the newest one of each patch may be counted.

    A snapshot can be missing slices: Nexon refuses some GitHub runners (all
    of Korea), and Blizzard fails some requests outright (Asia Grandmaster on
    Grimsvotn and Midtown at the Season 6 launch). Each (region, tier, map)
    slice then comes from the newest snapshot of the same patch that has it
    (cumulative too, so only a little behind, and never taken across a patch
    reset). `korea_date` is the newest day with Korea data, or None if the
    patch has none yet."""
    latest, slices, korea = {}, {}, {}
    for path in snapshot_paths():  # date-sorted, so newer slices overwrite older ones
        snapshot = load_snapshot(path)
        patch = patch_of(snapshot)
        latest[patch] = snapshot
        by_key = slices.setdefault(patch, {})
        for s in snapshot["slices"]:
            by_key[(s["region"], s["tier"], s["map"])] = s
        if has_korea(snapshot):
            korea[patch] = snapshot["date"]
    return {patch: {**snapshot, "slices": list(slices[patch].values()), "korea_date": korea.get(patch)}
            for patch, snapshot in latest.items()}


def has_rates(rates):
    """A [win rate, pick rate] cell with real numbers. Missing is None ("--"),
    and snapshots from before 2026-12-09 may hold Blizzard's -1 placeholder."""
    return all(v is not None and v >= 0 for v in rates)


def heroes_with_data(snapshot):
    return {hero for s in snapshot["slices"] for hero, rates in s["rates"].items() if has_rates(rates)}


def to_slices(snapshot):
    """Per-hero slices shaped like data/raw/*_cache.json entries:
    {season, isMidseason, tier, region, measurements: [{map: {slug}, winRate, pickRate}]}.
    Overall (all-maps) rates and cells without numbers are left out."""
    grouped = defaultdict(lambda: defaultdict(list))
    for s in snapshot["slices"]:
        if s["map"] == "all-maps":
            continue
        for hero, (win_rate, pick_rate) in s["rates"].items():
            if not has_rates((win_rate, pick_rate)):
                continue
            grouped[hero][(s["tier"], s["region"])].append({"map": {"slug": s["map"]}, "winRate": win_rate, "pickRate": pick_rate})

    is_mid = snapshot.get("is_midseason", False)
    return {
        hero: [
            {"season": snapshot["season"], "isMidseason": is_mid, "tier": tier, "region": region, "measurements": ms}
            for (tier, region), ms in sorted(by_slice.items())
        ]
        for hero, by_slice in grouped.items()
    }
