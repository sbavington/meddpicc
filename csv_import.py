#!/usr/bin/env python3
"""
CSV -> MEDPICC (Flask/SQLAlchemy) importer
Usage:
  python3 csv_import.py sample_deals.csv [--update]

Notes
- Run this from the SAME folder as app.py (or set PYTHONPATH so 'app' is importable).
- By default, this does an UPSERT by (name, account) when --update is passed;
  otherwise it always creates a new deal.
- List fields accept JSON (["a","b"]) OR text split by "|" or ";" or newlines.
- Category column names follow: {key}_summary, {key}_signals, {key}_risks,
  {key}_next_steps, {key}_score, {key}_yes where {key} is one of:
  metrics, economicBuyer, decisionCriteria, decisionProcess, paperProcess,
  implicatePain, champion, competition.
"""
from __future__ import annotations
import csv, argparse, sys, json, re
from pathlib import Path

# Ensure we can import the Flask app module
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from app import app, db, Deal, Block, MEDPICC_FIELDS, parse_date

def parse_list(val: str):
    if val is None:
        return []
    s = str(val).strip()
    if not s:
        return []
    # If JSON-y, try JSON
    if s.startswith('[') and s.endswith(']'):
        try:
            data = json.loads(s)
            if isinstance(data, list):
                return [str(x).strip() for x in data if str(x).strip()]
        except Exception:
            pass
    # Otherwise split on | ; or newline
    parts = re.split(r'[|;\n]+', s)
    return [p.strip() for p in parts if p.strip()]

def parse_bool(val):
    if val is None:
        return False
    s = str(val).strip().lower()
    return s in {"1","true","t","yes","y","on"}

def int_or_none(val):
    if val is None or str(val).strip() == "":
        return None
    try:
        return int(float(str(val)))
    except Exception:
        return None

def upsert_deal(row, do_update: bool):
    name = (row.get("name") or "").strip() or "Imported Deal"
    account = (row.get("account") or "").strip()
    with app.app_context():
        db.create_all()
        d = None
        if do_update and name and account:
            d = Deal.query.filter(Deal.name==name, Deal.account==account).first()
        if not d:
            d = Deal(name=name)
            db.session.add(d)

        # Top-level fields
        d.owner = (row.get("owner") or "").strip()
        d.amount = int_or_none(row.get("amount"))
        d.stage = (row.get("stage") or "Discovery").strip() or "Discovery"
        d.close_date = parse_date(row.get("close_date"))
        d.account = account
        d.notes = (row.get("notes") or "").strip()

        # Ensure MEDPICC blocks exist
        d.ensure_blocks()

        # Per-category fields
        for key, _, _ in MEDPICC_FIELDS:
            b = next((x for x in d.blocks if x.key == key), None)
            if not b:
                b = Block(key=key, deal=d)
                d.blocks.append(b)

            b.summary = (row.get(f"{key}_summary") or b.summary or "").strip()
            sigs = row.get(f"{key}_signals")
            risks = row.get(f"{key}_risks")
            steps = row.get(f"{key}_next_steps")
            if sigs is not None:
                b.signals = json.dumps(parse_list(sigs))
            if risks is not None:
                b.risks = json.dumps(parse_list(risks))
            if steps is not None:
                b.next_steps = json.dumps(parse_list(steps))

            sc = row.get(f"{key}_score")
            if sc is not None and str(sc).strip() != "":
                try:
                    b.score = max(0, min(5, int(float(str(sc)))))
                except Exception:
                    pass
            yes = row.get(f"{key}_yes")
            if yes is not None:
                b.yes = parse_bool(yes)

        db.session.commit()
        return d.id

def main():
    ap = argparse.ArgumentParser(description="Import CSV into MEDPICC deals DB.")
    ap.add_argument("csv_file", help="Path to CSV with deals")
    ap.add_argument("--update", action="store_true",
                    help="Upsert by (name, account). If not set, always create new deals.")
    ap.add_argument("--encoding", default="utf-8", help="CSV encoding (default utf-8)")
    ap.add_argument("--delimiter", default=",", help="CSV delimiter (default ,)")
    args = ap.parse_args()

    path = Path(args.csv_file)
    if not path.exists():
        print(f"File not found: {path}", file=sys.stderr)
        sys.exit(1)

    with path.open("r", encoding=args.encoding, newline="") as f:
        reader = csv.DictReader(f, delimiter=args.delimiter)
        count = 0
        ids = []
        for row in reader:
            deal_id = upsert_deal(row, args.update)
            ids.append(deal_id)
            count += 1

    print(f"Imported {count} row(s). Deal IDs: {ids}")

if __name__ == "__main__":
    main()
