"""
Idempotent seed script to populate realistic demo users, campaigns, quiz attempts,
module progress, threat analyses, incident reports, notifications, experiences,
and audit logs for project evaluation.

Usage:
    python seed_demo_data.py
"""
import secrets
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db_connection
from app.utils.analyzer import redact_sensitive_info, analyze_content


DEMO_USERS = [
    {
        "name": "Prathmesh Deshmane",
        "email": "prathmesh.deshmane@phishtrainer.in",
        "password": "Prathmesh@123",
    },
    {
        "name": "Ashwini Gund",
        "email": "ashwinee1031@gmail.com",
        "password": "Ashwini@123",
    },
    {
        "name": "Tanishka Mandhare",
        "email": "tanishka.mandhare@phishtrainer.in",
        "password": "Tanishka@123",
    },
    {
        "name": "Mahesh Shelke",
        "email": "mahesh.shelke@phishtrainer.in",
        "password": "Mahesh@123",
    },
    {
        "name": "Vedant Kamble",
        "email": "vedant.kamble@phishtrainer.in",
        "password": "Vedant@123",
    },
    {
        "name": "Swarali Gadhave",
        "email": "swarali.gadhave@phishtrainer.in",
        "password": "Swarali@123",
    },
]

DEMO_CAMPAIGNS = [
    {
        "campaign_name": "SMS Smishing & Fake Utility Alert Drill",
        "module_slug": "sms-smishing-fake-alerts",
        "description": "Simulation focused on electricity bill disconnection texts, shortened URLs, and fake reward SMS traps.",
        "start_offset_days": -5,
        "deadline_offset_days": 9,
        "campaign_status": "active",
    },
    {
        "campaign_name": "QR Code (Quishing) Campus Safety Drive",
        "module_slug": "qr-code-quishing-scam-awareness",
        "description": "Awareness drive on tampered payment QR stickers, marketplace refund scams, and QR-embedded phishing links.",
        "start_offset_days": -3,
        "deadline_offset_days": 11,
        "campaign_status": "active",
    },
    {
        "campaign_name": "Courier & Delivery Phishing Awareness Sprint",
        "module_slug": "delivery-courier-tracking-scams",
        "description": "Completed sprint covering fake parcel tracking links, customs fee demands, and address-update SMS lures.",
        "start_offset_days": -25,
        "deadline_offset_days": -4,
        "campaign_status": "completed",
    },
    {
        "campaign_name": "Phone Call Vishing & Digital Arrest Defense",
        "module_slug": "phone-call-vishing-impersonation",
        "description": "Training on authority impersonation calls, fake CBI/police digital arrest threats, and OTP protection.",
        "start_offset_days": -2,
        "deadline_offset_days": 14,
        "campaign_status": "active",
    },
]

