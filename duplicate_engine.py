#!/usr/bin/env python3
"""Duplicate Invoice Detector — free-ai-apps #43.

Paste a CSV (or send an invoices list) of invoices with number, date,
amount and party. Flags:
  - EXACT duplicates: same invoice number (normalised: trimmed,
    upper-cased, internal whitespace collapsed) appearing more than once.
  - NEAR duplicates: same party + same amount + same date, but a
    different invoice number (e.g. re-entered with a new number).
No invoice is ever called "fraud" — flags are for review only.
Dates are normalised to ISO where a common format parses, otherwise
kept as typed and flagged.
"""
import csv
import datetime
import io
import re

MAX_ROWS = 2000
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
                "%d/%m/%y", "%d-%b-%Y", "%d %b %Y", "%d %B %Y")

ALIASES = {
    "invoice_no": ("invoice_no", "invoice_number", "invoice no", "inv_no",
                   "inv no", "bill_no", "bill no", "number", "no"),
    "date": ("date", "invoice_date", "invoice date", "bill_date"),
    "amount": ("amount", "total", "invoice_amount", "invoice amount",
               "grand_total", "value"),
    "party": ("party", "customer", "client", "supplier", "vendor",
              "party_name", "name"),
}


def _norm_header(h):
    return re.sub(r"\s+", " ", str(h or "").strip().lower())


def _pick(row, key):
    for alias in ALIASES[key]:
        if alias in row:
            return row[alias]
    return ""


def _norm_number(v):
    return re.sub(r"\s+", " ", str(v or "").strip().upper())


def _norm_party(v):
    return re.sub(r"\s+", " ", str(v or "").strip().lower())


def _parse_amount(v):
    s = str(v or "").strip().replace(",", "").replace("\u20b9", "").strip()
    if s == "":
        return None
    try:
        return round(float(s), 2)
    except ValueError:
        return None


def _norm_date(v):
    s = str(v or "").strip()
    if not s:
        return "", False
    for fmt in DATE_FORMATS:
        try:
            return datetime.datetime.strptime(s, fmt).date().isoformat(), True
        except ValueError:
            continue
    return s, False


def _rows_from_csv(csv_text):
    if not isinstance(csv_text, str) or not csv_text.strip():
        raise ValueError("csv_text must be non-empty CSV text")
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if reader.fieldnames is None:
        raise ValueError("csv_text has no header row")
    headers = [_norm_header(h) for h in reader.fieldnames]
    known = set()
    for aliases in ALIASES.values():
        known.update(aliases)
    if not any(h in known for h in headers):
        raise ValueError("CSV header must include invoice number, date, amount and party columns")
    rows = []
    for raw in reader:
        if raw is None:
            continue
        row = {}
        for h, v in raw.items():
            row[_norm_header(h)] = v if v is not None else ""
        if all(str(v or "").strip() == "" for v in row.values()):
            continue
        rows.append(row)
    return rows


def _rows_from_list(invoices):
    if not isinstance(invoices, list) or not invoices:
        raise ValueError("invoices must be a non-empty list")
    rows = []
    for inv in invoices:
        if not isinstance(inv, dict):
            raise ValueError("each invoice must be an object")
        rows.append({_norm_header(k): (v if v is not None else "")
                     for k, v in inv.items()})
    return rows


def parse_inputs(payload):
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    if "csv_text" in payload and payload.get("csv_text") not in (None, ""):
        raw_rows = _rows_from_csv(payload["csv_text"])
    elif "invoices" in payload:
        raw_rows = _rows_from_list(payload["invoices"])
    else:
        raise ValueError("provide csv_text (CSV with header) or invoices (list)")
    if not raw_rows:
        raise ValueError("CSV has a header but no data rows")
    if len(raw_rows) > MAX_ROWS:
        raise ValueError("limited to %d invoice rows" % MAX_ROWS)
    rows = []
    for i, raw in enumerate(raw_rows):
        num = _norm_number(_pick(raw, "invoice_no"))
        date_raw = _pick(raw, "date")
        date_norm, date_ok = _norm_date(date_raw)
        amount = _parse_amount(_pick(raw, "amount"))
        party = _norm_party(_pick(raw, "party"))
        rows.append({
            "row": i + 1,
            "invoice_no": num,
            "invoice_no_raw": str(_pick(raw, "invoice_no")).strip(),
            "date": date_norm,
            "date_raw": str(date_raw).strip(),
            "date_parseable": date_ok,
            "amount": amount,
            "party": party,
            "party_raw": str(_pick(raw, "party")).strip(),
        })
    return {"rows": rows}


