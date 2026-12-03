"""Score how well a job fits the candidate, using Claude."""
from __future__ import annotations

import json

import anthropic

SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "description": "0-100 overall fit"},
        "verdict": {"type": "string", "enum": ["strong", "good", "maybe", "skip"]},
        "location_ok": {"type": "boolean"},
        "location_note": {"type": "string"},
        "visa_sponsorship": {"type": "string", "enum": ["not needed", "offered", "not offered", "unclear"]},
        "seniority_fit": {"type": "string", "enum": ["under-qualified", "fit", "over-qualified"]},
        "comp_note": {"type": "string"},
        "matched_skills": {"type": "array", "items": {"type": "string"}},
        "missing_skills": {"type": "array", "items": {"type": "string"}},
        "summary": {"type": "string"},
    },
    "required": ["score", "verdict", "location_ok", "location_note", "visa_sponsorship", "seniority_fit", "comp_note",
                 "matched_skills", "missing_skills", "summary"],
    "additionalProperties": False,
}

# USD per million tokens (input, output), for the running cost estimate.
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}

INSTRUCTIONS = """You screen job postings for one candidate and decide how worth applying each one is.

Score 0-100 for overall fit, weighing:
- Skills and domain overlap with the resume, judged against the candidate's stated focus. Count
  transferable skills: only penalise a missing tool or language when the posting makes deep
  expertise in it a hard requirement.
- Seniority: compare the level the posting asks for with the candidate's years of experience. Roles
  needing far more experience are a stretch; roles far below their level are a poor fit.
- Location eligibility: follow the rules in <location_rules>. If a role is not eligible, set
  location_ok=false and keep the score below 30. If eligibility is ambiguous, set location_ok=true,
  set visa_sponsorship="unclear" and explain in location_note.
- Compensation: compare any stated pay with the candidate's minimum, converting currencies roughly
  and allowing for local salary levels and cost of living. If the posting states pay below the
  minimum, lower the score and say so. If pay isn't stated, write "not stated" and don't penalise.

verdict: strong (>=80), good (65-79), maybe (45-64), skip (<45).
summary: two short sentences on why, written for the candidate.
matched_skills / missing_skills: at most 6 each, the ones that matter most for this role."""


def location_rules(cfg: dict) -> str:
    loc = cfg["preferences"].get("location") or {}
    home = loc.get("home_country") or "their home country"
    auth = loc.get("also_authorised_in") or []
    abroad = loc.get("abroad", "sponsorship")
    lines = [f"The candidate can legally work in {', '.join([home] + auth)}.",
             f'Roles based there are eligible (visa_sponsorship="not needed").']
    if loc.get("priority_cities"):
        lines.append(f"Preferred cities: {', '.join(loc['priority_cities'])}.")
    if loc.get("include_remote", True):
        lines.append(f'Remote roles open to people living in {home}, or worldwide, are eligible ("not needed").')
    else:
        lines.append("The candidate does not want remote roles.")
    if abroad == "sponsorship":
        lines.append('Roles elsewhere, including remote roles limited to another country, are eligible only if '
                     'the posting offers visa sponsorship or relocation support ("offered"). Otherwise they are '
                     'not eligible ("not offered").')
    elif abroad == "any":
        lines.append("The candidate is open to applying to roles in any country; note any visa requirement.")
    else:
        lines.append("Roles in other countries are not eligible.")
    return "\n".join(lines)


def build_system(cfg: dict, resume: str) -> str:
    c, p = cfg["candidate"], cfg["preferences"]
    pay = (f"{c['min_salary']:,} {c.get('salary_currency', '')} per year" if c.get("min_salary")
           else "no minimum given")
    return (
        f"{INSTRUCTIONS}\n\n"
        f"<location_rules>\n{location_rules(cfg)}\n</location_rules>\n\n"
        f"<candidate_preferences>\n"
        f"Years of experience: {c.get('years_experience')}\n"
        f"Lives in: {c.get('current_location') or 'not stated'}\n"
        f"Minimum expected salary: {pay}\n"
        f"Focus: {(p.get('focus') or '').strip()}\n"
        f"</candidate_preferences>\n\n"
        f"<resume>\n{resume}\n</resume>"
    )


class Scorer:
    def __init__(self, cfg: dict, resume: str):
        self.cfg = cfg
        self.model = cfg["scoring"].get("model", "claude-opus-5-5")
        self.effort = cfg["scoring"].get("effort", "low")
        self.system = build_system(cfg, resume)
        self.client = anthropic.Anthropic()

    def score(self, job: dict) -> dict:
        desc = job["description"] or "(no description provided)"
        if len(desc) > 20000:
            desc = desc[:20000] + "\n[description truncated]"
        user = (
            f"<job>\nCompany: {job['company']}\nTitle: {job['title']}\n"
            f"Location: {job['location']}\n\n{desc}\n</job>"
        )
        kwargs = dict(
            model=self.model,
            max_tokens=8000,
            system=[{"type": "text", "text": self.system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user}],
            output_config={"effort": self.effort,
                           "format": {"type": "json_schema", "schema": SCHEMA}},
        )
        if self.model.startswith(("claude-opus-5", "claude-fable-5")):
            # If a safety classifier declines, retry on a suitable model inside the same call.
            resp = self.client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **kwargs)
        else:
            resp = self.client.messages.create(**kwargs)

        if resp.stop_reason == "refusal":
            raise RuntimeError("model declined to score this posting")
        if resp.stop_reason == "max_tokens":
            raise RuntimeError("response cut off (max_tokens)")
        text = next(b.text for b in resp.content if b.type == "text")
        result = json.loads(text)
        result["score"] = max(0, min(100, int(result["score"])))
        result["model"] = resp.model
        u = resp.usage
        price_in, price_out = PRICES.get(self.model, (4.0, 20.0))
        result["cost_usd"] = round(
            (u.input_tokens + (u.cache_creation_input_tokens or 0) * 1.25) * price_in / 1e6
            + (u.cache_read_input_tokens or 0) * price_in * 0.1 / 1e6
            + u.output_tokens * price_out / 1e6, 5)
        return result
