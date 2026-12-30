import sys
sys.path.insert(0, r"C:\PhishTrainer\PhishTrainer_Phase1")

from werkzeug.security import generate_password_hash
from app import create_app
from app.db import get_db_connection
from app.utils.modules import (
    slugify,
    extract_youtube_embed_url,
    calculate_module_progress_percent,
    validate_module_input,
    format_learning_content,
)

app = create_app()
app.config["WTF_CSRF_ENABLED"] = False

print("=== Test 1: Module Helpers, YouTube Parser & XSS Escaping ===")
assert slugify("Phishing & QR Code Scams!") == "phishing-qr-code-scams"
assert extract_youtube_embed_url("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
assert extract_youtube_embed_url("https://youtu.be/dQw4w9WgXcQ") == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
assert extract_youtube_embed_url("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
assert extract_youtube_embed_url("javascript:alert(1)") is None
assert extract_youtube_embed_url("https://evil.example.com/watch?v=dQw4w9WgXcQ") is None

valid, errs, cleaned = validate_module_input({
    "title": "Ab",
    "fraud_category": "invalid_cat",
    "learning_content": "Too short",
    "youtube_url": "https://evil.com/video",
    "estimated_minutes": "9999",
})
assert not valid and len(errs) >= 4

escaped_html = str(format_learning_content("## Safe Title\n<script>alert(1)</script>\n- Point <one>"))
assert "<script>" not in escaped_html
assert "&lt;script&gt;alert(1)&lt;/script&gt;" in escaped_html
assert calculate_module_progress_percent(None) == 0
assert calculate_module_progress_percent({"progress_status": "in_progress", "video_watched_seconds": 90, "video_duration_seconds": 180}) == 50
assert calculate_module_progress_percent({"progress_status": "completed", "video_watched_seconds": 180, "video_duration_seconds": 180}) == 100
print("Module helper & XSS safety assertions passed!")

# Setup temporary learner and admin test accounts
learner_email = "test.learner.modules@gmail.com"
admin_email = "test.admin.modules@gmail.com"

with app.app_context():
    conn = get_db_connection()
    c = conn.cursor(dictionary=True)
    c.execute("DELETE FROM learning_modules WHERE slug LIKE 'test-admin-module%'")
    c.execute("DELETE FROM users WHERE email IN (%s, %s)", (learner_email, admin_email))
    conn.commit()

    pw_hash = generate_password_hash("StrongPass123")
    c.execute(
        "INSERT INTO users (name, email, password_hash, role, account_status) VALUES (%s, %s, %s, 'user', 'active')",
        ("Test Learner", learner_email, pw_hash),
    )
    learner_id = c.lastrowid

    c.execute(
        "INSERT INTO users (name, email, password_hash, role, account_status) VALUES (%s, %s, %s, 'admin', 'active')",
        ("Test Admin", admin_email, pw_hash),
    )
    admin_id = c.lastrowid
    conn.commit()
    c.close()
    conn.close()

try:
    print("\n=== Test 2: Public Catalog & Registered Visibility Gating ===")
    with app.test_client() as client:
        resp = client.get("/modules")
        assert resp.status_code == 200
        assert b"Spotting Email Phishing Red Flags" in resp.data
        # Registered-only module should be hidden from unauthenticated visitors
        assert b"Phone Call Vishing &amp; Authority Impersonation" not in resp.data

        # Category & search filtering
        resp_cat = client.get("/modules?category=banking_fraud")
        assert resp_cat.status_code == 200
        assert b"Banking, UPI &amp; Fake KYC Scam Defense" in resp_cat.data
        assert b"QR Code (Quishing) Scam Awareness" not in resp_cat.data

        # Direct hit on registered-only module redirects to login
        resp_locked = client.get("/modules/phone-call-vishing-impersonation", follow_redirects=False)
        assert resp_locked.status_code == 302
        assert "/login" in resp_locked.headers.get("Location", "")
    print("Public catalog & registered-only gating verified!")

    print("\n=== Test 3: Learner Progress Tracking & Dashboard ===")
    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user_id"] = learner_id
            sess["user_name"] = "Test Learner"
            sess["user_role"] = "user"

        # Authenticated catalog shows registered-only module too
        resp = client.get("/modules")
        assert resp.status_code == 200
        assert b"Phone Call Vishing &amp; Authority Impersonation" in resp.data

        # Viewing a module marks it in_progress automatically and shows bilingual video + starting poster
        resp = client.get("/modules/spotting-email-phishing-red-flags")
        assert resp.status_code == 200
        assert b"In Progress" in resp.data
        assert b"0%" in resp.data
        assert b"ytPosterImg" in resp.data
        assert b"langBtnEn" in resp.data
        assert b"langBtnHi" in resp.data
        assert b"ytCcBtn" in resp.data
        assert b'data-video-id="vK0Vc7wRVEg"' in resp.data
        assert b'data-video-id-hi="vK0Vc7wRVEg"' in resp.data

        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute(
                """
                SELECT mp.progress_status, mp.started_at, mp.completed_at
                FROM module_progress mp
                JOIN learning_modules lm ON lm.module_id = mp.module_id
                WHERE mp.user_id = %s AND lm.slug = 'spotting-email-phishing-red-flags'
                """,
                (learner_id,),
            )
            prog = c.fetchone()
            assert prog is not None and prog["progress_status"] == "in_progress"
            assert prog["started_at"] is not None and prog["completed_at"] is None
            c.close()
            conn.close()

        # Cannot mark module complete before watching full video
        resp_blocked = client.post(
            "/modules/spotting-email-phishing-red-flags/progress",
            data={"action": "complete"},
            follow_redirects=True,
        )
        assert resp_blocked.status_code == 200
        assert b"watch the full educational video" in resp_blocked.data

        # Premature video-progress completion (skipped) does NOT mark completed, but records %
        vp_skip = client.post(
            "/modules/spotting-email-phishing-red-flags/video-progress",
            json={"watched_seconds": 60, "duration_seconds": 120, "completed": True},
        )
        vp_skip_json = vp_skip.get_json()
        assert vp_skip.status_code == 200 and vp_skip_json["video_completed"] is False
        assert vp_skip_json["progress_percent"] == 50

        # Detail view and catalog show 50% in the In Progress tag
        resp_mid = client.get("/modules/spotting-email-phishing-red-flags")
        assert resp_mid.status_code == 200
        assert b"In Progress" in resp_mid.data and b"50%" in resp_mid.data

        resp_cat_mid = client.get("/modules")
        assert resp_cat_mid.status_code == 200
        assert b"50%" in resp_cat_mid.data

        # Full video watch marks video_completed and module completed (100%)
        vp_done = client.post(
            "/modules/spotting-email-phishing-red-flags/video-progress",
            json={"watched_seconds": 120, "duration_seconds": 120, "completed": True},
        )
        vp_done_json = vp_done.get_json()
        assert vp_done.status_code == 200 and vp_done_json["video_completed"] is True
        assert vp_done_json["progress_percent"] == 100

        resp = client.get("/modules/spotting-email-phishing-red-flags")
        assert resp.status_code == 200
        assert b"Completed" in resp.data

        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute(
                """
                SELECT mp.progress_status, mp.video_completed, mp.completed_at
                FROM module_progress mp
                JOIN learning_modules lm ON lm.module_id = mp.module_id
                WHERE mp.user_id = %s AND lm.slug = 'spotting-email-phishing-red-flags'
                """,
                (learner_id,),
            )
            prog = c.fetchone()
            assert prog["progress_status"] == "completed" and prog["video_completed"] == 1 and prog["completed_at"] is not None
            c.close()
            conn.close()

        # Reopen back to in_progress
        resp = client.post(
            "/modules/spotting-email-phishing-red-flags/progress",
            data={"action": "reopen"},
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert b"In Progress" in resp.data

        # User dashboard loads live stats
        dash = client.get("/dashboard")
        assert dash.status_code == 200
        assert b"Overall Learning Progress" in dash.data

        # Non-admin blocked from admin routes
        blocked = client.get("/admin/modules", follow_redirects=False)
        assert blocked.status_code == 302
        assert "/dashboard" in blocked.headers.get("Location", "")
    print("Learner progress tracking & RBAC verified!")

    print("\n=== Test 4: Admin Module CRUD, Status Transitions & Audit Logs ===")
    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user_id"] = admin_id
            sess["user_name"] = "Test Admin"
            sess["user_role"] = "admin"

        # Admin accessing learner catalog is redirected to admin management
        admin_cat_resp = client.get("/modules", follow_redirects=False)
        assert admin_cat_resp.status_code == 302
        assert "/admin/modules" in admin_cat_resp.headers.get("Location", "")

        # Admin dashboard & list
        assert client.get("/admin/dashboard").status_code == 200
        assert client.get("/admin/modules").status_code == 200

        # Create draft module
        resp = client.post(
            "/admin/modules/new",
            data={
                "title": "Test Admin Module One",
                "slug": "test-admin-module-one",
                "fraud_category": "social_media_fraud",
                "short_description": "Detect fake social media giveaways.",
                "learning_content": "## Overview\nVerify official badges before trusting giveaways.",
                "youtube_url": "https://youtu.be/dQw4w9WgXcQ",
                "estimated_minutes": "5",
                "visibility": "public",
                "status": "draft",
            },
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert b"Test Admin Module One" in resp.data

        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("SELECT * FROM learning_modules WHERE slug = 'test-admin-module-one'")
            created = c.fetchone()
            assert created is not None and created["status"] == "draft"
            mod_id = created["module_id"]
            c.close()
            conn.close()

        # Draft module is NOT visible to regular learners
        with app.test_client() as guest_client:
            r_guest = guest_client.get("/modules/test-admin-module-one", follow_redirects=False)
            assert r_guest.status_code == 302

        # Edit module
        resp = client.post(
            f"/admin/modules/{mod_id}/edit",
            data={
                "title": "Test Admin Module Updated",
                "slug": "test-admin-module-one",
                "fraud_category": "social_media_fraud",
                "short_description": "Updated description.",
                "learning_content": "## Updated Overview\nNever share recovery codes on social platforms.",
                "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                "estimated_minutes": "7",
                "visibility": "public",
                "status": "draft",
            },
            follow_redirects=True,
        )
        assert resp.status_code == 200
        assert b"Test Admin Module Updated" in resp.data

        # Publish module via status endpoint
        resp = client.post(
            f"/admin/modules/{mod_id}/status",
            data={"status": "published"},
            follow_redirects=True,
        )
        assert resp.status_code == 200

        # Now visible to guest with embedded video
        with app.test_client() as guest_client:
            r_guest = guest_client.get("/modules/test-admin-module-one")
            assert r_guest.status_code == 200
            assert b"https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ" in r_guest.data

        # Delete module
        resp = client.post(f"/admin/modules/{mod_id}/delete", follow_redirects=True)
        assert resp.status_code == 200

        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("SELECT * FROM learning_modules WHERE module_id = %s", (mod_id,))
            assert c.fetchone() is None
            c.execute(
                "SELECT action FROM audit_logs WHERE user_id = %s AND module_name = 'learning_modules' ORDER BY log_id ASC",
                (admin_id,),
            )
            actions = [row["action"] for row in c.fetchall()]
            assert actions == ["MODULE_CREATED", "MODULE_UPDATED", "MODULE_STATUS_CHANGED", "MODULE_DELETED"]
            c.close()
            conn.close()
    print("Admin CRUD, status transitions & audit logs verified!")

finally:
    with app.app_context():
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("DELETE FROM learning_modules WHERE slug LIKE 'test-admin-module%'")
        c.execute("DELETE FROM audit_logs WHERE user_id IN (%s, %s)", (learner_id, admin_id))
        c.execute("DELETE FROM users WHERE email IN (%s, %s)", (learner_email, admin_email))
        conn.commit()
        c.close()
        conn.close()

print("\n>>> ALL LEARNING MODULE TESTS PASSED! <<<")
