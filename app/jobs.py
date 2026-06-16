from datetime import datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, abort
from flask_login import login_required, current_user

from app import db
from app.models import Job, JobPhoto, Quotation, User
from app.utils import role_required, save_uploaded_photo, save_signature_data_url
from app.ai import generate_completion_report

jobs_bp = Blueprint("jobs", __name__, url_prefix="/jobs")


def _can_access_job(job):
    if current_user.role in ("admin", "coordinator", "supervisor"):
        return True
    return job.technician_id == current_user.id


@jobs_bp.route("/")
@login_required
def list_jobs():
    status_filter = request.args.get("status", "")
    if current_user.role in ("admin", "coordinator"):
        query = Job.query
    elif current_user.role == "supervisor":
        query = Job.query.filter_by(supervisor_id=current_user.id)
    else:
        query = Job.query.filter_by(technician_id=current_user.id)
    if status_filter:
        query = query.filter_by(status=status_filter)
    jobs = query.order_by(Job.scheduled_date.desc()).all()
    return render_template("jobs/list.html", jobs=jobs, status_filter=status_filter)


@jobs_bp.route("/new/<int:quotation_id>", methods=["GET", "POST"])
@login_required
@role_required("coordinator")
def new_job(quotation_id):
    quotation = Quotation.query.get_or_404(quotation_id)
    if quotation.status != "approved":
        flash("Only approved quotations can be scheduled as a job.", "warning")
        return redirect(url_for("quotations.view_quotation", quotation_id=quotation.id))
    if quotation.job:
        flash("This quotation already has a job scheduled.", "info")
        return redirect(url_for("jobs.view_job", job_id=quotation.job.id))

    supervisors = User.query.filter_by(role="supervisor", active=True).all()
    technicians = User.query.filter_by(role="technician", active=True).all()

    if request.method == "POST":
        job = Job(
            quotation_id=quotation.id,
            scheduled_date=datetime.strptime(request.form["scheduled_date"], "%Y-%m-%d").date(),
            supervisor_id=request.form.get("supervisor_id") or None,
            technician_id=request.form.get("technician_id") or None,
            vehicle=request.form.get("vehicle", "").strip(),
            equipment=request.form.get("equipment", "").strip(),
            permits_ready="permits_ready" in request.form,
            materials_ready="materials_ready" in request.form,
            risk_assessment_done="risk_assessment_done" in request.form,
        )
        db.session.add(job)
        db.session.commit()
        flash("Job scheduled and team assigned.", "success")
        return redirect(url_for("jobs.view_job", job_id=job.id))

    return render_template("jobs/form.html", quotation=quotation, supervisors=supervisors, technicians=technicians)


@jobs_bp.route("/<int:job_id>")
@login_required
def view_job(job_id):
    job = Job.query.get_or_404(job_id)
    if not _can_access_job(job):
        abort(403)
    return render_template("jobs/detail.html", job=job)


@jobs_bp.route("/<int:job_id>/start", methods=["POST"])
@login_required
@role_required("supervisor", "technician")
def start_job(job_id):
    job = Job.query.get_or_404(job_id)
    if not _can_access_job(job):
        abort(403)
    if job.status == "scheduled":
        job.status = "in_progress"
        db.session.commit()
        flash("Job started.", "success")
    return redirect(url_for("jobs.view_job", job_id=job.id))


@jobs_bp.route("/<int:job_id>/progress", methods=["POST"])
@login_required
@role_required("supervisor", "technician")
def update_progress(job_id):
    job = Job.query.get_or_404(job_id)
    if not _can_access_job(job):
        abort(403)
    percent = int(request.form.get("percent_complete", job.percent_complete))
    job.percent_complete = max(0, min(100, percent))
    if job.status == "scheduled" and job.percent_complete > 0:
        job.status = "in_progress"
    db.session.commit()
    flash("Progress updated.", "success")
    return redirect(url_for("jobs.view_job", job_id=job.id))


@jobs_bp.route("/<int:job_id>/photo", methods=["POST"])
@login_required
@role_required("supervisor", "technician")
def upload_photo(job_id):
    job = Job.query.get_or_404(job_id)
    if not _can_access_job(job):
        abort(403)
    stage = request.form.get("stage", "during")
    caption = request.form.get("caption", "").strip()
    files = request.files.getlist("photo")
    saved_any = False
    for f in files:
        rel_path = save_uploaded_photo(f, subfolder=f"jobs/{job.id}")
        if rel_path:
            db.session.add(JobPhoto(job_id=job.id, stage=stage, filepath=rel_path, caption=caption))
            saved_any = True
    if saved_any:
        db.session.commit()
        flash("Photo(s) uploaded.", "success")
    else:
        flash("No valid image selected.", "warning")
    return redirect(url_for("jobs.view_job", job_id=job.id))


@jobs_bp.route("/<int:job_id>/mark-complete", methods=["POST"])
@login_required
@role_required("supervisor", "technician")
def mark_complete(job_id):
    job = Job.query.get_or_404(job_id)
    if not _can_access_job(job):
        abort(403)
    job.percent_complete = 100
    job.status = "completed"
    db.session.commit()
    flash("Job marked as complete by site team. Awaiting supervisor verification & sign-off.", "success")
    return redirect(url_for("jobs.view_job", job_id=job.id))


@jobs_bp.route("/<int:job_id>/ai-report", methods=["POST"])
@login_required
@role_required("supervisor")
def ai_report(job_id):
    job = Job.query.get_or_404(job_id)
    scope_text = job.quotation.inquiry.scope_description
    items_summary = ", ".join(
        f"{it.description} (qty {it.qty})" for it in job.quotation.items
    ) or "as per approved quotation"
    report, used_live_ai = generate_completion_report(job, scope_text, items_summary)
    return jsonify({"report": report, "used_live_ai": used_live_ai})


@jobs_bp.route("/<int:job_id>/verify", methods=["GET", "POST"])
@login_required
@role_required("supervisor")
def verify_job(job_id):
    job = Job.query.get_or_404(job_id)
    if not _can_access_job(job):
        abort(403)

    if request.method == "POST":
        job.checklist_complete = "checklist_complete" in request.form
        job.completion_report = request.form.get("completion_report", "").strip()
        job.signed_by_name = request.form.get("signed_by_name", "").strip()
        signature_data = request.form.get("signature_data", "")
        if signature_data:
            job.signature_data = save_signature_data_url(signature_data)
        job.status = "verified"
        job.completed_at = datetime.utcnow()
        db.session.commit()
        flash("Job verified and signed off. Invoice can now be generated.", "success")
        return redirect(url_for("jobs.view_job", job_id=job.id))

    return render_template("jobs/verify.html", job=job)