import sys
sys.path.insert(0, r"C:\PhishTrainer\PhishTrainer_Phase1")

from app import create_app
from app.db import get_db_connection
from app.utils.validators import validate_registration_input

app = create_app()
app.config["WTF_CSRF_ENABLED"] = False

print("=== Test 1: Input & Email Domain Validator ===")
# 1.1: Missing name
valid, err, _ = validate_registration_input("", "test@example.com", "Pass1234", "Pass1234")
assert not valid and "Name" in err
print("Missing name caught:", err)

# 1.2: Bad email format
valid, err, _ = validate_registration_input("Alice", "not-an-email", "Pass1234", "Pass1234")
assert not valid and "email" in err.lower()
print("Bad email format caught:", err)

# 1.3: Password mismatch
valid, err, _ = validate_registration_input("Alice", "alice@gmail.com", "Pass1234", "Wrong1234")
assert not valid and "match" in err
print("Password mismatch caught:", err)

# 1.4: Compulsory minimum 6-character password rule
valid, err, _ = validate_registration_input("Alice", "alice@gmail.com", "12345", "12345")
assert not valid and "6 characters" in err
print("Short password (<6) caught:", err)

valid, err, _ = validate_registration_input("Alice", "alice.tester@gmail.com", "abc123", "abc123")
assert valid and err is None
print("6-character password accepted!")

# 1.5: Non-existent domain caught by deliverability check
valid, err, _ = validate_registration_input("Alice", "alice@nonexistentdomain1234xyz.com", "Pass1234", "Pass1234")
assert not valid and ("domain" in err.lower() or "fake" in err.lower())
print("Non-existent domain caught by validator:", err)

# 1.5b: Fake / disposable / short Gmail emails blocked
for fake_addr in [
    "se@gmail.com",
    "user@mailinator.com",
    "fake@gmail.com",
    "alice@gmial.com",
    "someone@example.com",
]:
    valid, err, _ = validate_registration_input("Alice", fake_addr, "Pass1234", "Pass1234")
    assert not valid, f"Expected fake email {fake_addr} to be rejected"
    print(f"Fake email '{fake_addr}' blocked: {err}")

# 1.6: Valid input
valid, err, norm_email = validate_registration_input("Alice Tester", "alice.tester@gmail.com", "SecurePass123", "SecurePass123")
assert valid and err is None
print("Valid input passed, normalized:", norm_email)

print("\n=== Test 2: Full Registration Integration ===")
test_email = "newstudent.phase2@gmail.com"

with app.app_context():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM users WHERE email = %s", (test_email,))
    conn.commit()
    c.close()
    conn.close()

with app.test_client() as client:
    resp = client.get("/register")
    assert resp.status_code == 200
    assert b"toggle-password" in resp.data
    assert b"emailLiveFeedback" in resp.data

    # Live API check rejects fake emails and accepts real deliverable email
    api_fake = client.post("/api/check-email", json={"email": "se@gmail.com"})
    assert api_fake.status_code == 200 and api_fake.get_json()["valid"] is False
    api_disp = client.post("/api/check-email", json={"email": "person@yopmail.com"})
    assert api_disp.status_code == 200 and api_disp.get_json()["valid"] is False
    api_real = client.post("/api/check-email", json={"email": test_email})
    assert api_real.status_code == 200 and api_real.get_json()["valid"] is True

    resp = client.post("/register", data={
        "name": "New Student",
        "email": test_email,
        "password": "StrongPassword1",
        "confirm_password": "StrongPassword1"
    }, follow_redirects=False)

    print("Register POST status:", resp.status_code, "location:", resp.headers.get("Location"))
    assert resp.status_code == 302
    assert "/login" in resp.headers.get("Location")

with app.app_context():
    conn = get_db_connection()
    c = conn.cursor(dictionary=True)
    c.execute("SELECT * FROM users WHERE email = %s", (test_email,))
    user = c.fetchone()
    assert user is not None
    print("User created successfully in database:")
    print("  user_id:", user["user_id"])
    print("  name:", user["name"])
    print("  role:", user["role"])
    print("  status:", user["account_status"])
    print("  email_verified_at:", user["email_verified_at"])

    # Strict requirement verification:
    assert user["role"] == "user", "Role must be user"
    assert user["account_status"] == "active", "Account status must be active"
    assert user["email_verified_at"] is None, "email_verified_at must be NULL"
    assert user["password_hash"] != "StrongPassword1"
    assert user["password_hash"].startswith("scrypt:") or user["password_hash"].startswith("pbkdf2:")

    # Check preferences
    c.execute("SELECT * FROM user_email_preferences WHERE user_id = %s", (user["user_id"],))
    pref = c.fetchone()
    assert pref is not None
    assert pref["unsubscribe_token"] is not None
    token = pref["unsubscribe_token"]
    print("Preferences created with token:", token[:12] + "...")

    c.close()
    conn.close()

print("\n=== Test 3: Duplicate Registration Rejection (Inline in Form) ===")
with app.test_client() as client:
    resp = client.post("/register", data={
        "name": "Duplicate Person",
        "email": test_email,
        "password": "StrongPassword1",
        "confirm_password": "StrongPassword1"
    }, follow_redirects=False)
    assert resp.status_code == 200
    assert b"already registered" in resp.data
    assert b"emailLiveFeedback" in resp.data
    print("Duplicate email caught and displayed inline in register form!")

