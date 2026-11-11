#!/usr/bin/env python3
"""Sim tests for duplicate-invoice-detector (no server). Run: python3 test_sim.py"""
import sys

import duplicate_engine

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append("%s %s" % (name, extra))


CSV = """invoice_no,date,amount,party
INV-001,2026-11-01,5000,Acme Traders
inv-001 ,2026-11-02,5000,Acme Traders
INV-002,2026-11-03,2500,Beta Stores
INV-003,2026-11-03,2500,Beta Stores
INV-004,2026-11-04,9999,Gamma Mart
"""


def main():
    r = duplicate_engine.build(duplicate_engine.parse_inputs({"csv_text": CSV}))
    check("total 5", r["total_rows"] == 5)
    check("1 exact group", len(r["exact_duplicate_groups"]) == 1)
    check("exact group is INV-001 rows 1,2",
          r["exact_duplicate_groups"][0]["invoice_no"] == "INV-001"
          and r["exact_duplicate_groups"][0]["rows"] == [1, 2])
    check("number normalisation (case/space)", r["exact_duplicate_groups"][0]["count"] == 2)
    check("1 near group", len(r["near_duplicate_groups"]) == 1)
    check("near group rows 3,4", r["near_duplicate_groups"][0]["rows"] == [3, 4])
    check("near group numbers", r["near_duplicate_groups"][0]["invoice_nos"] == ["INV-002", "INV-003"])
    check("flagged rows 1-4", r["flagged_row_numbers"] == [1, 2, 3, 4])
    check("flagged count 4", r["flagged_count"] == 4)
    check("flagged csv has INV-001", "INV-001" in r["flagged_csv"])
    check("flagged csv omits INV-004", "INV-004" not in r["flagged_csv"])
    # same party+amount on DIFFERENT dates is not a near duplicate
    r2 = duplicate_engine.build(duplicate_engine.parse_inputs({"csv_text":
        "invoice_no,date,amount,party\nA1,2026-11-01,100,X\nA2,2026-11-02,100,X\n"}))
    check("different date not near-dup", r2["near_duplicate_groups"] == [] and r2["flagged_count"] == 0)
    # same party+amount+date with SAME number is exact only, not near
    r3 = duplicate_engine.build(duplicate_engine.parse_inputs({"csv_text":
        "invoice_no,date,amount,party\nA1,2026-11-01,100,X\nA1,2026-11-01,100,X\n"}))
    check("same number not near-dup", r3["near_duplicate_groups"] == [])
    check("same number is exact", len(r3["exact_duplicate_groups"]) == 1)
    # DD/MM/YYYY date normalises to same day
    r4 = duplicate_engine.build(duplicate_engine.parse_inputs({"csv_text":
        "invoice_no,date,amount,party\nA1,01/11/2026,100,X\nA2,2026-11-01,100,X\n"}))
    check("date formats unify", len(r4["near_duplicate_groups"]) == 1)
    # invoices list input works
    r5 = duplicate_engine.build(duplicate_engine.parse_inputs({"invoices": [
        {"invoice_no": "B1", "date": "2026-11-01", "amount": 50, "party": "Y"},
        {"invoice_no": "B1", "date": "2026-11-01", "amount": 50, "party": "Y"}]}))
    check("list input exact dup", len(r5["exact_duplicate_groups"]) == 1)
    # validation
    for bad, why in [
        ({"csv_text": ""}, "empty csv"),
        ({"csv_text": "foo,bar\n1,2\n"}, "no known columns"),
        ({"csv_text": "invoice_no,date,amount,party\n"}, "header only"),
        ({}, "no input at all"),
        ("not a dict", "non-dict payload"),
    ]:
        try:
            duplicate_engine.parse_inputs(bad)
            check("reject: " + why, False, "no ValueError")
        except ValueError:
            check("reject: " + why, True)
    md = duplicate_engine.export_text(r, "md")
    check("export md has flagged csv", "INV-002" in md)
    print("%d passed, %d failed" % (PASSED, len(FAILED)))
    for f in FAILED:
        print("FAIL:", f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
