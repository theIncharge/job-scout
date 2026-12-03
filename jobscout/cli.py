"""Command line entry point.

    python -m jobscout setup resume.pdf   # create config.yaml from any resume
    python -m jobscout discover   # fetch new jobs and filter them
    python -m jobscout score      # AI-score jobs that passed the filters
    python -m jobscout run        # discover + score
    python -m jobscout serve      # open the review dashboard
"""
from __future__ import annotations

import argparse
import json
import concurrent.futures as cf
import os
import sys

from . import db, filters
from .config import load_config, resume_text
from .sources import FETCHERS


def discover(cfg: dict) -> None:
    conn = db.sync(cfg)
    prefs = cfg["preferences"]
    jobs_by_board = [(board, name) for board, names in (cfg.get("companies") or {}).items()
                     for name in names or []]
    print(f"Checking {len(jobs_by_board)} company job boards...")

    def fetch(item):
        board, name = item
        try:
            return item, FETCHERS[board](name), None
        except Exception as e:  # one broken board shouldn't stop the run
            return item, [], e

    new_total = new_ok = 0
    with cf.ThreadPoolExecutor(8) as ex:
        for (board, name), jobs, err in ex.map(fetch, jobs_by_board):
            if err:
                print(f"  ! {board}/{name}: {err}")
                continue
            new_here = 0
            for job in jobs:
                bucket, ok, reason = filters.evaluate(job, prefs)
                if db.upsert_job(conn, job, bucket, ok, reason):
                    new_total += 1
                    if ok:
                        new_ok += 1
                        new_here += 1
            if new_here:
                print(f"  {board}/{name}: {new_here} new matching jobs")
    conn.commit()
    print(f"Done. {new_total} new postings, {new_ok} passed location/title filters.")


def score(cfg: dict, limit: int | None = None) -> None:
    sc = cfg["scoring"]
    if not sc.get("enabled", True):
        print("AI scoring is disabled in config.yaml; skipping.")
        return
    if not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")):
        print("No ANTHROPIC_API_KEY set (add it to the .env file). Skipping AI scoring.")
        return
    from .scorer import Scorer

    conn = db.sync(cfg)
    rows = conn.execute(
        """SELECT * FROM jobs WHERE filter_ok = 1 AND score IS NULL AND status = 'new'
           ORDER BY CASE location_bucket WHEN 'priority_city' THEN 0 WHEN 'home' THEN 1
                                             WHEN 'authorised' THEN 2 WHEN 'remote' THEN 3 ELSE 4 END,
                    first_seen DESC
           LIMIT ?""",
        (limit or int(sc.get("max_jobs_per_run", 150)),),
    ).fetchall()
    if not rows:
        print("Nothing new to score.")
        return

    # Companies often post the identical job several times (one per team/office). Score each
    # distinct posting once and copy the result to its duplicates.
    def dup_key(r):
        return (r["company"], r["title"].strip().lower(), r["location"], r["description"])

    scored = {}
    for r in conn.execute("SELECT * FROM jobs WHERE analysis IS NOT NULL").fetchall():
        scored.setdefault(dup_key(r), json.loads(r["analysis"]))
    unique, dups, copied = {}, [], 0
    for r in rows:
        k = dup_key(r)
        if k in scored:
            db.save_score(conn, r["id"], scored[k])
            copied += 1
        elif k in unique:
            dups.append(r)
        else:
            unique[k] = r
    if copied:
        print(f"Reused existing scores for {copied} duplicate postings.")
    rows = list(unique.values())
    if not rows:
        return
    scorer = Scorer(cfg, resume_text(cfg["candidate"]["resume_pdf"]))
    print(f"Scoring {len(rows)} jobs with {scorer.model}...")

    def run(row):
        try:
            return row, scorer.score(dict(row)), None
        except Exception as e:
            return row, None, e

    done = 0
    spent = 0.0
    with cf.ThreadPoolExecutor(int(sc.get("workers", 4))) as ex:
        for row, result, err in ex.map(run, rows):
            done += 1
            if err:
                print(f"  [{done}/{len(rows)}] ! {row['company']} - {row['title']}: {err}")
                if (err.__class__.__name__ in ("AuthenticationError", "PermissionDeniedError")
                        or "credit balance" in str(err)):
                    print("API key or billing problem (check credits at console.anthropic.com); stopping.")
                    ex.shutdown(cancel_futures=True)
                    break
                continue
            db.save_score(conn, row["id"], result)
            spent += result.get("cost_usd", 0)
            print(f"  [{done}/{len(rows)}] {result['score']:>3} {result['verdict']:<6} "
                  f"{row['company']} - {row['title']}")
            scored[dup_key(row)] = result
    for r in dups:
        if dup_key(r) in scored:
            db.save_score(conn, r["id"], scored[dup_key(r)])
    if dups:
        print(f"Copied scores to {len(dups)} duplicate postings.")
    print(f"Approximate API cost this run: ${spent:.2f}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="jobscout")
    ap.add_argument("command", choices=["setup", "discover", "score", "run", "serve"])
    ap.add_argument("resume", nargs="?", help="resume PDF (setup only)")
    ap.add_argument("--config", help="use a config file other than config.yaml")
    ap.add_argument("--port", type=int, default=5050)
    ap.add_argument("--limit", type=int, help="score at most this many jobs this run")
    args = ap.parse_args(argv)
    if args.command == "setup":
        from .setup_wizard import run_setup

        run_setup(args.resume, args.config)
        return
    cfg = load_config(args.config)

    if args.command in ("discover", "run"):
        discover(cfg)
    if args.command in ("score", "run"):
        score(cfg, args.limit)
    if args.command == "serve":
        from .web import create_app

        db.sync(cfg).close()
        print(f"Dashboard: http://127.0.0.1:{args.port}")
        create_app(cfg).run(host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main(sys.argv[1:])