# Per-user activity profiles keyed by email
USER_PROFILES = {
    "prathmesh.deshmane@phishtrainer.in": {
        "completed_slugs": [
            "spotting-email-phishing-red-flags",
            "banking-upi-kyc-fraud-defense",
            "sms-smishing-fake-alerts",
            "delivery-courier-tracking-scams",
            "social-media-account-takeover",
        ],
        "in_progress_slugs": [
            "qr-code-quishing-scam-awareness",
            "spear-phishing-and-bec-defense",
        ],
        "quizzes": [
            ("spotting-email-phishing-red-flags", 5, 10),
            ("banking-upi-kyc-fraud-defense", 5, 8),
            ("sms-smishing-fake-alerts", 4, 4),
            ("delivery-courier-tracking-scams", 5, 14),
            ("social-media-account-takeover", 4, 6),
        ],
        "analyses": [
            (
                "email_text",
                "Urgent: Unauthorized login detected on your account. Verify your credentials within 24 hours at http://paypa1-security.xyz/verify or your account will be suspended today.",
                "Spoofed login alert email pretending to be PayPal asking for immediate credential verification.",
                "reviewed",
                "Confirmed typosquatting phishing domain (paypa1-security.xyz); blocked indicator added.",
            ),
            (
                "url",
                "https://sbi-kyc.click/update-pan-details",
                "Suspicious banking KYC update link received via WhatsApp forward.",
                "closed",
                "Verified malicious banking credential harvester. Reported to takedown feed.",
            ),
        ],
        "experience": (
            "spotting-email-phishing-red-flags",
            "Received a lookalike invoice email with an HTML attachment pretending to be from a vendor; hovering showed an external .xyz domain.",
            "approved",
        ),
    },
    "ashwinee1031@gmail.com": {
        "completed_slugs": [
            "spotting-email-phishing-red-flags",
            "banking-upi-kyc-fraud-defense",
            "qr-code-quishing-scam-awareness",
            "delivery-courier-tracking-scams",
        ],
        "in_progress_slugs": [
            "sms-smishing-fake-alerts",
            "phone-call-vishing-impersonation",
        ],
        "quizzes": [
            ("spotting-email-phishing-red-flags", 4, 9),
            ("banking-upi-kyc-fraud-defense", 5, 7),
            ("qr-code-quishing-scam-awareness", 4, 2),
            ("delivery-courier-tracking-scams", 3, 12),
        ],
        "analyses": [
            (
                "message_text",
                "Dear customer, your bank account KYC is pending. Download AnyDesk quick support and share UPI PIN to avoid freeze. Call 9876543210.",
                "Fake bank KYC SMS asking user to install AnyDesk and share UPI PIN.",
                "reviewed",
                "Classic remote-access banking fraud pattern; PII redacted and logged.",
            ),
            (
                "message_text",
                "Buyer asked me to scan this payment QR to receive refund of Rs. 2500 on OLX marketplace.",
                "OLX buyer insisted on scanning a QR code to receive money.",
                "pending",
                None,
            ),
        ],
        "experience": (
            "banking-upi-kyc-fraud-defense",
            "A caller claiming to be from bank KYC team asked me to install QuickSupport. I disconnected immediately and called the official helpline.",
            "approved",
        ),
    },
    "tanishka.mandhare@phishtrainer.in": {
        "completed_slugs": [
            "spotting-email-phishing-red-flags",
            "sms-smishing-fake-alerts",
            "delivery-courier-tracking-scams",
        ],
        "in_progress_slugs": [
            "banking-upi-kyc-fraud-defense",
            "qr-code-quishing-scam-awareness",
            "fake-job-offers-work-from-home-scams",
        ],
        "quizzes": [
            ("spotting-email-phishing-red-flags", 4, 7),
            ("sms-smishing-fake-alerts", 3, 4),
            ("delivery-courier-tracking-scams", 4, 15),
        ],
        "analyses": [
            (
                "message_text",
                "ALERT: Your electricity disconnected tonight at 9 PM due to bill unpaid. Pay immediately via https://bit.ly/power-bill-99 or call 9823011223.",
                "Electricity disconnection smishing SMS with bit.ly shortener received on personal phone.",
                "reviewed",
                "Confirmed utility smishing campaign using shortened URL.",
            ),
            (
                "url",
                "http://amaz0n-prize-claim.top/gift/win",
                "Fake Amazon spin-the-wheel prize link shared in group chat.",
                "pending",
                None,
            ),
        ],
        "experience": (
            "sms-smishing-fake-alerts",
            "Got a text saying power would be cut at 9 PM tonight via a bit.ly link. Checked our official MSEB app and bill was already paid.",
            "approved",
        ),
    },
    "mahesh.shelke@phishtrainer.in": {
        "completed_slugs": [
            "banking-upi-kyc-fraud-defense",
            "delivery-courier-tracking-scams",
        ],
        "in_progress_slugs": [
            "spotting-email-phishing-red-flags",
            "phone-call-vishing-impersonation",
        ],
        "quizzes": [
            ("banking-upi-kyc-fraud-defense", 2, 11),
            ("banking-upi-kyc-fraud-defense", 4, 6),
            ("delivery-courier-tracking-scams", 4, 13),
        ],
        "analyses": [
            (
                "message_text",
                "Your held parcel cannot be delivered due to incomplete address. Pay customs duty Rs 49 via https://courier-track.icu/reschedule within 24 hours.",
                "Courier SMS asking for Rs 49 customs fee on a parcel I never ordered.",
                "closed",
                "Matched known delivery phishing template; user warned not to enter card details.",
            ),
            (
                "email_text",
                "CEO request: Need urgent wire transfer for vendor payroll update today. Reply confidentially before 4 PM.",
                "Suspicious email impersonating senior management asking for urgent wire transfer.",
                "pending",
                None,
            ),
        ],
        "experience": (
            "delivery-courier-tracking-scams",
            "Received a courier SMS demanding Rs. 49 for address verification on an unknown parcel. Ignored and reported it here.",
            "approved",
        ),
    },
    "vedant.kamble@phishtrainer.in": {
        "completed_slugs": [
            "spotting-email-phishing-red-flags",
        ],
        "in_progress_slugs": [
            "banking-upi-kyc-fraud-defense",
            "sms-smishing-fake-alerts",
        ],
        "quizzes": [
            ("spotting-email-phishing-red-flags", 3, 5),
            ("banking-upi-kyc-fraud-defense", 2, 2),
        ],
        "analyses": [
            (
                "message_text",
                "Instagram copyright account violation detected! Submit recovery code and login immediately at http://ig-appeal-support.work/verify",
                "Instagram DM claiming copyright violation with appeal link.",
                "pending",
                None,
            ),
            (
                "message_text",
                "Caller claimed to be CBI officer threatening digital arrest over a customs parcel drugs case and asked me to call immediately.",
                "Threatening automated phone call claiming digital arrest warrant.",
                "reviewed",
                "Escalated as high-risk vishing/digital arrest scam; awareness guidance shared.",
            ),
        ],
        "experience": (
            "phone-call-vishing-impersonation",
            "Someone called pretending to be from customs about a parcel with illegal items and demanded a video call. Hung up after recognizing the digital arrest script.",
            "pending",
        ),
    },
    "swarali.gadhave@phishtrainer.in": {
        "completed_slugs": [
            "spotting-email-phishing-red-flags",
            "qr-code-quishing-scam-awareness",
            "phone-call-vishing-impersonation",
        ],
        "in_progress_slugs": [
            "banking-upi-kyc-fraud-defense",
            "social-media-account-takeover",
        ],
        "quizzes": [
            ("spotting-email-phishing-red-flags", 5, 8),
            ("qr-code-quishing-scam-awareness", 5, 3),
            ("phone-call-vishing-impersonation", 4, 1),
        ],
        "analyses": [
            (
                "url",
                "https://hdfc-secure.buzz/netbanking-login-verify",
                "Fake HDFC netbanking link received from an unknown email sender.",
                "reviewed",
                "Typosquatting banking domain flagged as high risk.",
            ),
            (
                "email_text",
                "Hi Swarali, your weekly cybersecurity digest from PhishTrainer is ready. Keep practicing safe browsing habits.",
                "Routine newsletter check to verify analyzer low-risk baseline.",
                "closed",
                "Verified benign informational email.",
            ),
        ],
        "experience": (
            "qr-code-quishing-scam-awareness",
            "Noticed a suspicious sticker pasted over a cafe payment QR standee and alerted the cashier before scanning.",
            "approved",
        ),
    },
}


