from datetime import datetime, timedelta

from flask import Blueprint, render_template
from flask_login import login_required, current_user

from app.models import Inquiry, Quotation, Job, Invoice, User

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
@login_required
def home():
    if current_user.role in ("admin", "coordinator"):
        return admin_dashboard()
    return my_jobs_dashboard()


def admin_dashboard():
    total_inquiries = Inquiry.query.count()
    new_inquiries = Inquiry.query.filter_by(status="new").count()
    quotations_sent = Quotation.query.filter_by(status="sent").count()
    quotations_approved = Quotation.query.filter_by(status="approved").count()

    jobs_scheduled = Job.query.filter_by(status="scheduled").count()
    jobs_in_progress = Job.query.filter_by(status="in_progress").count()
    jobs_completed = Job.query.filter(Job.status.in_(["completed", "verified"])).count()

    invoices = Invoice.query.all()
    total_invoiced = sum(i.total for i in invoices)
    total_collected = sum(i.amount_paid for i in invoices)
    total_outstanding = round(total_invoiced - total_collected, 2)
    overdue_invoices = [i for i in invoices if i.amount_outstanding > 0]

    technicians = User.query.filter(User.role.in_(["supervisor", "technician"])).count()

    follow_ups_due = []
    for inquiry in Inquiry.query.filter(Inquiry.status.notin_(["converted", "lost"])).all():
        milestones = inquiry.follow_up_milestones()
        if milestones:
            follow_ups_due.append((inquiry, max(milestones)))

    return render_template(
        "dashboard.html",
        total_inquiries=total_inquiries,
        new_inquiries=new_inquiries,
        quotations_sent=quotations_sent,
        quotations_approved=quotations_approved,
        jobs_scheduled=jobs_scheduled,
        jobs_in_progress=jobs_in_progress,
        jobs_completed=jobs_completed,
        total_invoiced=total_invoiced,
        total_collected=total_collected,
        total_outstanding=total_outstanding,
        overdue_invoices=overdue_invoices,
        technicians=technicians,
        follow_ups_due=follow_ups_due,
    )


def my_jobs_dashboard():
    if current_user.role == "supervisor":
        jobs = Job.query.filter_by(supervisor_id=current_user.id).order_by(Job.scheduled_date).all()
    else:
        jobs = Job.query.filter_by(technician_id=current_user.id).order_by(Job.scheduled_date).all()
    active_jobs = [j for j in jobs if j.status in ("scheduled", "in_progress")]
    done_jobs = [j for j in jobs if j.status in ("completed", "verified")]
    return render_template("my_jobs.html", active_jobs=active_jobs, done_jobs=done_jobs)
