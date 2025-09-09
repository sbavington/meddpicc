# path: meddpicc/deals/routes.py
from __future__ import annotations
from flask import render_template, request, redirect, url_for, flash
from sqlalchemy import select
from ..extensions import db
from ..models import Deal
from . import bp

@bp.get("")
def list_deals():
    q = request.args.get("q")
    stage = request.args.get("stage")
    sort = request.args.get("sort", "-score")
    min_score = request.args.get("min_score", type=int)

    stmt = select(Deal)
    if q:
        like = f"%{q}%"
        stmt = stmt.filter(Deal.name.ilike(like) | Deal.account.ilike(like))
    if stage:
        stmt = stmt.filter(Deal.stage == stage)
    if min_score is not None:
        stmt = stmt.filter(Deal.score >= min_score)

    if sort == "-score":
        stmt = stmt.order_by(Deal.score.desc())
    elif sort == "close_date":
        stmt = stmt.order_by(Deal.close_date.asc())
    else:
        stmt = stmt.order_by(Deal.id.desc())

    deals = db.session.execute(stmt).scalars().all()
    stages = sorted({d.stage for d in deals if d.stage})
    return render_template("deals_list.html", deals=deals, stages=stages)

@bp.get("/<int:deal_id>")
def deal_detail(deal_id: int):
    deal = db.get_or_404(Deal, deal_id)
    return render_template("deal_detail.html", deal=deal)

@bp.get("/new")
@bp.post("/new")
def deal_new():
    if request.method == "POST":
        form = request.form
        deal = Deal(name=form.get("name", "Untitled"), account=form.get("account", "Unknown"))
        for f in (
            "owner","amount","currency","stage","close_date","metrics","economic_buyer",
            "decision_criteria","decision_process","paper_process","identify_pain","champion",
            "competition","risks","next_steps",
        ):
            val = form.get(f)
            if val:
                setattr(deal, f, val)
        deal.recompute_score()
        db.session.add(deal)
        db.session.commit()
        flash("Deal created", "success")
        return redirect(url_for("deals.list_deals"))
    return render_template("deal_form.html")

@bp.get("/<int:deal_id>/edit")
@bp.post("/<int:deal_id>/edit")
def deal_edit(deal_id: int):
    deal = db.get_or_404(Deal, deal_id)
    if request.method == "POST":
        form = request.form
        for f in (
            "name","account","owner","amount","currency","stage","close_date","metrics",
            "economic_buyer","decision_criteria","decision_process","paper_process",
            "identify_pain","champion","competition","risks","next_steps",
        ):
            val = form.get(f)
            if val is not None:
                setattr(deal, f, val)
        deal.recompute_score()
        db.session.commit()
        flash("Deal updated", "success")
        return redirect(url_for("deals.deal_detail", deal_id=deal.id))
    return render_template("deal_form.html", deal=deal)
