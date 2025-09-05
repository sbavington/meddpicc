from __future__ import annotations
import json
from datetime import date, datetime
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, flash, send_file
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Integer, String, Text, Boolean, ForeignKey, Date
from sqlalchemy.orm import Mapped, mapped_column, relationship

app = Flask(__name__)
app.config["SECRET_KEY"] = "dev-key-change-me"
# place DB in app directory
BASE_DIR = Path(__file__).resolve().parent
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{(BASE_DIR / 'medpicc.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

MEDPICC_FIELDS = [
    ("metrics", "Metrics", "Quantified outcomes (ROI, KPI lift, cost savings)."),
    ("economicBuyer", "Economic Buyer", "Who has the final sign-off and budget authority?"),
    ("decisionCriteria", "Decision Criteria", "Technical, commercial, and risk criteria to choose a solution."),
    ("decisionProcess", "Decision Process", "Steps/stakeholders that drive the decision timeline."),
    ("paperProcess", "Paper Process", "Procurement to signature path: legal, security, approvals."),
    ("implicatePain", "Implicate the Pain", "Business pains and consequences if status quo remains."),
    ("champion", "Champion", "Influential insider who sells for you when you’re not there."),
    ("competition", "Competition", "Known/unknown alternatives including internal build."),
]

def parse_date(s):
    if not s:
        return None
    for fmt in ("%Y-%m-%d",):
        try:
            return datetime.strptime(s, fmt).date()
        except Exception:
            pass
    try:
        return date.fromisoformat(s)
    except Exception:
        return None

def health_color(pct: int) -> str:
    if pct <= 20:   return "#ff0000"
    if pct <= 40:   return "#ff7f7f"
    if pct <= 60:   return "#ffff00"
    if pct <= 75:   return "#fffacd"
    if pct <= 90:   return "#ccffcc"
    return "#00ff40"

def score_color_0_5(score: int) -> str:
    mapping = {0:"#ff0000",1:"#ff7f7f",2:"#ffff00",3:"#fffacd",4:"#ccffcc",5:"#00ff40"}
    return mapping.get(int(score or 0), "#ff0000")

class Deal(db.Model):
    __tablename__ = "deals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False, default="New Deal")
    owner: Mapped[str] = mapped_column(String(120), default="")
    amount: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stage: Mapped[str] = mapped_column(String(80), default="Discovery")
    close_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    account: Mapped[str] = mapped_column(String(160), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    blocks: Mapped[list['Block']] = relationship("Block", back_populates="deal", cascade="all, delete-orphan")

    def ensure_blocks(self):
        existing = {b.key for b in self.blocks}
        for key, _, _ in MEDPICC_FIELDS:
            if key not in existing:
                self.blocks.append(Block(key=key, summary="", signals="[]", risks="[]", next_steps="[]", score=0, yes=False))

    def score_total(self) -> int:
        return sum((b.score or 0) for b in self.blocks)

    def score_pct(self) -> int:
        return round((self.score_total() / (len(MEDPICC_FIELDS) * 5)) * 100) if self.blocks else 0

    def coverage_pct(self) -> int:
        answered = 0
        for b in self.blocks:
            if (b.summary or "").strip() or json.loads(b.signals) or json.loads(b.risks) or json.loads(b.next_steps) or b.yes:
                answered += 1
        return round((answered / len(MEDPICC_FIELDS)) * 100)

class Block(db.Model):
    __tablename__ = "blocks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(40), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="")
    signals: Mapped[str] = mapped_column(Text, default="[]")
    risks: Mapped[str] = mapped_column(Text, default="[]")
    next_steps: Mapped[str] = mapped_column(Text, default="[]")
    score: Mapped[int] = mapped_column(Integer, default=0)
    yes: Mapped[bool] = mapped_column(Boolean, default=False)

    deal_id: Mapped[int] = mapped_column(ForeignKey("deals.id"))
    deal: Mapped['Deal'] = relationship("Deal", back_populates="blocks")

    def signals_list(self): return json.loads(self.signals or "[]")
    def risks_list(self): return json.loads(self.risks or "[]")
    def steps_list(self): return json.loads(self.next_steps or "[]")

@app.context_processor
def inject_globals():
    return dict(MEDPICC_FIELDS=MEDPICC_FIELDS, health_color=health_color, score_color_0_5=score_color_0_5)

@app.route("/")
def index():
    with app.app_context():
        db.create_all()
    owner = request.args.get('owner', '').strip()
    q = Deal.query
    if owner:
        q = q.filter(Deal.owner == owner)
    deals = q.order_by(Deal.id.desc()).all()
    owners = [row[0] for row in db.session.query(Deal.owner).distinct().all() if row[0]]
    for d in deals:
        d.ensure_blocks()
    db.session.commit()
    return render_template("index.html", deals=deals, owners=owners, selected_owner=owner)

@app.route("/deal/new", methods=["GET", "POST"])
def deal_new():
    if request.method == "POST":
        d = Deal(
            name=request.form.get("name") or "New Deal",
            owner=request.form.get("owner") or "",
            amount=int(request.form["amount"]) if request.form.get("amount") else None,
            stage=request.form.get("stage") or "Discovery",
            close_date=parse_date(request.form.get("close_date")),
            account=request.form.get("account") or "",
            notes=request.form.get("notes") or "",
        )
        d.ensure_blocks()
        # Update blocks from plain textareas (one item per line)
        for key, _, _ in MEDPICC_FIELDS:
            b = next((x for x in d.blocks if x.key == key), None)
            b.summary = request.form.get(f"{key}_summary") or ""
            def _lines(name):
                raw = request.form.get(name, "").strip()
                return [x.strip() for x in raw.splitlines() if x.strip()] if raw else None
            txt_sig = _lines(f"{key}_signals_text")
            txt_ris = _lines(f"{key}_risks_text")
            txt_nxt = _lines(f"{key}_next_steps_text")
            if txt_sig is not None: b.signals = json.dumps(txt_sig)
            if txt_ris is not None: b.risks = json.dumps(txt_ris)
            if txt_nxt is not None: b.next_steps = json.dumps(txt_nxt)
            b.score = int(request.form.get(f"{key}_score") or 0)
            b.yes = request.form.get(f"{key}_yes") == "on"
        db.session.add(d)
        db.session.commit()
        flash("Deal created", "success")
        return redirect(url_for("deal_view", deal_id=d.id))
    return render_template("deal_form.html", deal=None, blocks={})

@app.route("/deal/<int:deal_id>")
def deal_view(deal_id: int):
    d = Deal.query.get_or_404(deal_id)
    d.ensure_blocks()
    db.session.commit()
    blocks = {b.key: b for b in d.blocks}
    return render_template("deal_view.html", deal=d, blocks=blocks)

@app.route("/deal/<int:deal_id>/edit", methods=["GET", "POST"])
def deal_edit(deal_id: int):
    d = Deal.query.get_or_404(deal_id)
    d.ensure_blocks()
    if request.method == "POST":
        d.name = request.form.get("name") or d.name
        d.owner = request.form.get("owner") or ""
        d.amount = int(request.form["amount"]) if request.form.get("amount") else None
        d.stage = request.form.get("stage") or "Discovery"
        d.close_date = parse_date(request.form.get("close_date"))
        d.account = request.form.get("account") or ""
        d.notes = request.form.get("notes") or ""

        for key, _, _ in MEDPICC_FIELDS:
            b = next((x for x in d.blocks if x.key == key), None)
            if not b:
                b = Block(key=key, deal=d)
                d.blocks.append(b)
            b.summary = request.form.get(f"{key}_summary") or ""
            def _lines(name):
                raw = request.form.get(name, "").strip()
                return [x.strip() for x in raw.splitlines() if x.strip()] if raw else None
            txt_sig = _lines(f"{key}_signals_text")
            txt_ris = _lines(f"{key}_risks_text")
            txt_nxt = _lines(f"{key}_next_steps_text")
            if txt_sig is not None: b.signals = json.dumps(txt_sig)
            if txt_ris is not None: b.risks = json.dumps(txt_ris)
            if txt_nxt is not None: b.next_steps = json.dumps(txt_nxt)
            b.score = int(request.form.get(f"{key}_score") or 0)
            b.yes = request.form.get(f"{key}_yes") == "on"

        db.session.commit()
        flash("Deal updated", "success")
        return redirect(url_for("deal_view", deal_id=d.id))

    blocks = {b.key: b for b in d.blocks}
    return render_template("deal_form.html", deal=d, blocks=blocks)

@app.route("/deal/<int:deal_id>/delete", methods=["POST"])
def deal_delete(deal_id: int):
    d = Deal.query.get_or_404(deal_id)
    db.session.delete(d)
    db.session.commit()
    flash("Deal deleted", "success")
    return redirect(url_for("index"))

@app.route("/export/json")
def export_json():
    deals = Deal.query.all()
    out = []
    for d in deals:
        out.append(dict(
            id=d.id,
            name=d.name, owner=d.owner, amount=d.amount, stage=d.stage,
            close_date=str(d.close_date) if d.close_date else None,
            account=d.account, notes=d.notes,
            medpicc={b.key: dict(
                summary=b.summary,
                signals=json.loads(b.signals or "[]"),
                risks=json.loads(b.risks or "[]"),
                nextSteps=json.loads(b.next_steps or "[]"),
                score=b.score, yes=b.yes
            ) for b in d.blocks}
        ))
    path = BASE_DIR / "export_medpicc.json"
    path.write_text(json.dumps(out, indent=2))
    return send_file(path, as_attachment=True, download_name="medpicc_export.json")

@app.route("/import/json", methods=["POST"])
def import_json():
    file = request.files.get("file")
    if not file:
        flash("No file provided", "error")
        return redirect(url_for("index"))
    try:
        data = json.load(file)
        if isinstance(data, dict):
            data = [data]
        for drow in data:
            d = Deal(
                name=drow.get("name", "Imported Deal"),
                owner=drow.get("owner", ""),
                amount=drow.get("amount"),
                stage=drow.get("stage", "Discovery"),
                close_date=parse_date(drow.get("close_date")),
                account=drow.get("account", ""),
                notes=drow.get("notes", ""),
            )
            db.session.add(d)
            db.session.flush()
            for key, _, _ in MEDPICC_FIELDS:
                row = (drow.get("medpicc") or {}).get(key, {}) if drow.get("medpicc") else {}
                b = Block(
                    key=key,
                    summary=row.get("summary",""),
                    signals=json.dumps(row.get("signals",[])),
                    risks=json.dumps(row.get("risks",[])),
                    next_steps=json.dumps(row.get("nextSteps",[])),
                    score=int(row.get("score",0)),
                    yes=bool(row.get("yes", False)),
                    deal=d,
                )
                db.session.add(b)
        db.session.commit()
        flash("Import complete", "success")
    except Exception as e:
        db.session.rollback()
        flash(f"Import failed: {e}", "error")
    return redirect(url_for("index"))

# Seed sample
@app.cli.command("init-db")
def init_db_cmd():
    db.create_all()
    if not Deal.query.first():
        d = Deal(name="Acme Corp – AI Assistant Platform", owner="Alex Seller", amount=420000, stage="Evaluation", account="Acme Corp")
        db.session.add(d)
        db.session.flush()
        seed_scores = {"metrics":4,"economicBuyer":4,"decisionCriteria":3,"decisionProcess":2,"paperProcess":2,"implicatePain":5,"champion":4,"competition":3}
        for key, _, _ in MEDPICC_FIELDS:
            b = Block(key=key, deal=d, score=seed_scores.get(key, 0))
            if key == "metrics":
                b.summary = "Targeting 25% reduction in L1 tickets and +10% CSAT within 2 quarters."
                b.signals = json.dumps(["Baseline 12k tickets/qtr", "CSAT 4.1 → target 4.5", "Pilot showing 18% deflection"])
                b.yes = True
            if key == "economicBuyer":
                b.summary = "CIO holds budget, signed DPA for pilot."
                b.yes = True
            db.session.add(b)
        db.session.commit()
        print("Database initialized with example data.")
    else:
        print("Database already initialized.")

if __name__ == "__main__":
    print(">>> starting via __main__")  # quick sanity check
    with app.app_context():
        db.create_all()
    app.run(debug=True, host="0.0.0.0", port=8000)
