from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CONFIG_PATH = ROOT / "config.yaml"
EXAMPLE_PATH = ROOT / "config.example.yaml"


def load_config(path: Path | None = None) -> dict:
    load_dotenv(ROOT / ".env")
    path = Path(path or CONFIG_PATH)
    if not path.exists():
        raise SystemExit(f"{path.name} not found. Run:  ./run.sh setup path/to/resume.pdf")
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=1)
def resume_text(pdf_path: str) -> str:
    from pypdf import PdfReader

    p = Path(pdf_path)
    if not p.is_absolute():
        p = ROOT / p
    reader = PdfReader(str(p))
    return "\n".join((page.extract_text() or "") for page in reader.pages).strip()


def profile_slug(cfg: dict) -> str:
    """Folder name that keeps each person's jobs, scores and application statuses separate."""
    c = cfg["candidate"]
    base = c.get("email") or c.get("name") or "default"
    return re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-") or "default"


def db_path(cfg: dict) -> Path:
    return DATA_DIR / "profiles" / profile_slug(cfg) / "jobs.db"


def profile_hash(cfg: dict) -> str:
    """Changes whenever something that affects scoring changes: the resume or the preferences."""
    c, p = cfg["candidate"], cfg["preferences"]
    relevant = {
        "resume": resume_text(c["resume_pdf"]),
        "candidate": {k: c.get(k) for k in
                      ("current_location", "years_experience", "min_salary", "salary_currency")},
        "location": p.get("location"),
        "focus": (p.get("focus") or "").strip(),
    }
    return hashlib.sha256(json.dumps(relevant, sort_keys=True).encode()).hexdigest()[:16]
