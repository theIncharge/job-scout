"""Cheap rule-based filtering, run before any (paid) AI scoring."""
from __future__ import annotations

import re
from functools import lru_cache

from .places import COUNTRIES, OPEN_REMOTE, REGIONS, normalise

def _has(text: str, words: list[str]) -> bool:
    for w in words:
        pat = w if w.startswith(r"\b") else r"(?<![a-z])" + re.escape(w) + r"(?![a-z])"
        if re.search(pat, text):
            return True
    return False


@lru_cache(maxsize=32)
def _place_words(home: str, extra_home: tuple, authorised: tuple) -> tuple[list, list, list, list]:
    """(home words, authorised words, open-remote words, words that restrict a role elsewhere)."""
    home_set = {home}
    auth_set = {normalise(a) for a in authorised}
    home_words = list(COUNTRIES.get(home, [home] if home else [])) + [w.lower() for w in extra_home]
    auth_words = [w for a in auth_set for w in COUNTRIES.get(a, [a])]
    open_words = OPEN_REMOTE + [r for r, members in REGIONS.items() if members & home_set]
    other = [w for c, words in COUNTRIES.items() if c not in home_set | auth_set for w in words]
    other += [r for r, members in REGIONS.items() if not members & home_set]
    return home_words, auth_words, open_words, other


def location_bucket(location: str, prefs: dict) -> str | None:
    """priority_city | home | authorised | remote | abroad | None (not eligible)."""
    cfg = prefs.get("location") or {}
    loc = (location or "").lower()
    home_words, auth_words, open_words, other_words = _place_words(
        normalise(cfg.get("home_country", "")), tuple(cfg.get("extra_home_places") or ()),
        tuple(cfg.get("also_authorised_in") or ()))
    if _has(loc, [c.lower() for c in cfg.get("priority_cities") or []]):
        return "priority_city"
    if _has(loc, home_words):
        return "home" if cfg.get("include_rest_of_country", True) else None
    if _has(loc, auth_words):
        return "authorised"
    if cfg.get("include_remote", True) and _has(loc, ["remote", "distributed", "work from home", "wfh"]
                                                 + open_words):
        # Remote only counts if no other country/region is named ("Remote - California" is US-only).
        if not _has(loc, other_words):
            return "remote"
    if cfg.get("abroad", "sponsorship") in ("sponsorship", "any"):
        return "abroad"
    return None


TOPIC = re.compile(r"sponsor|visa|relocat|work permit|immigration|h-?1b|blue card")
NEGATION = re.compile(r"\b(not|no|unable|cannot|can't|won't|don't|doesn't|isn't|aren't|without|ineligible|"
                      r"must (already )?(be|have)|only consider|legally authori[sz]ed|right to work)\b")
POSITIVE = re.compile(
    r"visa sponsorship|sponsor(ing|s|ship)?\b.{0,30}\b(visa|work permit)|(will|can|do|does|happy to|able to|may) sponsor"
    r"|sponsorship\b.{0,20}\b(available|offered|provided|possible|support)|relocat\w*\b.{0,25}\b(support|assist\w*|package"
    r"|bonus|benefit|help|provided|offered|available|covered)|(support|assist|help)\w*\b.{0,25}\brelocat|immigration "
    r"(support|assistance)|blue card|skilled worker visa|h-?1b (transfer|sponsorship)")


def sponsorship(description: str) -> str:
    """yes | no | unknown, judged sentence by sentence from the job description.

    Any sentence about visas/relocation that is negated ("not eligible for visa sponsorship",
    "relocation assistance will not be provided", "must be authorized to work") counts as "no".
    """
    d = (description or "").lower().replace("\n", ". ")
    found_yes = False
    for sent in re.split(r"(?<=[.!?;])\s+|\s*•\s*", d):
        if not TOPIC.search(sent):
            continue
        if NEGATION.search(sent):
            return "no"
        if POSITIVE.search(sent):
            found_yes = True
    return "yes" if found_yes else "unknown"


def title_ok(title: str, prefs: dict) -> tuple[bool, str]:
    t = title.lower()
    if not _has(t, [w.lower() for w in prefs.get("title_include", [])]):
        return False, "title matches none of title_include"
    for w in prefs.get("title_exclude", []):
        if _has(t, [w.lower()]):
            return False, f"title contains '{w}'"
    return True, ""


def evaluate(job: dict, prefs: dict) -> tuple[str | None, bool, str]:
    bucket = location_bucket(job["location"], prefs)
    if bucket is None:
        return None, False, "location not eligible"
    ok, why = title_ok(job["title"], prefs)
    if not ok:
        return bucket, False, why
    if bucket == "abroad" and (prefs.get("location") or {}).get("abroad", "sponsorship") == "sponsorship":
        sp = sponsorship(job.get("description", ""))
        if sp != "yes":
            return bucket, False, ("abroad: posting says no visa sponsorship" if sp == "no"
                                   else "abroad: no mention of visa sponsorship")
    return bucket, True, "passed filters"
