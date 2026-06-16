from datetime import datetime
from urllib.parse import quote

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, current_app
from flask_login import login_required, current_user

from app import db
from app.models import Quotation, QuotationItem, Inquiry, ITEM_CATEGORIES
from app.utils import role_required
from app.ai import generate_quotation_draft

quotations_bp = Blueprint("quotations", __name__, url_prefix="/quotations")


@quotations_bp.route("/")
@login_required
@role_required("coordinator")
def list_quotations():
    status_filter = request.args.get("status", "")
    query = Quotation.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    quotations = query.order_by(Quotation.created_at.desc()).all()
    return render_template("quotations/list.html", quotations=quotations, status_filter=status_filter)


@quotations_bp.route("/new/<int:inquiry_id>", methods=["GET", "POST"])
@login_required
@role_required("coordinator")
def new_quotation(inquiry_id):
    inquiry = Inquiry.query.get_or_404(inquiry_id)

    if request.method == "POST":
        quotation = Quotation(inquiry_id=inquiry.id, po_reference=request.form.get("po_reference", "").strip())
        quotation.advance_required = float(request.form.get("advance_required") or 0)
        quotation.ai_generated = request.form.get("ai_generated") == "1"
        db.session.add(quotation)
        db.session.flush()

        categories = request.form.getlist("category[]")
        descriptions = request.form.getlist("description[]")
        qtys = request.form.getlist("qty[]")
        prices = request.form.getlist("unit_price[]")

        for cat, desc, qty, price in zip(categories, descriptions, qtys, prices):
            if not desc.strip():
                continue
            qty_f = float(qty or 0)
            price_f = float(price or 0)
            db.session.add(QuotationItem(
                quotation_id=quotation.id,
                category=cat if cat in ITEM_CATEGORIES else "material",
                description=desc.strip(),
                qty=qty_f,
                unit_price=price_f,
                line_total=round(qty_f * price_f, 2),
            ))

        db.session.flush()
        quotation.recalculate()
        inquiry.status = "quoted"
        db.session.commit()
        flash("Quotation created.", "success")
        return redirect(url_for("quotations.view_quotation", quotation_id=quotation.id))

    return render_template("quotations/form.html", inquiry=inquiry)


@quotations_bp.route("/ai-draft/<int:inquiry_id>", methods=["POST"])
@login_required
@role_required("coordinator")
def ai_draft(inquiry_id):
    inquiry = Inquiry.query.get_or_404(inquiry_id)
    items, used_live_ai = generate_quotation_draft(inquiry.scope_description)
    return jsonify({"items": items, "used_live_ai": used_live_ai})


@quotations_bp.route("/<int:quotation_id>")
@login_required
@role_required("coordinator")
def view_quotation(quotation_id):
    quotation = Quotation.query.get_or_404(quotation_id)
    client = quotation.inquiry.client

    lines = [f"Hi {client.name}, here is your quotation #{quotation.id} from BuildNFix Group:", ""]
    for item in quotation.items:
        lines.append(
            f"{item.category.upper()} - {item.description}: "
            f"{item.qty:g} x AED {item.unit_price:,.2f} = AED {item.line_total:,.2f}"
        )
    lines += [
        "",
        f"Subtotal: AED {quotation.subtotal:,.2f}",
        f"VAT (5%): AED {quotation.vat_amount:,.2f}",
        f"Total: AED {quotation.total:,.2f}",
        "",
        "Please reply to confirm approval.",
    ]
    whatsapp_msg = "\n".join(lines)
    whatsapp_link = f"https://wa.me/?text={quote(whatsapp_msg)}"
    mailto_link = (
        f"mailto:{client.email}?subject={quote('Quotation #' + str(quotation.id) + ' - BuildNFix Group')}"
        f"&body={quote(whatsapp_msg)}"
    )
    return render_template(
        "quotations/view.html", quotation=quotation, whatsapp_link=whatsapp_link, mailto_link=mailto_link
    )


@quotations_bp.route("/<int:quotation_id>/send", methods=["POST"])
@login_required
@role_required("coordinator")
def send_quotation(quotation_id):
    quotation = Quotation.query.get_or_404(quotation_id)
    quotation.status = "sent"
    quotation.sent_at = datetime.utcnow()
    db.session.commit()
    flash("Quotation marked as sent.", "success")
    return redirect(url_for("quotations.view_quotation", quotation_id=quotation.id))


@quotations_bp.route("/<int:quotation_id>/approve", methods=["POST"])
@login_required
@role_required("coordinator")
def approve_quotation(quotation_id):
    quotation = Quotation.query.get_or_404(quotation_id)
    quotation.status = "approved"
    quotation.approved_at = datetime.utcnow()
    quotation.inquiry.status = "converted"
    db.session.commit()
    flash("Quotation approved. You can now schedule the job.", "success")
    return redirect(url_for("quotations.view_quotation", quotation_id=quotation.id))


@quotations_bp.route("/<int:quotation_id>/reject", methods=["POST"])
@login_required
@role_required("coordinator")
def reject_quotation(quotation_id):
    quotation = Quotation.query.get_or_404(quotation_id)
    quotation.status = "rejected"
    db.session.commit()
    flash("Quotation marked as rejected.", "info")
    return redirect(url_for("quotations.view_quotation", quotation_id=quotation.id))