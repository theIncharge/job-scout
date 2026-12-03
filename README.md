# Job Scout

An AI-assisted job search pipeline that runs on your own computer. Give it your resume and it pulls
openings from company job boards, filters them by location and title, uses Claude to score how well
each one fits you, and shows the results in a local review dashboard.

It does **not** submit applications. You open each one, apply yourself and mark it as applied.

## How it works

```
resume.pdf ──► setup ──► config.yaml
                              │
Greenhouse / Lever / Ashby ──► discover ──► rule filters ──► Claude scoring ──► dashboard
                                   └──────────────► SQLite ◄──────────────┘
```

| Step | What happens | Cost |
|---|---|---|
| Setup | Claude reads your resume and drafts your profile; you confirm or edit each field | well under $0.01 |
| Discover | Fetches every posting from the companies in `config.yaml` through public job-board APIs | free |
| Filter | Keeps matching titles in your country, remote roles open to you, and (optionally) jobs abroad whose description offers visa sponsorship or relocation | free |
| Score | Each remaining job gets a 0–100 fit score, matching skills, gaps, and seniority, location, visa and pay notes | about $0.0004 per job on Claude Haiku 5.5 |
| Review | Dashboard to search, shortlist, reject and track applications | free |

## Quick start

Needs Python 3.10+ on Linux or macOS, and a [Claude API key](https://console.anthropic.com) with credit.

```bash
./run.sh setup path/to/your-resume.pdf
```

```bash
./run.sh
```

The first command asks for your API key (stored in `.env`), reads the resume and writes
`config.yaml`. The second fetches jobs, scores new ones and opens http://127.0.0.1:5050.

Individual steps: `.venv/bin/python -m jobscout discover | score | run | serve`
(`--limit N` caps how many jobs are scored, `--config FILE` uses another config).

## Configuration

All settings live in `config.yaml`; [config.example.yaml](config.example.yaml) explains each one.

- **Location:** `home_country`, `priority_cities`, remote on/off, other countries where you can already
  work, and what to do with jobs elsewhere (`sponsorship`, `any` or `none`).
- **Titles:** `title_include` / `title_exclude`.
- **Companies:** add any Greenhouse, Lever or Ashby board name, e.g. the `<name>` in `jobs.lever.co/<name>`.
- **Cost:** `scoring.max_jobs_per_run` caps each run. `claude-opus-5-5` judges borderline jobs more
  carefully at about 40x the cost. `scoring.enabled: false` turns AI scoring off.

Changing your resume or preferences re-filters stored jobs and scores them again on the next run.
Scores for earlier versions are kept, and each person (by email) has a separate database.

## Limitations

- Aimed at software and technology roles: the bundled company list is mostly tech employers.
- Only companies you list are searched. LinkedIn, Indeed and similar sites are not used.
- The resume must be a text-based PDF.
- Location and visa detection are rule-based and read the posting's wording, so check before applying.
  Unusual city names can be added under `extra_home_places`.

## Privacy

`config.yaml`, `.env`, `resume/` and `data/` are ignored by git and stay on your machine. Your resume
and the job descriptions are sent to the Claude API for setup and scoring.

## Tests

```bash
.venv/bin/python -m unittest
```

## License

[MIT](LICENSE)
