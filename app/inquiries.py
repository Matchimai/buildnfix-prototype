from datetime import datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user

from app import db
from app.models import Inquiry, InquiryPhoto, Client, INQUIRY_SOURCES, INQUIRY_STATUSES
from app.utils import role_required, save_uploaded_photo

inquiries_bp = Blueprint("inquiries", __name__, url_prefix="/inquiries")


@inquiries_bp.route("/")
@login_required
@role_required("coordinator")
def list_inquiries():
    status_filter = request.args.get("status", "")
    query = Inquiry.query
    if status_filter:
        query = query.filter_by(status=status_filter)
    inquiries = query.order_by(Inquiry.created_at.desc()).all()
    return render_template(
        "inquiries/list.html", inquiries=inquiries, statuses=INQUIRY_STATUSES, status_filter=status_filter
    )


@inquiries_bp.route("/new", methods=["GET", "POST"])
@login_required
@role_required("coordinator")
def new_inquiry():
    if request.method == "POST":
        client_name = request.form.get("client_name", "").strip()
        client_phone = request.form.get("client_phone", "").strip()
        client_email = request.form.get("client_email", "").strip()
        client_company = request.form.get("client_company", "").strip()

        client = Client.query.filter_by(phone=client_phone).first() if client_phone else None
        if not client:
            client = Client(name=client_name, phone=client_phone, email=client_email, company=client_company)
            db.session.add(client)
            db.session.flush()

        inquiry = Inquiry(
            client_id=client.id,
            source=request.form.get("source", "website"),
            scope_description=request.form.get("scope_description", "").strip(),
            site_address=request.form.get("site_address", "").strip(),
            gps_lat=request.form.get("gps_lat", "").strip(),
            gps_lng=request.form.get("gps_lng", "").strip(),
            created_by_id=current_user.id,
        )
        db.session.add(inquiry)
        db.session.flush()

        for f in request.files.getlist("site_photos"):
            rel_path = save_uploaded_photo(f, subfolder="inquiries")
            if rel_path:
                db.session.add(InquiryPhoto(inquiry_id=inquiry.id, filepath=rel_path))

        db.session.commit()
        flash("Inquiry captured successfully.", "success")
        return redirect(url_for("inquiries.view_inquiry", inquiry_id=inquiry.id))

    return render_template("inquiries/form.html", sources=INQUIRY_SOURCES)


@inquiries_bp.route("/<int:inquiry_id>")
@login_required
@role_required("coordinator")
def view_inquiry(inquiry_id):
    inquiry = Inquiry.query.get_or_404(inquiry_id)
    return render_template("inquiries/view.html", inquiry=inquiry)


@inquiries_bp.route("/<int:inquiry_id>/status", methods=["POST"])
@login_required
@role_required("coordinator")
def update_status(inquiry_id):
    inquiry = Inquiry.query.get_or_404(inquiry_id)
    inquiry.status = request.form.get("status", inquiry.status)
    db.session.commit()
    flash("Inquiry status updated.", "success")
    return redirect(url_for("inquiries.view_inquiry", inquiry_id=inquiry.id))
