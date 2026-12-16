"""
Idempotent seed script to populate starter security awareness campaigns and enroll active learners.

Usage:
    python seed_campaigns.py
"""
from datetime import datetime, timedelta
from app.db import get_db_connection

STARTER_CAMPAIGNS = [
    {
        "campaign_name": "Q4 Email Phishing Defense Drill",
        "module_slug": "spotting-email-phishing-red-flags",
        "description": "Mandatory awareness campaign covering spoofed sender domains, urgent pretext detection, and safe link inspection.",
        "days_duration": 7,
        "campaign_status": "active",
    },
    {
        "campaign_name": "UPI & Banking Fraud Readiness",
        "module_slug": "banking-upi-kyc-fraud-defense",
        "description": "Learn to spot fake KYC messages, UPI collect-request scams, and screen-sharing traps before the deadline.",
        "days_duration": 14,
        "campaign_status": "active",
    },
]


def seed_starter_campaigns():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    inserted = 0
    enrolled = 0

    try:
        cursor.execute("SELECT user_id FROM users WHERE role = 'admin' AND account_status = 'active' ORDER BY user_id ASC LIMIT 1")
        admin_row = cursor.fetchone()
        admin_id = admin_row["user_id"] if admin_row else None

        cursor.execute("SELECT user_id FROM users WHERE role = 'user' AND account_status = 'active'")
        learner_ids = [row["user_id"] for row in cursor.fetchall()]

        now = datetime.now()

        for camp in STARTER_CAMPAIGNS:
            cursor.execute(
                "SELECT module_id FROM learning_modules WHERE slug = %s",
                (camp["module_slug"],),
            )
            mod = cursor.fetchone()
            if not mod:
                continue

            cursor.execute(
                "SELECT campaign_id FROM campaigns WHERE campaign_name = %s",
                (camp["campaign_name"],),
            )
            existing = cursor.fetchone()
            if existing:
                campaign_id = existing["campaign_id"]
            else:
                start_at = now
                deadline_at = now + timedelta(days=camp["days_duration"])
                cursor.execute(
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
                campaign_id = cursor.lastrowid
                inserted += 1

            for uid in learner_ids:
                cursor.execute(
                    "SELECT assignment_id FROM campaign_assignments WHERE campaign_id = %s AND user_id = %s",
                    (campaign_id, uid),
                )
                if cursor.fetchone():
                    continue
                cursor.execute(
                    """
                    INSERT INTO campaign_assignments (campaign_id, user_id, assignment_status)
                    VALUES (%s, %s, 'assigned')
                    """,
                    (campaign_id, uid),
                )
                enrolled += 1
                cursor.execute(
                    """
                    INSERT INTO notifications (user_id, notification_type, subject, message, is_read, sent_at, delivery_status)
                    VALUES (%s, 'campaign_assigned', %s, %s, 0, NOW(), 'sent')
                    """,
                    (
                        uid,
                        f"New Campaign Assigned: {camp['campaign_name']}",
                        f"You have been enrolled in '{camp['campaign_name']}'. Please watch the module video and complete the quiz before the deadline.",
                    ),
                )

        connection.commit()
        print(f"Campaign seed complete: {inserted} campaigns created, {enrolled} learner assignments added.")
    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    seed_starter_campaigns()