def build(inp):
    rows = inp["rows"]
    by_number = {}
    for r in rows:
        if r["invoice_no"]:
            by_number.setdefault(r["invoice_no"], []).append(r["row"])
    exact_groups = [{"invoice_no": k, "rows": v, "count": len(v)}
                    for k, v in by_number.items() if len(v) > 1]
    by_key = {}
    for r in rows:
        if r["party"] and r["amount"] is not None and r["date"]:
            by_key.setdefault((r["party"], r["amount"], r["date"]), []).append(r)
    near_groups = []
    for key, group in by_key.items():
        numbers = {g["invoice_no"] for g in group if g["invoice_no"]}
        if len(group) > 1 and len(numbers) > 1:
            near_groups.append({
                "party": key[0], "amount": key[1], "date": key[2],
                "rows": [g["row"] for g in group],
                "invoice_nos": sorted(numbers), "count": len(group)})
    flagged = set()
    for g in exact_groups:
        flagged.update(g["rows"])
    for g in near_groups:
        flagged.update(g["rows"])
    flagged_rows = []
    for r in rows:
        flags = []
        if r["row"] in {x for g in exact_groups for x in g["rows"]}:
            flags.append("exact-duplicate-number")
        if r["row"] in {x for g in near_groups for x in g["rows"]}:
            flags.append("near-duplicate")
        if not r["invoice_no"]:
            flags.append("missing-invoice-no")
        if r["amount"] is None:
            flags.append("unparseable-amount")
        if not r["date_parseable"]:
            flags.append("unparseable-date")
        flagged_rows.append({
            "row": r["row"], "invoice_no": r["invoice_no_raw"],
            "date": r["date_raw"], "amount": r["amount"],
            "party": r["party_raw"], "flags": flags})
    return {
        "title": "Duplicate check: %d rows, %d exact-duplicate group(s), %d near-duplicate group(s)"
                 % (len(rows), len(exact_groups), len(near_groups)),
        "inputs": {"total_rows": len(rows)},
        "total_rows": len(rows),
        "exact_duplicate_groups": exact_groups,
        "near_duplicate_groups": near_groups,
        "flagged_row_numbers": sorted(flagged),
        "flagged_count": len(flagged),
        "rows": flagged_rows,
        "flagged_csv": _flagged_csv(flagged_rows),
        "breakdown": [
            "Rows checked: %d" % len(rows),
            "Exact duplicates (same invoice number): %d group(s), %d row(s)"
            % (len(exact_groups), sum(g["count"] for g in exact_groups)),
            "Near duplicates (same party + amount + date, different number): %d group(s), %d row(s)"
            % (len(near_groups), sum(g["count"] for g in near_groups)),
            "Rows flagged for review: %d" % len(flagged),
        ],
        "footnotes": [
            "Flags are for review only — an exact duplicate number is usually a re-entry, a near duplicate may be a genuine repeat purchase on the same day.",
            "Invoice numbers are compared after trimming, upper-casing and collapsing spaces; party names after trimming and lower-casing.",
            "Amounts must match to the paisa; dates must parse to the same day.",
        ],
    }


def _flagged_csv(rows):
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["row", "invoice_no", "date", "amount", "party", "flags"])
    for r in rows:
        if r["flags"]:
            w.writerow([r["row"], r["invoice_no"], r["date"],
                        "" if r["amount"] is None else ("%.2f" % r["amount"]),
                        r["party"], ";".join(r["flags"])])
    return out.getvalue()


def _inr(n):
    return "{:,.2f}".format(n)


def export_text(result, fmt):
    lines = [("# " if fmt == "md" else "") + result["title"], ""]
    for b in result["breakdown"]:
        lines.append(("- " if fmt == "md" else "") + b)
    lines.append("")
    lines.append("Flagged rows (CSV):")
    lines.append(result["flagged_csv"].rstrip("\n") or "(none flagged)")
    lines.append("")
    for f in result["footnotes"]:
        lines.append(("- " if fmt == "md" else "") + f)
    return "\n".join(lines) + "\n"
