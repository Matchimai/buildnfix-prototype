from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

from app import db

ROLES = ["admin", "coordinator", "supervisor", "technician"]
INQUIRY_SOURCES = ["website", "social_media", "whatsapp", "phone_call", "referral"]
INQUIRY_STATUSES = ["new", "quoted", "converted", "lost"]
QUOTATION_STATUSES = ["draft", "sent", "approved", "rejected"]
JOB_STATUSES = ["scheduled", "in_progress", "completed", "verified"]
INVOICE_STATUSES = ["unpaid", "partial", "paid"]
ITEM_CATEGORIES = ["material", "labour", "outsourcing"]


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    name = db.Column(db.String(128), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    phone = db.Column(db.String(32))
    active = db.Column(db.Boolean, default=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username} ({self.role})>"


class Client(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)
    company = db.Column(db.String(128))
    phone = db.Column(db.String(32))
    email = db.Column(db.String(128))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    inquiries = db.relationship("Inquiry", backref="client", lazy=True)


class Inquiry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    client_id = db.Column(db.Integer, db.ForeignKey("client.id"), nullable=False)
    source = db.Column(db.String(32), default="website")
    scope_description = db.Column(db.Text, nullable=False)
    site_address = db.Column(db.String(256))
    gps_lat = db.Column(db.String(32))
    gps_lng = db.Column(db.String(32))
    status = db.Column(db.String(20), default="new")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by_id = db.Column(db.Integer, db.ForeignKey("user.id"))

    created_by = db.relationship("User")
    quotations = db.relationship("Quotation", backref="inquiry", lazy=True)
    photos = db.relationship("InquiryPhoto", backref="inquiry", lazy=True, cascade="all, delete-orphan")

    def follow_up_milestones(self):
        """Return which CRM follow-up checkpoints (days since creation) are due."""
        if self.status in ("converted", "lost"):
            return []
        age_days = (datetime.utcnow() - self.created_at).days
        due = []
        for milestone in (7, 30, 90, 180):
            if age_days >= milestone:
                due.append(milestone)
        return due


class InquiryPhoto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    inquiry_id = db.Column(db.Integer, db.ForeignKey("inquiry.id"), nullable=False)
    filepath = db.Column(db.String(256), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


class Quotation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    inquiry_id = db.Column(db.Integer, db.ForeignKey("inquiry.id"), nullable=False)
    status = db.Column(db.String(20), default="draft")
    subtotal = db.Column(db.Float, default=0.0)
    vat_amount = db.Column(db.Float, default=0.0)
    total = db.Column(db.Float, default=0.0)
    ai_generated = db.Column(db.Boolean, default=False)
    po_reference = db.Column(db.String(64))
    advance_required = db.Column(db.Float, default=0.0)
    advance_received = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    sent_at = db.Column(db.DateTime)
    approved_at = db.Column(db.DateTime)

    items = db.relationship("QuotationItem", backref="quotation", lazy=True, cascade="all, delete-orphan")
    job = db.relationship("Job", backref="quotation", uselist=False)

    def recalculate(self):
        self.subtotal = sum(item.line_total for item in self.items)
        self.vat_amount = round(self.subtotal * 0.05, 2)
        self.total = round(self.subtotal + self.vat_amount, 2)


class QuotationItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quotation_id = db.Column(db.Integer, db.ForeignKey("quotation.id"), nullable=False)
    category = db.Column(db.String(20), default="material")
    description = db.Column(db.String(256), nullable=False)
    qty = db.Column(db.Float, default=1.0)
    unit_price = db.Column(db.Float, default=0.0)
    line_total = db.Column(db.Float, default=0.0)


class Job(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    quotation_id = db.Column(db.Integer, db.ForeignKey("quotation.id"), nullable=False)
    status = db.Column(db.String(20), default="scheduled")
    scheduled_date = db.Column(db.Date)
    supervisor_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    technician_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    vehicle = db.Column(db.String(64))
    equipment = db.Column(db.String(128))
    percent_complete = db.Column(db.Integer, default=0)

    permits_ready = db.Column(db.Boolean, default=False)
    materials_ready = db.Column(db.Boolean, default=False)
    risk_assessment_done = db.Column(db.Boolean, default=False)

    checklist_complete = db.Column(db.Boolean, default=False)
    signature_data = db.Column(db.Text)
    signed_by_name = db.Column(db.String(128))
    signed_at = db.Column(db.DateTime)
    completion_report = db.Column(db.Text)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)

    supervisor = db.relationship("User", foreign_keys=[supervisor_id])
    technician = db.relationship("User", foreign_keys=[technician_id])
    photos = db.relationship("JobPhoto", backref="job", lazy=True, cascade="all, delete-orphan")
    invoice = db.relationship("Invoice", backref="job", uselist=False)


class JobPhoto(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey("job.id"), nullable=False)
    stage = db.Column(db.String(16), default="during")  # before / during / after
    filepath = db.Column(db.String(256), nullable=False)
    caption = db.Column(db.String(256))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


class Invoice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    job_id = db.Column(db.Integer, db.ForeignKey("job.id"), nullable=False)
    invoice_number = db.Column(db.String(32), unique=True, nullable=False)
    subtotal = db.Column(db.Float, default=0.0)
    vat_amount = db.Column(db.Float, default=0.0)
    total = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(20), default="unpaid")
    issued_at = db.Column(db.DateTime, default=datetime.utcnow)

    payments = db.relationship("Payment", backref="invoice", lazy=True, cascade="all, delete-orphan")

    @property
    def amount_paid(self):
        return sum(p.amount for p in self.payments)

    @property
    def amount_outstanding(self):
        return round(self.total - self.amount_paid, 2)


class Payment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoice.id"), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    method = db.Column(db.String(32), default="bank_transfer")
    note = db.Column(db.String(256))
    paid_at = db.Column(db.DateTime, default=datetime.utcnow)
