# path: meddpicc/services.py
from __future__ import annotations
from datetime import datetime, date
from typing import Iterable, Mapping, Any
from .extensions import db
from .models import Deal

HEADER_MAP = {
    "name": "name",
    "deal_name": "name",
    "opportunity": "name",
    "account": "account",
    "account_name": "account",
    "owner": "owner",
    "amount": "amount",
    "currency": "currency",
    "stage": "stage",
    "close_date": "close_date",
    "metrics": "metrics",
    "economic_buyer": "economic_buyer",
    "decision_criteria": "decision_criteria",
    "decision_process": "decision_process",
    "paper_process": "paper_process",
    "identify_pain": "identify_pain",
    "pain": "identify_pain",
    "champion": "champion",
    "competition": "competition",
    "risks": "risks",
    "next_steps": "next_steps",
    "external_id": "external_id",
}

def _to_amount(v: Any) -> int | None:
    if v in (None, ""):
        return None
    if isinstance(v, (int,)):
        return v
    try:
        return int(float(v))
    except Exception:
        return None

def _to_date(v: Any):
    if v in (None, ""):
        return None
    if isinstance(v, date):
        return v
    try:
        return datetime.fromisoformat(str(v)).date()
    except Exception:
        return None

def upsert_deal(payload: Mapping[str, Any]) -> Deal:
    key = payload.get("external_id") or None
    if key:
        q = Deal.query.filter_by(external_id=key)
    else:
        q = Deal.query.filter_by(name=payload.get("name"), account=payload.get("account"))

    inst = q.first()
    if not inst:
        inst = Deal()
        db.session.add(inst)

    for k, v in payload.items():
        if not hasattr(Deal, k):
            continue
        if k == "amount":
            v = _to_amount(v)
        elif k == "close_date":
            v = _to_date(v)
        setattr(inst, k, v)

    inst.recompute_score()
    return inst

def import_rows(rows: Iterable[Mapping[str, Any]]) -> dict:
    inserted = updated = skipped = 0
    seen_ids: set[int] = set()

    for raw in rows:
        payload: dict[str, Any] = {}
        for raw_key, val in raw.items():
            norm = str(raw_key).strip().lower().replace(" ", "_")
            mapped = HEADER_MAP.get(norm)
            if mapped:
                payload[mapped] = val
            elif raw_key in ("extras",):
                payload["extras"] = val
        if not payload.get("name") or not payload.get("account"):
            skipped += 1
            continue
        inst = upsert_deal(payload)
        db.session.flush()
        if inst.id in seen_ids:
            updated += 1
        else:
            inserted += 1
            seen_ids.add(inst.id)

    db.session.commit()
    return {"inserted": inserted, "updated": updated, "skipped": skipped}
