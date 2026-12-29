# buggy-site-tidebell: Tidebell Gym

Tidebell Gym is a demo gym site (timetable, class bookings and waitlists, strikes, class credits, memberships, guest
passes, personal training, visit history, payments, and a trainer area with rosters and reports) with **40 functional
bugs planted on purpose**, to measure how many an AI QA scanner finds. Its bugs break gym rules: booking windows and
weekly limits, late cancellations, waitlist order, credit packs, upgrade and refund amounts, freezes and notice, and
who may see or change what.

It is not a real gym: no real classes, people or payments, and it says so on every page.

[BUGS.md](BUGS.md) is the answer key: for each bug, the steps to reproduce, what should happen, what happens, its
severity, how hard it is to notice and where it is in the code. The site never serves that file, and nothing it
serves names or hints at a bug. The rules each bug breaks are published on the site (`/help`).

## Run it

```sh
git clone https://github.com/Chaman-Raghav/buggy-site-tidebell
cd buggy-site-tidebell
python -m tidebell            # http://localhost:8094 (PORT changes the port)
```

Standard library only (Python 3.11+); no install step.

- Accounts (password `Tidebell@2026`, shown on the login page): `maya@tidebell.test` (member),
  `jonas@tidebell.test` (trainer: rosters, check-in, class changes and reports).
- Every visitor (cookie) gets a private copy of the demo world, dated around today, so parallel scans never see each
  other's changes. Both accounts share that copy within one browser. A restart or redeploy resets everything.
- The gym's clock stands at 09:00 on the day a visitor arrives, so rules such as "12 hours before the class" give the
  same result at any time of day.

## Deploy on Railway

New service → GitHub repo → this repository, then **Generate domain** under Networking. `railway.json` sets the
start command and health check (`/healthz`); no variables or volume are needed. Avoid redeploying while a scan runs.

## Development

```sh
pip install ruff pytest
ruff check . && ruff format --check .
pytest -q
```

`tests/test_tidebell.py` keeps the server-side bugs in place and checks that nothing served gives a bug away.
Server-side code marks each bug with a `BUG-nn` comment; the served files must not.
