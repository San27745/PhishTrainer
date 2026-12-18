import sys
sys.path.insert(0, r"C:\PhishTrainer\PhishTrainer_Phase1")

from werkzeug.security import generate_password_hash
from app import create_app
from app.db import get_db_connection
from app.utils.analyzer import redact_sensitive_info, analyze_content

app = create_app()
app.config["WTF_CSRF_ENABLED"] = False

# 1. Test Redactor
raw = "Contact support at +1 415-555-2671 or pay to test@okaxis using card 4111-2222-3333-4444."
redacted = redact_sensitive_info(raw)
assert "[REDACTED_CARD_NUMBER]" in redacted
assert "[REDACTED_UPI_ID]" in redacted
assert "[REDACTED_PHONE]" in redacted
print("PII Redaction verified!")

# 2. Test Heuristics
cat, risk, conf, exp = analyze_content("url", "http://paypa1-update.xyz/login")
assert risk == "high"
assert "typosquatting" in exp.lower() or "top-level" in exp.lower()

cat2, risk2, conf2, exp2 = analyze_content("message_text", "Electricity will be disconnected at 9 PM tonight unless you pay via bit.ly/power-pay")
assert risk2 == "high"
assert cat2 == "sms_fraud"
assert "urgency" in exp2.lower()
print("Threat analysis heuristics verified!")

# Setup temporary user and admin
user_email = "test.analyzer.user@gmail.com"
admin_email = "test.analyzer.admin@gmail.com"

with app.app_context():
    conn = get_db_connection()
    c = conn.cursor(dictionary=True)
    c.execute("DELETE FROM users WHERE email IN (%s, %s)", (user_email, admin_email))
    conn.commit()

    pw_hash = generate_password_hash("StrongPass123")
    c.execute("INSERT INTO users (name, email, password_hash, role, account_status) VALUES (%s, %s, %s, 'user', 'active')", ("Analyzer User", user_email, pw_hash))
    user_id = c.lastrowid
    c.execute("INSERT INTO users (name, email, password_hash, role, account_status) VALUES (%s, %s, %s, 'admin', 'active')", ("Analyzer Admin", admin_email, pw_hash))
    admin_id = c.lastrowid
    conn.commit()
    c.close()
    conn.close()

try:
    print("\n=== Test 3: User Submission & Incident Reporting ===")
    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["user_name"] = "Analyzer User"
            sess["user_role"] = "user"

        resp = client.get("/analyzer")
        assert resp.status_code == 200
        assert b"Suspicious Message &amp; URL Analyzer" in resp.data

        post_resp = client.post("/analyzer", data={
            "submitted_type": "url",
            "content": "http://paypa1-update.xyz/login"
        }, follow_redirects=False)
        assert post_resp.status_code == 302
        redirect_url = post_resp.headers.get("Location")

        # View analysis
        res_view = client.get(redirect_url)
        assert res_view.status_code == 200
        assert b"HIGH" in res_view.data

        # Report incident from analysis
        analysis_id = int(redirect_url.split("/")[-1])
        rep_resp = client.post(f"/analyzer/{analysis_id}/report", data={
            "report_description": "Received in suspicious phishing email inbox."
        }, follow_redirects=True)
        assert rep_resp.status_code == 200
        assert b"Incident Reported" in rep_resp.data

        # Test direct standalone report submission
        direct_rep = client.post("/reports/new", data={
            "report_category": "phone_call_fraud",
            "report_description": "Fake police officer caller threatened arrest for courier parcel.",
            "suspicious_content": "Caller claimed from narcotics bureau, call immediately"
        }, follow_redirects=True)
        assert direct_rep.status_code == 200
        assert b"Incident report submitted successfully" in direct_rep.data

        # Check My Reports view
        my_reps = client.get("/my-reports")
        assert my_reps.status_code == 200
        assert b"Fake police officer" in my_reps.data
        assert b"Under Review" in my_reps.data

    print("\n=== Test 4: Admin Report Review & Status Update ===")
    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user_id"] = admin_id
            sess["user_name"] = "Analyzer Admin"
            sess["user_role"] = "admin"

        rep_list = client.get("/admin/reports")
        assert rep_list.status_code == 200
        assert b"User Incident Reports" in rep_list.data

        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("SELECT report_id FROM user_reports WHERE user_id = %s", (user_id,))
            rows = c.fetchall()
            rid = rows[0]["report_id"]
            c.close()
            conn.close()

        upd = client.post(f"/admin/reports/{rid}/update", data={
            "review_status": "reviewed",
            "admin_notes": "Confirmed malicious typosquatted domain. Added to blocklist."
        }, follow_redirects=True)
        assert upd.status_code == 200
        assert b"Reviewed" in upd.data
    print("Incident reporting and admin status management passed!")

finally:
    with app.app_context():
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("DELETE FROM users WHERE email IN (%s, %s)", (user_email, admin_email))
        conn.commit()
        c.close()
        conn.close()

print("\n>>> ALL PHASE 4 TESTS PASSED! <<<")