def seed_all():
    app = create_app()
    with app.app_context():
        conn = get_db_connection()
        cur = conn.cursor(dictionary=True)

        now = datetime.now()
        summary = {
            "users_created": 0,
            "users_updated": 0,
            "campaigns_created": 0,
            "assignments_added": 0,
            "progress_upserted": 0,
            "quiz_attempts_added": 0,
            "analyses_added": 0,
            "reports_added": 0,
            "notifications_added": 0,
            "experiences_added": 0,
            "audit_logs_added": 0,
        }

        try:
            # 1. Fetch admin creator id
            cur.execute(
                "SELECT user_id FROM users WHERE role = 'admin' AND account_status = 'active' ORDER BY user_id ASC LIMIT 1"
            )
            admin_row = cur.fetchone()
            admin_id = admin_row["user_id"] if admin_row else None

            # 2. Fetch modules mapped by slug
            cur.execute("SELECT module_id, title, slug FROM learning_modules WHERE status = 'published'")
            modules_by_slug = {row["slug"]: row for row in cur.fetchall()}

            # 3. Upsert demo users and email preferences
            user_ids_by_email = {}
            for u in DEMO_USERS:
                email = u["email"].strip().lower()
                pw_hash = generate_password_hash(u["password"])
                cur.execute("SELECT user_id FROM users WHERE email = %s", (email,))
                existing = cur.fetchone()
                if existing:
                    uid = existing["user_id"]
                    cur.execute(
                        "UPDATE users SET name = %s, password_hash = %s, role = 'user', account_status = 'active' WHERE user_id = %s",
                        (u["name"], pw_hash, uid),
                    )
                    summary["users_updated"] += 1
                else:
                    cur.execute(
                        """
                        INSERT INTO users (name, email, password_hash, role, account_status, email_verified_at)
                        VALUES (%s, %s, %s, 'user', 'active', NULL)
                        """,
                        (u["name"], email, pw_hash),
                    )
                    uid = cur.lastrowid
                    summary["users_created"] += 1

                user_ids_by_email[email] = uid

                # Ensure user_email_preferences exists
                cur.execute("SELECT preference_id FROM user_email_preferences WHERE user_id = %s", (uid,))
                if not cur.fetchone():
                    cur.execute(
                        """
                        INSERT INTO user_email_preferences
                        (user_id, unsubscribe_token, module_reminders, campaign_notifications, recommendations, new_module_announcements, preferred_language)
                        VALUES (%s, %s, 1, 1, 1, 1, 'en')
                        """,
                        (uid, secrets.token_urlsafe(32)),
                    )

            # 4. Seed additional realistic campaigns
            for camp in DEMO_CAMPAIGNS:
                mod = modules_by_slug.get(camp["module_slug"])
                if not mod:
                    continue
                cur.execute("SELECT campaign_id FROM campaigns WHERE campaign_name = %s", (camp["campaign_name"],))
                if not cur.fetchone():
                    start_at = now + timedelta(days=camp["start_offset_days"])
                    deadline_at = now + timedelta(days=camp["deadline_offset_days"])
                    cur.execute(
                        """
                        INSERT INTO campaigns
                        (campaign_name, description, module_id, start_at, deadline_at, campaign_status, created_by)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            camp["campaign_name"],
                            camp["description"],
                            mod["module_id"],
                            start_at,
                            deadline_at,
                            camp["campaign_status"],
                            admin_id,
                        ),
                    )
                    summary["campaigns_created"] += 1

            # Load all campaigns with their module slugs
            cur.execute(
                """
                SELECT c.campaign_id, c.campaign_name, c.module_id, c.deadline_at, c.campaign_status, lm.slug AS module_slug
                FROM campaigns c
                JOIN learning_modules lm ON lm.module_id = c.module_id
                """
            )
            all_campaigns = cur.fetchall()

            # 5. Populate per-user progress, quiz attempts, campaign assignments, analyses, reports, notifications, experiences
            for email, profile in USER_PROFILES.items():
                uid = user_ids_by_email[email]
                completed_set = set(profile["completed_slugs"])
                in_progress_set = set(profile["in_progress_slugs"])

                # 5a. Module progress
                for slug in completed_set:
                    mod = modules_by_slug.get(slug)
                    if not mod:
                        continue
                    cur.execute(
                        "SELECT progress_id FROM module_progress WHERE user_id = %s AND module_id = %s",
                        (uid, mod["module_id"]),
                    )
                    if not cur.fetchone():
                        started = now - timedelta(days=10, hours=2)
                        completed = now - timedelta(days=3, hours=1)
                        cur.execute(
                            """
                            INSERT INTO module_progress
                            (user_id, module_id, progress_status, video_completed, video_watched_seconds, video_duration_seconds, started_at, completed_at, last_accessed_at)
                            VALUES (%s, %s, 'completed', 1, 240, 240, %s, %s, %s)
                            """,
                            (uid, mod["module_id"], started, completed, completed),
                        )
                        summary["progress_upserted"] += 1

                for slug in in_progress_set:
                    mod = modules_by_slug.get(slug)
                    if not mod:
                        continue
                    cur.execute(
                        "SELECT progress_id FROM module_progress WHERE user_id = %s AND module_id = %s",
                        (uid, mod["module_id"]),
                    )
                    if not cur.fetchone():
                        started = now - timedelta(days=2, hours=4)
                        cur.execute(
                            """
                            INSERT INTO module_progress
                            (user_id, module_id, progress_status, video_completed, video_watched_seconds, video_duration_seconds, started_at, completed_at, last_accessed_at)
                            VALUES (%s, %s, 'in_progress', 0, 125, 240, %s, NULL, %s)
                            """,
                            (uid, mod["module_id"], started, now - timedelta(hours=6)),
                        )
                        summary["progress_upserted"] += 1

                # 5b. Quiz attempts (only insert if this user has no attempts for that module yet)
                for slug, correct_cnt, days_ago in profile["quizzes"]:
                    mod = modules_by_slug.get(slug)
                    if not mod:
                        continue
                    cur.execute(
                        "SELECT COUNT(*) AS cnt FROM quiz_questions WHERE module_id = %s",
                        (mod["module_id"],),
                    )
                    total_q = int((cur.fetchone() or {}).get("cnt") or 5)
                    correct_clamped = min(correct_cnt, total_q)
                    score_pct = round((correct_clamped / total_q) * 100, 2)

                    cur.execute(
                        """
                        SELECT attempt_id FROM quiz_attempts
                        WHERE user_id = %s AND module_id = %s AND correct_answers = %s
                        """,
                        (uid, mod["module_id"], correct_clamped),
                    )
                    if not cur.fetchone():
                        attempted_at = now - timedelta(days=days_ago)
                        cur.execute(
                            """
                            INSERT INTO quiz_attempts (user_id, module_id, score, total_questions, correct_answers, attempted_at)
                            VALUES (%s, %s, %s, %s, %s, %s)
                            """,
                            (uid, mod["module_id"], score_pct, total_q, correct_clamped, attempted_at),
                        )
                        summary["quiz_attempts_added"] += 1

                # 5c. Campaign assignments for all campaigns
                for camp in all_campaigns:
                    cur.execute(
                        "SELECT assignment_id FROM campaign_assignments WHERE campaign_id = %s AND user_id = %s",
                        (camp["campaign_id"], uid),
                    )
                    if cur.fetchone():
                        continue

                    mslug = camp["module_slug"]
                    if mslug in completed_set:
                        a_status = "completed"
                        comp_at = now - timedelta(days=2)
                    elif mslug in in_progress_set:
                        a_status = "in_progress"
                        comp_at = None
                    elif camp["deadline_at"] < now:
                        a_status = "overdue"
                        comp_at = None
                    else:
                        a_status = "assigned"
                        comp_at = None

                    cur.execute(
                        """
                        INSERT INTO campaign_assignments (campaign_id, user_id, assignment_status, assigned_at, completed_at)
                        VALUES (%s, %s, %s, %s, %s)
                        """,
                        (camp["campaign_id"], uid, a_status, now - timedelta(days=6), comp_at),
                    )
                    summary["assignments_added"] += 1

                    # Add campaign notification
                    cur.execute(
                        """
                        INSERT INTO notifications (user_id, notification_type, subject, message, is_read, sent_at, delivery_status)
                        VALUES (%s, 'campaign_assigned', %s, %s, %s, %s, 'sent')
                        """,
                        (
                            uid,
                            f"Campaign Enrolled: {camp['campaign_name']}",
                            f"You have been enrolled in '{camp['campaign_name']}'. Complete the training module and pass the quiz before the deadline.",
                            1 if a_status == "completed" else 0,
                            now - timedelta(days=5),
                        ),
                    )
                    summary["notifications_added"] += 1

                # 5d. Content analyses + User Reports
                for sub_type, raw_text, report_desc, rev_status, admin_notes in profile["analyses"]:
                    redacted = redact_sensitive_info(raw_text)
                    pred_cat, risk_lvl, conf, expl = analyze_content(sub_type, raw_text)

                    cur.execute(
                        "SELECT analysis_id FROM content_analyses WHERE user_id = %s AND submitted_content_redacted = %s",
                        (uid, redacted),
                    )
                    existing_an = cur.fetchone()
                    if existing_an:
                        analysis_id = existing_an["analysis_id"]
                    else:
                        cur.execute(
                            """
                            INSERT INTO content_analyses
                            (user_id, submitted_type, submitted_content_redacted, predicted_category, risk_level, confidence, explanation, provider_name, analysis_status)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, 'PhishTrainer-Heuristics-Engine', 'completed')
                            """,
                            (uid, sub_type, redacted, pred_cat, risk_lvl, conf, expl),
                        )
                        analysis_id = cur.lastrowid
                        summary["analyses_added"] += 1

                    cur.execute(
                        "SELECT report_id FROM user_reports WHERE user_id = %s AND analysis_id = %s",
                        (uid, analysis_id),
                    )
                    if not cur.fetchone():
                        cur.execute(
                            """
                            INSERT INTO user_reports (user_id, analysis_id, report_category, report_description, review_status, admin_notes)
                            VALUES (%s, %s, %s, %s, %s, %s)
                            """,
                            (uid, analysis_id, pred_cat, report_desc, rev_status, admin_notes),
                        )
                        summary["reports_added"] += 1

                # 5e. Completion notification if not yet present
                cur.execute(
                    "SELECT notification_id FROM notifications WHERE user_id = %s AND notification_type = 'completion'",
                    (uid,),
                )
                if not cur.fetchone():
                    cur.execute(
                        """
                        INSERT INTO notifications (user_id, notification_type, subject, message, is_read, sent_at, delivery_status)
                        VALUES (%s, 'completion', %s, %s, 0, %s, 'sent')
                        """,
                        (
                            uid,
                            "Training Milestone Unlocked",
                            "Great progress! Keep completing assigned awareness modules and reporting suspicious messages.",
                            now - timedelta(days=1),
                        ),
                    )
                    summary["notifications_added"] += 1

                # 5f. User experience
                exp_slug, exp_text, mod_status = profile["experience"]
                mod = modules_by_slug.get(exp_slug)
                if mod:
                    cur.execute(
                        "SELECT experience_id FROM user_experiences WHERE user_id = %s AND module_id = %s",
                        (uid, mod["module_id"]),
                    )
                    if not cur.fetchone():
                        cur.execute(
                            """
                            INSERT INTO user_experiences (user_id, module_id, experience_text, moderation_status)
                            VALUES (%s, %s, %s, %s)
                            """,
                            (uid, mod["module_id"], exp_text, mod_status),
                        )
                        summary["experiences_added"] += 1

            # 6. Add realistic audit logs if none exist for demo seeding
            demo_logs = [
                (admin_id, "CAMPAIGN_CREATED", "campaigns", "Launched SMS Smishing & Fake Utility Alert Drill for active learners"),
                (admin_id, "CAMPAIGN_CREATED", "campaigns", "Launched QR Code (Quishing) Campus Safety Drive"),
                (admin_id, "REPORT_REVIEWED", "user_reports", "Reviewed spoofed PayPal phishing URL submitted by Prathmesh Deshmane"),
                (admin_id, "REPORT_REVIEWED", "user_reports", "Reviewed fake bank KYC AnyDesk report submitted by Ashwini Gund"),
                (admin_id, "REPORT_REVIEWED", "user_reports", "Closed courier customs phishing incident reported by Mahesh Shelke"),
            ]
            for actor_id, action, mod_name, desc in demo_logs:
                cur.execute(
                    "SELECT log_id FROM audit_logs WHERE action = %s AND description = %s",
                    (action, desc),
                )
                if not cur.fetchone():
                    cur.execute(
                        """
                        INSERT INTO audit_logs (user_id, action, module_name, description)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (actor_id, action, mod_name, desc),
                    )
                    summary["audit_logs_added"] += 1

            conn.commit()
            print("Demo data seeding complete:")
            for k, v in summary.items():
                print(f"  {k}: {v}")
        finally:
            cur.close()
            conn.close()


if __name__ == "__main__":
    seed_all()
