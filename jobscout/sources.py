"""Fetch job postings from public job-board APIs and normalise them.

Every fetcher returns a list of dicts with the keys:
id, source, company, title, location, url, apply_url, description, posted_at
"""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone

import requests

from .places import country_name

HEADERS = {"User-Agent": "job-scout/0.1 (personal job search tool)"}
TIMEOUT = 30


def _get(url: str, params: dict | None = None):
    r = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()


def html_to_text(s: str | None) -> str:
    if not s:
        return ""
    s = html.unescape(s)  # Greenhouse double-escapes its HTML
    s = re.sub(r"<(br|/p|/li|/h\d|/div)[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<li[^>]*>", "\n• ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    return re.sub(r"\n\s*\n+", "\n\n", s).strip()


def _iso_from_ms(ms) -> str | None:
    if not ms:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).isoformat(timespec="seconds")


def fetch_greenhouse(company: str) -> list[dict]:
    data = _get(f"https://boards-api.greenhouse.io/v1/boards/{company}/jobs", {"content": "true"})
    out = []
    for j in data.get("jobs", []):
        locs = [(j.get("location") or {}).get("name") or ""]
        locs += [o.get("name") or "" for o in j.get("offices") or []]
        out.append({
            "id": f"greenhouse:{company}:{j['id']}",
            "source": "greenhouse",
            "company": company,
            "title": j.get("title", "").strip(),
            "location": " | ".join(dict.fromkeys(l for l in locs if l)),
            "url": j.get("absolute_url"),
            "apply_url": j.get("absolute_url"),
            "description": html_to_text(j.get("content")),
            "posted_at": j.get("first_published") or j.get("updated_at"),
        })
    return out


def fetch_lever(company: str) -> list[dict]:
    data = _get(f"https://api.lever.co/v0/postings/{company}", {"mode": "json"})
    out = []
    for j in data:
        cats = j.get("categories") or {}
        locs = [cats.get("location") or ""] + list(cats.get("allLocations") or [])
        if j.get("workplaceType") == "remote":
            locs.append("Remote")
        if j.get("country"):
            locs.append(country_name(j["country"]).title())
        parts = [j.get("descriptionPlain") or ""]
        for lst in j.get("lists") or []:
            parts.append(f"{lst.get('text', '')}\n{html_to_text(lst.get('content'))}")
        parts.append(j.get("additionalPlain") or "")
        out.append({
            "id": f"lever:{company}:{j['id']}",
            "source": "lever",
            "company": company,
            "title": (j.get("text") or "").strip(),
            "location": " | ".join(dict.fromkeys(l for l in locs if l)),
            "url": j.get("hostedUrl"),
            "apply_url": j.get("applyUrl") or j.get("hostedUrl"),
            "description": "\n\n".join(p for p in parts if p).strip(),
            "posted_at": _iso_from_ms(j.get("createdAt")),
        })
    return out


def fetch_ashby(company: str) -> list[dict]:
    data = _get(f"https://api.ashbyhq.com/posting-api/job-board/{company}",
                {"includeCompensation": "true"})
    out = []
    for j in data.get("jobs", []):
        if j.get("isListed") is False:
            continue
        locs = [j.get("location") or ""]
        locs += [s.get("location") or "" for s in j.get("secondaryLocations") or []]
        country = (((j.get("address") or {}).get("postalAddress") or {}).get("addressCountry"))
        if country:
            locs.append("India" if country.upper() == "IND" else country_name(country).title()
                        if len(country) == 2 else country)
        if j.get("isRemote") or j.get("workplaceType") == "Remote":
            locs.append("Remote")
        desc = j.get("descriptionPlain") or html_to_text(j.get("descriptionHtml"))
        comp = (j.get("compensation") or {}).get("compensationTierSummary")
        if comp:
            desc += f"\n\nCompensation: {comp}"
        out.append({
            "id": f"ashby:{company}:{j['id']}",
            "source": "ashby",
            "company": company,
            "title": (j.get("title") or "").strip(),
            "location": " | ".join(dict.fromkeys(l for l in locs if l)),
            "url": j.get("jobUrl"),
            "apply_url": j.get("applyUrl") or j.get("jobUrl"),
            "description": desc.strip(),
            "posted_at": j.get("publishedAt"),
        })
    return out


FETCHERS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever, "ashby": fetch_ashby}
