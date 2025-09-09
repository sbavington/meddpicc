# path: meddpicc/xlsx_import.py
from __future__ import annotations
from pathlib import Path
from typing import List, Dict, Any
import math
import pandas as pd

XLSX_MAP = {
    "opportunity name": "name",
    "account": "account",
    "reseller": "reseller",
    "status": "stage",
    "forecast category": "forecast_category",
    "est. close date": "close_date",
    "actual revenue": "actual_revenue",
    "total net to trend price": "price_trend",
    "(do not modify) opportunity": "external_id",
    "opportunity id": "opportunity_id",
    "distributor s/i": "distributor",
}

def _minor_units(x: float | int | None) -> int | None:
    if x is None:
        return None
    try:
        if isinstance(x, float) and math.isnan(x):
            return None
    except Exception:
        pass
    try:
        return int(round(float(x) * 100))
    except Exception:
        return None

def parse_xlsx(path: Path, sheet_name: str = "All Opportunities") -> List[Dict[str, Any]]:
    df = pd.read_excel(path, sheet_name=sheet_name)
    norm_cols = [str(c).strip().lower() for c in df.columns]
    rename = {}
    for raw, norm in zip(df.columns, norm_cols):
        if norm in XLSX_MAP:
            rename[raw] = XLSX_MAP[norm]
    df = df.rename(columns=rename)

    out: List[Dict[str, Any]] = []
    for _, r in df.iterrows():
        ext = r.get("external_id") or r.get("opportunity_id")
        name = r.get("name")
        account = r.get("account") or r.get("reseller")
        if pd.isna(name) or pd.isna(account):
            continue

        stage = r.get("stage")
        if pd.isna(stage) or stage is None:
            stage = r.get("forecast_category")

        actual_revenue = r.get("actual_revenue")
        price_trend = r.get("price_trend")
        if pd.notna(actual_revenue) and float(actual_revenue) > 0:
            amount_minor = _minor_units(actual_revenue)
        else:
            amount_minor = _minor_units(price_trend)

        close_date = r.get("close_date")
        if pd.notna(close_date):
            try:
                close_date = pd.to_datetime(close_date).date()
            except Exception:
                close_date = None
        else:
            close_date = None

        extras = {
            "forecast_category": r.get("forecast_category"),
            "distributor": r.get("distributor"),
            "reseller": r.get("reseller"),
            "opportunity_id": r.get("opportunity_id"),
            "price_trend": price_trend,
            "actual_revenue": actual_revenue,
            "status": r.get("stage"),
        }

        payload: Dict[str, Any] = {
            "external_id": str(ext) if pd.notna(ext) else None,
            "name": str(name),
            "account": str(account),
            "stage": None if pd.isna(stage) else str(stage),
            "close_date": close_date,
            "amount": amount_minor,
            "currency": None,
            "extras": extras,
        }
        out.append(payload)

    return out
