# Duplicate Invoice Detector

Built by [VisionQuantech](https://visionquantech.com) — AI agents, apps & tools for small businesses.

Paste a CSV (or send an invoice list) of invoices — number, date, amount, party. Flags exact duplicates (same invoice number) and near-duplicates (same party + amount + date, different number), and exports the flagged list.

## Run

```bash
python3 app.py            # http://localhost:8000
PORT=9001 python3 app.py  # custom port
```

Stdlib only. No keys, no sign-in, nothing uploaded. Local JSON storage under `data/`.

## Tests

```bash
python3 test_sim.py    # engine tests, no server
python3 test_live.py   # live-server HTTP tests
```

## Rules

- Exact duplicate: same invoice number after trimming, upper-casing and collapsing spaces, appearing more than once.
- Near duplicate: same party (trimmed, lower-cased) + same amount to the paisa + same date, but a different invoice number.
- Dates are normalised to ISO where a common format parses (YYYY-MM-DD, DD/MM/YYYY, DD-MM-YYYY, DD-Mon-YYYY).
- Flags are for review only — a near duplicate may be a genuine repeat purchase on the same day.