print("\n=== Test 4: Login Verification (Specific Email vs Password Errors) ===")
with app.test_client() as client:
    login_page = client.get("/login")
    assert login_page.status_code == 200 and b"toggle-password" in login_page.data
    assert b"auth.js" in login_page.data

    # 4.1 Non-existent email gives specific email error inside form (not top flash)
    resp_email = client.post("/login", data={"email": "nobody.missing@gmail.com", "password": "SomePassword1"}, follow_redirects=False)
    assert resp_email.status_code == 200
    assert b"Email not found" in resp_email.data
    assert b"Invalid email or password" not in resp_email.data
    assert b"alert-dismissible" not in resp_email.data
    print("Unknown email gave specific inline email error!")

    # 4.2 Existing email + wrong password gives specific password error inside form (not top flash)
    resp = client.post("/login", data={"email": test_email, "password": "WrongPassword123"}, follow_redirects=False)
    assert resp.status_code == 200
    assert b"Incorrect password" in resp.data
    assert b"Invalid email or password" not in resp.data
    assert b"alert-dismissible" not in resp.data
    print("Wrong password gave specific inline password error!")

    # 4.3 Valid login
    resp = client.post("/login", data={"email": test_email, "password": "StrongPassword1"}, follow_redirects=False)
    print("Login POST status:", resp.status_code, "location:", resp.headers.get("Location"))
    assert resp.status_code == 302 and "/dashboard" in resp.headers.get("Location")

print("\n=== Test 5: Email Notification Preferences & Unsubscribe ===")
with app.test_client() as client:
    with client.session_transaction() as sess:
        sess["user_id"] = user["user_id"]
        sess["user_name"] = user["name"]
        sess["user_role"] = "user"

    # Load preferences & verify real email (no hardcoded fallback) and language/password settings
    resp = client.get("/settings/notifications")
    assert resp.status_code == 200
    assert b"Learning Language" in resp.data
    assert test_email.encode() in resp.data
    assert b"sanika@example.com" not in resp.data
    print("Settings view loads real email, language selector, and password security.")

    # Update preferences including Hindi language
    resp = client.post("/settings/notifications", data={
        "action_type": "email_preferences",
        "preferred_language": "hi",
        "module_reminders": "1",
        "campaign_notifications": "1"
    }, follow_redirects=True)
    assert resp.status_code == 200

    # Test password change from Settings (compulsory min 6 chars)
    bad_pw = client.post("/settings/notifications", data={
        "action_type": "change_password",
        "current_password": "StrongPassword1",
        "new_password": "123",
        "confirm_new_password": "123",
    }, follow_redirects=False)
    assert bad_pw.status_code == 200 and b"at least 6 characters" in bad_pw.data

    good_pw = client.post("/settings/notifications", data={
        "action_type": "change_password",
        "current_password": "StrongPassword1",
        "new_password": "NewPass123",
        "confirm_new_password": "NewPass123",
    }, follow_redirects=True)
    assert good_pw.status_code == 200 and b"password has been updated" in good_pw.data

    # Test Notifications Center & mark all read
    notif_resp = client.get("/notifications")
    assert notif_resp.status_code == 200
    assert b"Notification Center" in notif_resp.data
    mark_resp = client.post("/notifications/mark-all-read", follow_redirects=True)
    assert mark_resp.status_code == 200

    # Test Forgot Password inline unknown email & Reset Password token flow
    fp_missing = client.post("/forgot-password", data={"email": "missing.user@gmail.com"}, follow_redirects=False)
    assert fp_missing.status_code == 200 and b"No account found" in fp_missing.data

    with app.app_context():
        conn = get_db_connection()
        c = conn.cursor()
        c.execute(
            "INSERT INTO password_resets (user_id, token, expires_at) VALUES (%s, %s, DATE_ADD(NOW(), INTERVAL 30 MINUTE))",
            (user["user_id"], "test-reset-token-123"),
        )
        conn.commit()
        c.close()
        conn.close()

    rp_page = client.get("/reset-password/test-reset-token-123")
    assert rp_page.status_code == 200 and b"Set New Password" in rp_page.data
    rp_post = client.post("/reset-password/test-reset-token-123", data={
        "password": "ResetPass9",
        "confirm_password": "ResetPass9",
    }, follow_redirects=True)
    assert rp_post.status_code == 200 and b"password has been reset successfully" in rp_post.data

with app.app_context():
    conn = get_db_connection()
    c = conn.cursor(dictionary=True)
    c.execute("SELECT * FROM user_email_preferences WHERE user_id = %s", (user["user_id"],))
    updated_pref = c.fetchone()
    assert updated_pref["module_reminders"] == 1
    assert updated_pref["recommendations"] == 0
    assert updated_pref["preferred_language"] == "hi"
    print("Updated preferences & Hindi language in database verified.")
    c.close()
    conn.close()

# Test direct 1-click unsubscribe via token without login
with app.test_client() as client:
    resp = client.get(f"/unsubscribe/{token}")
    assert resp.status_code == 200
    assert b"Unsubscribe Preferences" in resp.data

    resp = client.post(f"/unsubscribe/{token}", follow_redirects=True)
    assert resp.status_code == 200
    assert b"Unsubscribed Successfully" in resp.data
    print("Direct 1-click unsubscribe flow succeeded!")

# Clean up after test
with app.app_context():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM users WHERE email = %s", (test_email,))
    conn.commit()
    c.close()
    conn.close()

print("\n>>> ALL PHASE 2 TESTS PASSED! <<<")
