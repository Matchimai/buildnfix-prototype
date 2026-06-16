import io
from app import create_app, db
from app.models import Inquiry, Quotation, Job, Invoice

app = create_app()
app.config["WTF_CSRF_ENABLED"] = False

results = []

def check(label, resp, expect=(200, 302)):
    ok = resp.status_code in expect
    results.append((ok, label, resp.status_code))
    if not ok:
        print(f"FAIL {label}: {resp.status_code}")
        print(resp.data[:1500])

with app.test_client() as client:
    with app.app_context():
        # login as coordinator
        r = client.post("/login", data={"username": "coordinator", "password": "coord123"})
        check("login coordinator", r)

        r = client.get("/")
        check("dashboard", r)

        r = client.get("/inquiries/")
        check("inquiries list", r)

        r = client.get("/inquiries/new")
        check("inquiries new form", r)

        # create new inquiry with a fake photo
        data = {
            "client_name": "Test Client",
            "client_phone": "+971500000099",
            "client_email": "test@example.com",
            "client_company": "Test Co",
            "source": "website",
            "scope_description": "Repaint office walls and fix a leaking pipe",
            "site_address": "JLT, Cluster X",
            "gps_lat": "25.0",
            "gps_lng": "55.1",
        }
        data["site_photos"] = (io.BytesIO(b"fakeimgdata"), "site.jpg")
        r = client.post("/inquiries/new", data=data, content_type="multipart/form-data", follow_redirects=True)
        check("create inquiry", r)

        inquiry = Inquiry.query.order_by(Inquiry.id.desc()).first()
        print("Created inquiry id:", inquiry.id)

        r = client.get(f"/inquiries/{inquiry.id}")
        check("view inquiry", r)

        r = client.get(f"/quotations/new/{inquiry.id}")
        check("new quotation form", r)

        r = client.post(f"/quotations/ai-draft/{inquiry.id}")
        check("ai draft endpoint", r)
        print("AI draft response:", r.get_json())

        # create quotation with items
        qdata = {
            "po_reference": "PO-123",
            "advance_required": "100",
            "ai_generated": "1",
            "category[]": ["material", "labour"],
            "description[]": ["Paint", "Labour"],
            "qty[]": ["2", "1"],
            "unit_price[]": ["50", "200"],
        }
        r = client.post(f"/quotations/new/{inquiry.id}", data=qdata, follow_redirects=True)
        check("create quotation", r)

        quotation = Quotation.query.order_by(Quotation.id.desc()).first()
        print("Created quotation id:", quotation.id, "total:", quotation.total)

        r = client.get(f"/quotations/{quotation.id}")
        check("view quotation", r)

        r = client.post(f"/quotations/{quotation.id}/send", follow_redirects=True)
        check("send quotation", r)

        r = client.post(f"/quotations/{quotation.id}/approve", follow_redirects=True)
        check("approve quotation", r)

        r = client.get(f"/jobs/new/{quotation.id}")
        check("new job form", r)

        from app.models import User
        sup = User.query.filter_by(username="supervisor").first()
        tech = User.query.filter_by(username="technician").first()

        jdata = {
            "scheduled_date": "2026-06-20",
            "supervisor_id": str(sup.id),
            "technician_id": str(tech.id),
            "vehicle": "Van 9",
            "equipment": "Toolbox",
            "permits_ready": "on",
            "materials_ready": "on",
            "risk_assessment_done": "on",
        }
        r = client.post(f"/jobs/new/{quotation.id}", data=jdata, follow_redirects=True)
        check("create job", r)

        job = Job.query.order_by(Job.id.desc()).first()
        print("Created job id:", job.id)

        r = client.get(f"/jobs/{job.id}")
        check("view job (coordinator)", r)

        # hand off to technician for execution steps
        client.get("/logout")
        r = client.post("/login", data={"username": "technician", "password": "tech123"})
        check("login technician", r)

        r = client.post(f"/jobs/{job.id}/start", follow_redirects=True)
        check("start job", r)

        r = client.post(f"/jobs/{job.id}/progress", data={"percent_complete": "60"}, follow_redirects=True)
        check("update progress", r)

        photo_data = {"stage": "during", "caption": "mid work", "photo": (io.BytesIO(b"fakeimg2"), "p1.jpg")}
        r = client.post(f"/jobs/{job.id}/photo", data=photo_data, content_type="multipart/form-data", follow_redirects=True)
        check("upload photo", r)

        r = client.post(f"/jobs/{job.id}/mark-complete", follow_redirects=True)
        check("mark complete", r)

        # supervisor verifies & signs off
        client.get("/logout")
        r = client.post("/login", data={"username": "supervisor", "password": "super123"})
        check("login supervisor", r)

        r = client.get(f"/jobs/{job.id}/verify")
        check("verify form get", r)

        r = client.post(f"/jobs/{job.id}/ai-report")
        check("ai report endpoint", r)
        print("AI report response keys:", r.get_json().keys() if r.status_code == 200 else r.data[:300])

        vdata = {
            "checklist_complete": "on",
            "completion_report": "All good, work completed to standard.",
            "signed_by_name": "Test Client",
            "signature_data": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
        }
        r = client.post(f"/jobs/{job.id}/verify", data=vdata, follow_redirects=True)
        check("verify submit", r)

        r = client.post(f"/invoices/generate/{job.id}", follow_redirects=True)
        check("generate invoice", r)

        invoice = Invoice.query.order_by(Invoice.id.desc()).first()
        print("Created invoice:", invoice.invoice_number, invoice.total)

        r = client.get(f"/invoices/{invoice.id}")
        check("view invoice", r)

        r = client.post(f"/invoices/{invoice.id}/pay", data={"amount": "100", "method": "cash", "note": "partial"}, follow_redirects=True)
        check("record payment", r)

        r = client.get("/invoices/outstanding")
        check("outstanding report", r)

        # technician dashboard view
        client.get("/logout")
        r = client.post("/login", data={"username": "technician", "password": "tech123"})
        check("login technician", r)
        r = client.get("/")
        check("technician dashboard", r)
        r = client.get("/jobs/")
        check("technician jobs list", r)

print("\n--- SUMMARY ---")
failed = [r for r in results if not r[0]]
for ok, label, code in results:
    print(("OK  " if ok else "FAIL"), label, code)
print(f"\n{len(results)-len(failed)}/{len(results)} passed")
