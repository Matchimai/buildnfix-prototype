from datetime import datetime
from urllib.parse import quote

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required

from app import db
from app.models import Invoice, Payment, Job

invoices_bp = Blueprint("invoices", __name__, url_prefix="/invoices")


def _next_invoice_number():
    year = datetime.utcnow().year
    count = Invoice.query.filter(Invoice.invoice_number.like(f"INV-{year}-%")).count()
    return f"INV-{year}-{count + 1:04d}"


@invoices_bp.route("/")
@login_required
def list_invoices():
    invoices = Invoice.query.order_by(Invoice.issued_at.desc()).all()
    return render_template("invoices/list.html", invoices=invoices)


@invoices_bp.route("/outstanding")
@login_required
def outstanding_report():
    invoices = [i for i in Invoice.query.all() if i.amount_outstanding > 0]
    invoices.sort(key=lambda i: i.issued_at)
    total_outstanding = sum(i.amount_outstanding for i in invoices)
    return render_template("invoices/outstanding.html", invoices=invoices, total_outstanding=total_outstanding)


@invoices_bp.route("/generate/<int:job_id>", methods=["POST"])
@login_required
def generate_invoice(job_id):
    job = Job.query.get_or_404(job_id)
    if job.status != "verified":
        flash("Job must be verified before an invoice can be generated.", "warning")
        return redirect(url_for("jobs.view_job", job_id=job.id))
    if job.invoice:
        flash("An invoice already exists for this job.", "info")
        return redirect(url_for("invoices.view_invoice", invoice_id=job.invoice.id))

    quotation = job.quotation
    invoice = Invoice(
        job_id=job.id,
        invoice_number=_next_invoice_number(),
        subtotal=quotation.subtotal,
        vat_amount=quotation.vat_amount,
        total=quotation.total,
    )
    db.session.add(invoice)
    db.session.commit()
    flash(f"Invoice {invoice.invoice_number} generated.", "success")
    return redirect(url_for("invoices.view_invoice", invoice_id=invoice.id))


@invoices_bp.route("/<int:invoice_id>")
@login_required
def view_invoice(invoice_id):
    invoice = Invoice.query.get_or_404(invoice_id)
    client = invoice.job.quotation.inquiry.client

    lines = [f"Hi {client.name}, invoice {invoice.invoice_number} from BuildNFix Group:", ""]
    for item in invoice.job.quotation.items:
        lines.append(
            f"{item.category.upper()} - {item.description}: "
            f"{item.qty:g} x AED {item.unit_price:,.2f} = AED {item.line_total:,.2f}"
        )
    lines += [
        "",
        f"Subtotal: AED {invoice.subtotal:,.2f}",
        f"VAT (5%): AED {invoice.vat_amount:,.2f}",
        f"Total: AED {invoice.total:,.2f}",
        f"Outstanding: AED {invoice.amount_outstanding:,.2f}",
    ]
    msg = "\n".join(lines)
    whatsapp_link = f"https://wa.me/?text={quote(msg)}"
    mailto_link = (
        f"mailto:{client.email}?subject={quote('Invoice ' + invoice.invoice_number + ' - BuildNFix Group')}"
        f"&body={quote(msg)}"
    )
    return render_template("invoices/view.html", invoice=invoice, whatsapp_link=whatsapp_link, mailto_link=mailto_link)


@invoices_bp.route("/<int:invoice_id>/pay", methods=["POST"])
@login_required
def record_payment(invoice_id):
    invoice = Invoice.query.get_or_404(invoice_id)
    amount = float(request.form.get("amount") or 0)
    if amount <= 0:
        flash("Enter a valid payment amount.", "warning")
        return redirect(url_for("invoices.view_invoice", invoice_id=invoice.id))

    db.session.add(Payment(
        invoice_id=invoice.id,
        amount=amount,
        method=request.form.get("method", "bank_transfer"),
        note=request.form.get("note", "").strip(),
    ))
    db.session.flush()
    if invoice.amount_paid >= invoice.total:
        invoice.status = "paid"
    elif invoice.amount_paid > 0:
        invoice.status = "partial"
    db.session.commit()
    flash("Payment recorded.", "success")
    return redirect(url_for("invoices.view_invoice", invoice_id=invoice.id))