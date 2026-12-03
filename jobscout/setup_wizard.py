"""Interactive setup: read any resume, suggest a profile, and write config.yaml."""
from __future__ import annotations

import getpass
import json
import os
import shutil
from pathlib import Path

import yaml
from dotenv import load_dotenv

from .config import CONFIG_PATH, EXAMPLE_PATH, ROOT, resume_text

SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string"}, "email": {"type": "string"}, "phone": {"type": "string"},
        "linkedin": {"type": "string"}, "github": {"type": "string"},
        "current_location": {"type": "string"}, "home_country": {"type": "string"},
        "years_experience": {"type": "integer"},
        "focus": {"type": "string"},
        "title_include": {"type": "array", "items": {"type": "string"}},
        "title_exclude": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["name", "email", "phone", "linkedin", "github", "current_location", "home_country",
                 "years_experience", "focus", "title_include", "title_exclude"],
    "additionalProperties": False,
}

PROMPT = """Read this resume and draft a job search profile. Use an empty string for anything the
resume does not show; never invent contact details.

- home_country: the English name of the country the person appears to live in.
- years_experience: whole years of professional experience.
- focus: 2-3 sentences describing the roles and level this person should target, and what to avoid.
- title_include: lowercase words, at least one of which a suitable job title contains
  (for example engineer, developer, analyst, designer). Keep it broad.
- title_exclude: lowercase words or phrases that mark unsuitable titles, including wrong seniority
  levels (for a senior person: intern, junior, associate; for a junior one: staff, principal,
  director) and adjacent roles they should not apply to. Never exclude a word in title_include.

<resume>
{resume}
</resume>"""


def suggest_profile(resume: str, model: str) -> dict:
    import anthropic

    resp = anthropic.Anthropic().messages.create(
        model=model,
        max_tokens=8000,
        messages=[{"role": "user", "content": PROMPT.format(resume=resume)}],
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
    )
    if resp.stop_reason in ("refusal", "max_tokens"):
        raise RuntimeError(f"no usable answer ({resp.stop_reason})")
    return json.loads(next(b.text for b in resp.content if b.type == "text"))


def ask(label: str, default="") -> str:
    shown = f" [{default}]" if default not in ("", None) else ""
    try:
        answer = input(f"{label}{shown}: ").strip()
    except EOFError:
        answer = ""
    return answer or ("" if default is None else str(default))


def ask_list(label: str, default: list) -> list:
    raw = ask(f"{label} (comma separated)", ", ".join(default))
    return [x.strip() for x in raw.split(",") if x.strip()]


def ask_number(label: str, default=0) -> int:
    while True:
        raw = ask(label, default).replace(",", "").replace("_", "")
        if raw.isdigit():
            return int(raw)
        print("  Please enter a whole number.")


def ensure_api_key() -> bool:
    load_dotenv(ROOT / ".env")
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    print("\nA Claude API key lets Job Scout read your resume and score jobs "
          "(https://console.anthropic.com).")
    try:
        key = getpass.getpass("Paste your API key (hidden), or press Enter to skip: ").strip()
    except EOFError:
        key = ""
    if not key:
        return False
    env = ROOT / ".env"
    env.touch(mode=0o600)
    env.chmod(0o600)
    env.write_text(f"ANTHROPIC_API_KEY={key}\n", encoding="utf-8")
    os.environ["ANTHROPIC_API_KEY"] = key
    return True


def run_setup(resume_arg: str | None, config_arg: str | None = None) -> None:
    target = Path(config_arg) if config_arg else CONFIG_PATH
    base_file = target if target.exists() else EXAMPLE_PATH
    base = yaml.safe_load(base_file.read_text(encoding="utf-8"))

    raw = resume_arg or ask("Path to your resume (PDF)")
    source = Path(raw.strip("'\" ")).expanduser().resolve()
    if not source.is_file() or source.suffix.lower() != ".pdf":
        raise SystemExit(f"Not a PDF file: {source}")
    text = resume_text(str(source))
    if len(text) < 200:
        raise SystemExit("Could not read text from this PDF. Scanned or image-only resumes aren't supported.")
    stored = ROOT / "resume" / source.name
    stored.parent.mkdir(exist_ok=True)
    if source != stored:
        shutil.copy2(source, stored)

    model = base["scoring"].get("model", "claude-haiku-5-5")
    guess: dict = {}
    if ensure_api_key():
        print(f"Reading your resume with {model}...")
        try:
            guess = suggest_profile(text, model)
        except Exception as e:
            print(f"  Couldn't get suggestions ({type(e).__name__}: {e}). Fill the fields in by hand.")

    print("\nCheck each answer. Press Enter to keep the value in [brackets].\n")
    c = {
        "name": ask("Name", guess.get("name", "")),
        "email": ask("Email", guess.get("email", "")),
        "phone": ask("Phone", guess.get("phone", "")),
        "resume_pdf": f"resume/{source.name}",
        "current_location": ask("Current city", guess.get("current_location", "")),
        "years_experience": ask_number("Years of experience", guess.get("years_experience", 0)),
        "notice_period": ask("Notice period", "Immediate"),
        "min_salary": ask_number("Minimum yearly salary (number only, 0 for none)", 0),
        "salary_currency": ask("Salary currency (e.g. INR, USD, EUR)", "USD").upper(),
        "linkedin": ask("LinkedIn URL", guess.get("linkedin", "")),
        "github": ask("GitHub URL", guess.get("github", "")),
    }
    location = {
        "home_country": ask("Home country", guess.get("home_country", "")),
        "priority_cities": ask_list("Preferred cities", [c["current_location"].split(",")[0]]
                                    if c["current_location"] else []),
        "include_rest_of_country": ask("Include the rest of your country? (y/n)", "y").lower().startswith("y"),
        "include_remote": ask("Include remote jobs open to your country? (y/n)", "y").lower().startswith("y"),
        "also_authorised_in": ask_list("Other countries where you can already work", []),
        "extra_home_places": [],
    }
    abroad = ""
    while abroad not in ("sponsorship", "any", "none"):
        abroad = ask("Jobs elsewhere: sponsorship (only if visa offered) / any / none", "sponsorship").lower()
    location["abroad"] = abroad
    if not location["home_country"]:
        raise SystemExit("A home country is required.")

    old = base["preferences"]
    prefs = {
        "location": location,
        "focus": ask("What roles are you looking for?", guess.get("focus") or old.get("focus", "")),
        "title_include": ask_list("Job titles must contain one of",
                                  guess.get("title_include") or old.get("title_include", [])),
        "title_exclude": ask_list("Skip titles containing",
                                  guess.get("title_exclude") or old.get("title_exclude", [])),
        "min_score": old.get("min_score", 60),
    }
    cfg = {"candidate": c, "preferences": prefs, "scoring": base["scoring"], "companies": base["companies"]}
    if target.exists():
        shutil.copy2(target, target.with_name(target.name + ".bak"))
        print(f"Previous settings saved as {target.name}.bak")
    header = ("# Job Scout settings, created by `jobscout setup`. Edit any value and run ./run.sh again.\n"
              "# See config.example.yaml for what each setting means.\n\n")
    target.write_text(header + yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True, width=100),
                      encoding="utf-8")
    print(f"\nSaved {target.name}. Now run:  ./run.sh")
