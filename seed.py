"""
Seeds the database with demo users and sample records spanning every stage
of the workflow (new inquiry -> quoted -> scheduled -> in progress ->
verified -> invoiced -> partially paid), so a reviewer can see the whole
pipeline immediately without re-entering data by hand.

Run with:  python seed.py
"""
from datetime import datetime, timedelta, date

from app import create_app, db
from app.models import (
    User, Client, Inquiry, Quotation, QuotationItem, Job, Invoice, Payment
)

app = create_app()

with app.app_context():
    db.create_all()

    if User.query.first():
        print("Database already seeded. Delete buildnfix.db to reseed from scratch.")
    else:
        admin = User(username="admin", name="Syed Hassan", role="admin")
        admin.set_password("admin123")
        coordinator = User(username="coordinator", name="Aisha Rahman", role="coordinator")
        coordinator.set_password("coord123")
        supervisor = User(username="supervisor", name="Rahul Menon", role="supervisor")
        supervisor.set_password("super123")
        technician = User(username="technician", name="Faisal Ahmed", role="technician")
        technician.set_password("tech123")
        db.session.add_all([admin, coordinator, supervisor, technician])
        db.session.flush()

        # --- Client / Inquiry 1: brand-new lead, untouched ---
        c1 = Client(name="Mona Khalil", phone="+971501112233", email="mona.k@example.com", company="Emaar Properties")
        i1 = Inquiry(
            client=c1, source="whatsapp",
            scope_description="AC servicing for 3 split units in villa, one unit not cooling at all.",
            site_address="Emirates Hills, Villa 14", status="new",
            created_by_id=coordinator.id, created_at=datetime.utcnow() - timedelta(hours=4),
        )
        db.session.add_all([c1, i1])

        # --- Client / Inquiry 2: quoted, awaiting client decision ---
        c2 = Client(name="John Carter", phone="+971502223344", email="john.carter@example.com", company="Damac Hills")
        i2 = Inquiry(
            client=c2, source="referral",
            scope_description="Repaint living room and 2 bedrooms, approx 90 sq.m, light grey finish.",
            site_address="Damac Hills, Villa 27", status="quoted",
            created_by_id=coordinator.id, created_at=datetime.utcnow() - timedelta(days=8),
        )
        db.session.add_all([c2, i2])
        db.session.flush()
        q2 = Quotation(inquiry_id=i2.id, status="sent", ai_generated=True, sent_at=datetime.utcnow() - timedelta(days=7))
        db.session.add(q2)
        db.session.flush()
        for cat, desc, qty, price in [
            ("material", "Emulsion paint (premium, washable) - per litre", 18, 35),
            ("material", "Surface filler & sandpaper", 1, 60),
            ("labour", "Painting labour (per sq.m, incl. prep)", 90, 18),
        ]:
            db.session.add(QuotationItem(quotation_id=q2.id, category=cat, description=desc, qty=qty, unit_price=price, line_total=qty*price))
        db.session.flush()
        q2.recalculate()

        # --- Client / Inquiry 3: job in progress ---
        c3 = Client(name="Dulsco Facilities Team", phone="+971503334455", email="ops@dulsco.example.com", company="Dulsco")
        i3 = Inquiry(
            client=c3, source="website",
            scope_description="Plumbing leak repair in staff accommodation block B, kitchen riser.",
            site_address="Dulsco Camp, Jebel Ali", status="converted",
            created_by_id=coordinator.id, created_at=datetime.utcnow() - timedelta(days=5),
        )
        db.session.add_all([c3, i3])
        db.session.flush()
        q3 = Quotation(inquiry_id=i3.id, status="approved", approved_at=datetime.utcnow() - timedelta(days=4))
        db.session.add(q3)
        db.session.flush()
        for cat, desc, qty, price in [
            ("material", "PVC/CPVC piping & fittings", 1, 220),
            ("labour", "Plumbing labour (per visit)", 1, 200),
        ]:
            db.session.add(QuotationItem(quotation_id=q3.id, category=cat, description=desc, qty=qty, unit_price=price, line_total=qty*price))
        db.session.flush()
        q3.recalculate()
        job3 = Job(
            quotation_id=q3.id, status="in_progress", scheduled_date=date.today(),
            supervisor_id=supervisor.id, technician_id=technician.id,
            vehicle="Van 03", equipment="Pipe wrench set, pressure tester",
            permits_ready=True, materials_ready=True, risk_assessment_done=True,
            percent_complete=45,
        )
        db.session.add(job3)

        # --- Client / Inquiry 4: full pipeline, invoiced & partially paid ---
        c4 = Client(name="Sara Al Mansoori", phone="+971504445566", email="sara.m@example.com", company="")
        i4 = Inquiry(
            client=c4, source="phone_call",
            scope_description="Deep cleaning and AC servicing for 4BR villa before tenant move-in.",
            site_address="Arabian Ranches, Villa 8", status="converted",
            created_by_id=coordinator.id, created_at=datetime.utcnow() - timedelta(days=20),
        )
        db.session.add_all([c4, i4])
        db.session.flush()
        q4 = Quotation(inquiry_id=i4.id, status="approved", approved_at=datetime.utcnow() - timedelta(days=18))
        db.session.add(q4)
        db.session.flush()
        for cat, desc, qty, price in [
            ("material", "Cleaning consumables & chemicals", 1, 150),
            ("labour", "Cleaning crew labour (per visit)", 2, 120),
            ("material", "AC service kit (filters, gas top-up consumables)", 4, 250),
            ("labour", "AC technician labour (per unit, service & gas check)", 4, 180),
        ]:
            db.session.add(QuotationItem(quotation_id=q4.id, category=cat, description=desc, qty=qty, unit_price=price, line_total=qty*price))
        db.session.flush()
        q4.recalculate()
        job4 = Job(
            quotation_id=q4.id, status="verified", scheduled_date=date.today() - timedelta(days=12),
            supervisor_id=supervisor.id, technician_id=technician.id,
            vehicle="Van 01", equipment="Cleaning trolley, AC service kit",
            permits_ready=True, materials_ready=True, risk_assessment_done=True,
            percent_complete=100, checklist_complete=True,
            completion_report=(
                "This report confirms completion of deep cleaning and AC servicing for the "
                "4BR villa at Arabian Ranches, Villa 8. All 4 split units were serviced and "
                "gas levels checked; the full villa was deep cleaned ahead of tenant move-in.\n\n"
                "Work was carried out by our supervised technician team and inspected by the "
                "assigned supervisor prior to handover. No issues were identified.\n\n"
                "Standard workmanship warranty applies from the completion date. Contact our "
                "coordination team for any follow-up service."
            ),
            signed_by_name="Sara Al Mansoori",
            completed_at=datetime.utcnow() - timedelta(days=10),
        )
        db.session.add(job4)
        db.session.flush()
        inv4 = Invoice(job_id=job4.id, invoice_number="INV-2026-0001", subtotal=q4.subtotal, vat_amount=q4.vat_amount, total=q4.total, status="partial", issued_at=datetime.utcnow() - timedelta(days=9))
        db.session.add(inv4)
        db.session.flush()
        db.session.add(Payment(invoice_id=inv4.id, amount=round(q4.total * 0.5, 2), method="bank_transfer", note="50% on handover", paid_at=datetime.utcnow() - timedelta(days=8)))

        db.session.commit()
        print("Seed complete.")
        print("Demo logins: admin/admin123, coordinator/coord123, supervisor/super123, technician/tech123")
