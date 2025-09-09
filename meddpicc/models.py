# path: meddpicc/models.py
from __future__ import annotations
from datetime import datetime, date
from sqlalchemy import String, Integer, Date, DateTime, Text, Index
from .extensions import db

class Deal(db.Model):
    __tablename__ = "deals"

    id = db.Column(Integer, primary_key=True)
    created_at = db.Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    external_id = db.Column(String(128), unique=True, nullable=True)

    name = db.Column(String(200), nullable=False)
    account = db.Column(String(200), nullable=False)
    owner = db.Column(String(120), nullable=True)

    amount = db.Column(Integer, nullable=True)  # minor units
    currency = db.Column(String(8), nullable=True)

    stage = db.Column(String(64), nullable=True)
    close_date = db.Column(Date, nullable=True)

    metrics = db.Column(Text, nullable=True)
    economic_buyer = db.Column(Text, nullable=True)
    decision_criteria = db.Column(Text, nullable=True)
    decision_process = db.Column(Text, nullable=True)
    paper_process = db.Column(Text, nullable=True)
    identify_pain = db.Column(Text, nullable=True)
    champion = db.Column(Text, nullable=True)
    competition = db.Column(Text, nullable=True)

    risks = db.Column(Text, nullable=True)
    next_steps = db.Column(Text, nullable=True)

    extras = db.Column(db.JSON, nullable=True)

    score = db.Column(Integer, nullable=True, default=0)

    __table_args__ = (
        Index("ix_deals_account_stage", "account", "stage"),
        Index("ix_deals_close_date", "close_date"),
    )

    def recompute_score(self) -> int:
        """Coarse: +10 per MEDDPICC field present; -10 if risks present (quick visual)."""
        score = 0
        for field in (
            "metrics",
            "economic_buyer",
            "decision_criteria",
            "decision_process",
            "paper_process",
            "identify_pain",
            "champion",
            "competition",
        ):
            val = getattr(self, field)
            if val and str(val).strip():
                score += 10
        if self.risks and str(self.risks).strip():
            score = max(0, score - 10)
        self.score = score
        return score
