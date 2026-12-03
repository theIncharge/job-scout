"""Local review dashboard (Flask)."""
from __future__ import annotations

import json

from flask import Flask, abort, jsonify, render_template_string, request

from . import db

TABS = {
    "review": ("To review", "status = 'new' AND filter_ok = 1"),
    "shortlisted": ("Shortlisted", "status = 'shortlisted'"),
    "applied": ("Applied", "status = 'applied'"),
    "rejected": ("Rejected", "status = 'rejected'"),
}

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Job Scout</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--text:#16181d;--muted:#5d6472;--line:#e3e6eb;--accent:#2f5bea;
--good:#127a3e;--good-bg:#e3f5ea;--mid:#8a5a00;--mid-bg:#fbf0d9;--bad:#a12b2b;--bad-bg:#fbe5e5;--chip:#eef0f4}
@media (prefers-color-scheme:dark){:root{--bg:#111318;--card:#1a1d24;--text:#e8eaef;--muted:#9aa1ae;--line:#2a2e38;
--accent:#7d9bff;--good:#6fd39a;--good-bg:#183324;--mid:#f0c46a;--mid-bg:#352a12;--bad:#ff8f8f;--bad-bg:#3a1c1c;--chip:#252a33}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
.wrap{max-width:1000px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:22px;margin:0 0 4px}.sub{color:var(--muted);margin:0 0 20px}
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px}
.tabs a{padding:7px 14px;border-radius:999px;text-decoration:none;color:var(--text);background:var(--chip);font-size:14px}
.tabs a.on{background:var(--accent);color:#fff}.tabs .n{opacity:.75;margin-left:4px}
form.f{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px;align-items:center}
form.f input[type=search],form.f select{padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:var(--card);color:var(--text);font:inherit}
form.f input[type=search]{flex:1;min-width:180px}form.f label{color:var(--muted);font-size:14px}
.job{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px;margin-bottom:10px}
.top{display:flex;gap:12px;align-items:flex-start}
.score{flex:none;width:46px;height:46px;border-radius:10px;display:grid;place-items:center;font-weight:700;font-size:17px;background:var(--chip);color:var(--muted)}
.s-strong,.s-good{background:var(--good-bg);color:var(--good)}.s-maybe{background:var(--mid-bg);color:var(--mid)}.s-skip{background:var(--bad-bg);color:var(--bad)}
.main{flex:1;min-width:0}.title{font-weight:600;font-size:16px;margin:0}.title a{color:inherit;text-decoration:none}.title a:hover{text-decoration:underline}
.meta{color:var(--muted);font-size:13.5px;margin-top:2px;overflow-wrap:anywhere}
.tag{display:inline-block;font-size:12px;padding:1px 8px;border-radius:999px;background:var(--chip);margin-right:6px;color:var(--text)}
.tag.p{background:var(--good-bg);color:var(--good)}
.summary{margin:10px 0 0}.skills{font-size:13.5px;color:var(--muted);margin-top:6px}.skills b{color:var(--text);font-weight:600}
.warn{color:var(--bad);font-size:13.5px;margin-top:6px}
.acts{display:flex;gap:6px;flex-wrap:wrap;margin-top:12px}
.acts button,.acts a{font:inherit;font-size:13.5px;padding:6px 12px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--text);cursor:pointer;text-decoration:none}
.acts .primary{background:var(--accent);border-color:var(--accent);color:#fff}
.acts button:hover,.acts a:hover{filter:brightness(.95)}
details{margin-top:8px}summary{cursor:pointer;color:var(--muted);font-size:13.5px}
pre{white-space:pre-wrap;font:13.5px/1.5 inherit;max-height:420px;overflow:auto;background:var(--bg);padding:12px;border-radius:8px}
.empty{color:var(--muted);text-align:center;padding:40px 0}
.job.gone{opacity:.35;pointer-events:none}
</style></head><body><div class="wrap">
<h1>Job Scout{% if candidate %} · {{ candidate }}{% endif %}</h1>
<p class="sub">{{ total_scored }} jobs scored · {{ counts['review'] }} waiting for review · minimum score shown: {{ min_score }}</p>
<nav class="tabs">{% for key,(label,_) in tabs.items() %}
<a href="?tab={{key}}" class="{{ 'on' if key==tab }}">{{label}}<span class="n">{{counts[key]}}</span></a>{% endfor %}</nav>
<form class="f" method="get"><input type="hidden" name="tab" value="{{tab}}">
<input type="search" name="q" value="{{q}}" placeholder="Search title or company">
<select name="loc" onchange="this.form.submit()">
{% for v,l in [('','All locations')] + labels.items()|list %}
<option value="{{v}}" {{'selected' if loc==v}}>{{l}}</option>{% endfor %}</select>
<label><input type="checkbox" name="all" value="1" {{'checked' if show_all}} onchange="this.form.submit()"> show low scores &amp; unscored</label>
</form>
{% for j in jobs %}{% set a = j.analysis %}
<div class="job" id="j-{{loop.index}}" data-id="{{j.id}}">
 <div class="top">
  <div class="score s-{{ j.verdict or '' }}">{{ j.score if j.score is not none else '–' }}</div>
  <div class="main">
   <p class="title"><a href="{{j.url}}" target="_blank" rel="noopener">{{j.title}}</a></p>
   <div class="meta"><span class="tag {{'p' if j.location_bucket=='priority_city'}}">{{ labels.get(j.location_bucket,'?') }}</span>
   <b>{{j.company}}</b> · {{j.location}} · {{j.source}}{% if j.posted_at %} · posted {{ j.posted_at[:10] }}{% endif %}</div>
  </div>
 </div>
 {% if a %}
 <p class="summary">{{a.summary}}</p>
 {% if a.matched_skills %}<div class="skills"><b>Matches:</b> {{ a.matched_skills|join(', ') }}</div>{% endif %}
 {% if a.missing_skills %}<div class="skills"><b>Gaps:</b> {{ a.missing_skills|join(', ') }}</div>{% endif %}
 <div class="skills"><b>Seniority:</b> {{a.seniority_fit}} · <b>Pay:</b> {{a.comp_note}}{% if a.visa_sponsorship and a.visa_sponsorship!='not needed' %} · <b>Visa:</b> {{a.visa_sponsorship}}{% endif %}</div>
 {% if not a.location_ok %}<div class="warn">Location: {{a.location_note}}</div>{% endif %}
 {% endif %}
 <details><summary>Job description</summary><pre>{{ j.description }}</pre></details>
 <div class="acts">
  <a class="primary" href="{{j.apply_url}}" target="_blank" rel="noopener">Open application ↗</a>
  {% if j.status!='shortlisted' %}<button onclick="setStatus(this,'shortlisted')">Shortlist</button>{% endif %}
  {% if j.status!='applied' %}<button onclick="setStatus(this,'applied')">Mark applied</button>{% endif %}
  {% if j.status!='rejected' %}<button onclick="setStatus(this,'rejected')">Not interested</button>{% endif %}
  {% if j.status!='new' %}<button onclick="setStatus(this,'new')">Move back to review</button>{% endif %}
 </div>
</div>
{% else %}<div class="empty">Nothing here yet.{% if tab=='review' %} Run <code>./run.sh</code> to fetch and score new jobs.{% endif %}</div>{% endfor %}
</div>
<script>
async function setStatus(btn,status){
  const card=btn.closest('.job');
  const r=await fetch('/job/status',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({id:card.dataset.id,status})});
  if(r.ok){card.classList.add('gone')}else{alert('Could not update: '+r.status)}
}
</script></body></html>"""


def create_app(cfg: dict) -> Flask:
    app = Flask(__name__)
    min_score = int(cfg["preferences"].get("min_score", 60))
    loc_cfg = cfg["preferences"].get("location") or {}
    labels = {
        "priority_city": "Preferred cities",
        "home": loc_cfg.get("home_country") or "Home country",
        "authorised": "Other authorised countries",
        "remote": "Remote",
        "abroad": "Abroad · visa" if loc_cfg.get("abroad", "sponsorship") == "sponsorship" else "Abroad",
    }

    @app.get("/")
    def index():
        conn = db.connect(cfg)
        tab = request.args.get("tab", "review")
        if tab not in TABS:
            tab = "review"
        q = request.args.get("q", "").strip()
        loc = request.args.get("loc", "")
        show_all = request.args.get("all") == "1"

        where, params = [TABS[tab][1]], []
        if tab == "review" and not show_all:
            where.append("score >= ?")
            params.append(min_score)
        if q:
            where.append("(title LIKE ? OR company LIKE ?)")
            params += [f"%{q}%", f"%{q}%"]
        if loc:
            where.append("location_bucket = ?")
            params.append(loc)
        rows = conn.execute(
            f"""SELECT * FROM jobs WHERE {' AND '.join(where)}
                ORDER BY score IS NULL, score DESC,
                         CASE location_bucket WHEN 'priority_city' THEN 0 WHEN 'home' THEN 1 ELSE 2 END,
                         first_seen DESC LIMIT 300""",
            params,
        ).fetchall()
        jobs = []
        for r in rows:
            d = dict(r)
            d["analysis"] = json.loads(d["analysis"]) if d["analysis"] else None
            jobs.append(d)

        counts = {}
        for key, (_, cond) in TABS.items():
            extra = " AND score >= ?" if key == "review" else ""
            args = [min_score] if key == "review" else []
            counts[key] = conn.execute(f"SELECT COUNT(*) FROM jobs WHERE {cond}{extra}", args).fetchone()[0]
        total_scored = conn.execute("SELECT COUNT(*) FROM jobs WHERE score IS NOT NULL").fetchone()[0]
        return render_template_string(PAGE, jobs=jobs, tab=tab, tabs=TABS, counts=counts, q=q, loc=loc,
                                      show_all=show_all, min_score=min_score, labels=labels,
                                      candidate=cfg["candidate"].get("name"), total_scored=total_scored)

    @app.post("/job/status")
    def job_status():
        body = request.get_json(silent=True) or {}
        if body.get("status") not in db.STATUSES or not body.get("id"):
            abort(400)
        conn = db.connect(cfg)
        db.set_status(conn, body["id"], body["status"])
        return jsonify(ok=True)

    return app
