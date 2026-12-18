import sys
sys.path.insert(0, r"C:\PhishTrainer\PhishTrainer_Phase1")

from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from app import create_app
from app.db import get_db_connection

app = create_app()
app.config["WTF_CSRF_ENABLED"] = False

learner_email = "test.campaign.learner@gmail.com"
admin_email = "test.campaign.admin@gmail.com"

with app.app_context():
    conn = get_db_connection()
    c = conn.cursor(dictionary=True)
    c.execute("DELETE FROM campaigns WHERE campaign_name = 'Test Drill Campaign'")
    c.execute("DELETE FROM users WHERE email IN (%s, %s)", (learner_email, admin_email))
    conn.commit()

    pw_hash = generate_password_hash("StrongPass123")
    c.execute("INSERT INTO users (name, email, password_hash, role, account_status) VALUES (%s, %s, %s, 'user', 'active')", ("Drill Learner", learner_email, pw_hash))
    learner_id = c.lastrowid
    c.execute("INSERT INTO users (name, email, password_hash, role, account_status) VALUES (%s, %s, %s, 'admin', 'active')", ("Drill Admin", admin_email, pw_hash))
    admin_id = c.lastrowid

    # Get sample module
    c.execute("SELECT module_id FROM learning_modules WHERE slug = 'spotting-email-phishing-red-flags'")
    target_mod_id = c.fetchone()["module_id"]

    conn.commit()
    c.close()
    conn.close()

try:
    print("=== Test 1: Admin Campaign Creation & Participant Enrollment ===")
    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user_id"] = admin_id
            sess["user_name"] = "Drill Admin"
            sess["user_role"] = "admin"

        start_time = datetime.now().isoformat()[:16]
        deadline_time = (datetime.now() + timedelta(days=2)).isoformat()[:16]

        post_camp = client.post("/admin/campaigns/new", data={
            "campaign_name": "Test Drill Campaign",
            "module_id": target_mod_id,
            "description": "Mandatory email drill.",
            "start_at": start_time,
            "deadline_at": deadline_time,
            "campaign_status": "active",
            "enroll_all": "1",
            "notify_users": "1"
        }, follow_redirects=True)
        assert post_camp.status_code == 200
        assert b"Test Drill Campaign" in post_camp.data

        # Verify DB assignment
        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("SELECT campaign_id FROM campaigns WHERE campaign_name = 'Test Drill Campaign'")
            camp_row = c.fetchone()
            assert camp_row is not None
            camp_id = camp_row["campaign_id"]

            c.execute("SELECT assignment_status FROM campaign_assignments WHERE campaign_id = %s AND user_id = %s", (camp_id, learner_id))
            asgn = c.fetchone()
            assert asgn is not None and asgn["assignment_status"] == "assigned"
            c.close()
            conn.close()

        # Test reminder dispatch
        rem_resp = client.post("/admin/campaigns/send-reminders", follow_redirects=True)
        assert rem_resp.status_code == 200
        assert b"Dispatched deadline reminders" in rem_resp.data
    print("Admin campaign creation, enrollment & reminders verified!")

    print("\n=== Test 2: Learner Campaign View & Automatic Completion ===")
    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user_id"] = learner_id
            sess["user_name"] = "Drill Learner"
            sess["user_role"] = "user"

        # Learner campaigns view
        c_view = client.get("/my-campaigns")
        assert c_view.status_code == 200
        assert b"Test Drill Campaign" in c_view.data

        # Start campaign
        start_resp = client.get(f"/campaigns/{camp_id}/start", follow_redirects=False)
        assert start_resp.status_code == 302
        assert "spotting-email-phishing-red-flags" in start_resp.headers.get("Location")

        # Verify assignment transitioned to in_progress
        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("SELECT assignment_status FROM campaign_assignments WHERE campaign_id = %s AND user_id = %s", (camp_id, learner_id))
            assert c.fetchone()["assignment_status"] == "in_progress"
            c.close()
            conn.close()

        # Complete module via full video watch marks campaign assignment completed
        comp_resp = client.post(
            "/modules/spotting-email-phishing-red-flags/video-progress",
            json={"watched_seconds": 120, "duration_seconds": 120, "completed": True},
        )
        assert comp_resp.status_code == 200 and comp_resp.get_json()["video_completed"] is True

        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("SELECT assignment_status, completed_at FROM campaign_assignments WHERE campaign_id = %s AND user_id = %s", (camp_id, learner_id))
            asgn_comp = c.fetchone()
            assert asgn_comp["assignment_status"] == "completed" and asgn_comp["completed_at"] is not None
            c.close()
            conn.close()
    print("Learner campaign start & automated completion verified!")

finally:
    with app.app_context():
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("DELETE FROM campaigns WHERE campaign_name = 'Test Drill Campaign'")
        c.execute("DELETE FROM users WHERE email IN (%s, %s)", (learner_email, admin_email))
        conn.commit()
        c.close()
        conn.close()

print("\n>>> ALL PHASE 5 TESTS PASSED! <<<")
