"""
Idempotent seed script to populate comprehensive cybersecurity awareness modules.

Usage:
    python seed_modules.py
"""
from app.db import get_db_connection

STARTER_MODULES = [
    {
        "title": "Spotting Email Phishing Red Flags",
        "slug": "spotting-email-phishing-red-flags",
        "fraud_category": "email_phishing",
        "short_description": "Learn how to inspect sender domains, urgent pretexts, and deceptive hyperlinks before clicking.",
        "estimated_minutes": 8,
        "visibility": "public",
        "status": "published",
        "youtube_url": "https://www.youtube.com/watch?v=cRgyKUzTRlA",
        "youtube_url_hindi": "https://www.youtube.com/watch?v=Xcp1xndjLk4",
        "learning_content": """## Why Email Phishing Works
Attackers craft messages that look like trusted banks, cloud providers, or HR teams. Their goal is to trigger panic or curiosity so you act before verifying.

## Top Red Flags to Check
- Look closely at the full sender email address, not just the display name (for example, support@paypa1-verify.com).
- Beware artificial urgency such as "Your account will be suspended in 2 hours".
- Hover over links before clicking to inspect the true destination domain.
- Watch out for unexpected attachments (.html, .zip, .iso, or macro-enabled Office files).

## Safe Response Checklist
- Never log in through a link inside an unexpected email; open a new browser tab and type the official address.
- Enable phishing-resistant multi-factor authentication (MFA) on critical accounts.
- Report suspicious messages to your IT security team instead of forwarding them to colleagues.""",
    },
    {
        "title": "Banking, UPI & Fake KYC Scam Defense",
        "slug": "banking-upi-kyc-fraud-defense",
        "fraud_category": "banking_fraud",
        "short_description": "Recognize fraudulent KYC update alerts, fake payment collect requests, and screen-sharing traps.",
        "estimated_minutes": 10,
        "visibility": "public",
        "status": "published",
        "youtube_url": "https://www.youtube.com/watch?v=Nq1eq2S9iRQ",
        "youtube_url_hindi": "https://www.youtube.com/watch?v=DJkEZFY-VSA",
        "learning_content": """## How Banking & UPI Frauds Operate
Scammers impersonate bank compliance officers or buyers on marketplaces. They claim your KYC has expired or send a UPI collect request disguised as a refund.

## Critical Rules to Remember
- Entering your UPI PIN or OTP is ONLY required to send money—never to receive money.
- Banks never ask you to install remote screen-sharing apps (AnyDesk, TeamViewer, QuickSupport) to complete KYC.
- Verify any account-freeze warning directly inside your bank's official mobile app or by calling the number on the back of your card.

## Immediate Action if Compromised
- Call your bank's official fraud helpline immediately to freeze cards and UPI handles.
- Change your net-banking and email passwords from a clean device.
- File a cybercrime report promptly with transaction IDs and screenshots.""",
    },
    {
        "title": "SMS Smishing & Fake Reward Links",
        "slug": "sms-smishing-fake-alerts",
        "fraud_category": "sms_fraud",
        "short_description": "Identify malicious shortened URLs in text messages claiming electricity disconnection, tax refunds, or prizes.",
        "estimated_minutes": 6,
        "visibility": "public",
        "status": "published",
        "youtube_url": "https://www.youtube.com/watch?v=e7N4ucCF5QM",
        "youtube_url_hindi": "https://www.youtube.com/watch?v=YDzNw0zxAYc",
        "learning_content": """## What Is Smishing?
Smishing combines SMS and phishing. Because text messages feel personal and concise, people often tap links without checking the domain.

## Common Smishing Pretexts
- Urgent utility disconnection notices ("Your electricity will be cut tonight at 9 PM").
- Fake reward points expiring today or lottery winnings.
- Shortened URLs (bit.ly, tinyurl, or random lookalike domains) asking for card details or small "verification" fees.

## Protective Habits
- Treat unsolicited SMS links with high skepticism, especially when paired with a deadline.
- Verify bills or rewards only through official provider portals.
- Block and report spam senders using your phone's built-in carrier reporting feature.""",
    },
    {
        "title": "QR Code (Quishing) Scam Awareness",
        "slug": "qr-code-quishing-scam-awareness",
        "fraud_category": "qr_code_fraud",
        "short_description": "Understand how tampered physical and digital QR codes redirect victims to credential stealers or payment traps.",
        "estimated_minutes": 7,
        "visibility": "public",
        "status": "published",
        "youtube_url": "https://www.youtube.com/watch?v=UqUXCQRnemk",
        "youtube_url_hindi": "https://www.youtube.com/watch?v=JL3deLEaIsU",
        "learning_content": """## Why QR Codes Pose Hidden Risks
Humans cannot read a QR code's destination with the naked eye. Attackers abuse this by pasting fake stickers over parking meters or sending QR codes in emails to bypass link scanners.

## Where Quishing Happens
- Emails claiming you must scan a QR code on your phone to re-authenticate MFA.
- Physical stickers placed over legitimate merchant payment QR codes.
- Marketplace buyers sending a QR code claiming you need to scan it to "receive payment".

## Safe QR Scanning Practices
- Always preview the URL shown by your camera app before tapping to open it.
- Confirm the merchant's verified payee name before authorizing any QR payment.
- Never enter corporate or banking credentials on a page opened from an unexpected QR code.""",
    },
    {
        "title": "Delivery & Courier Tracking Scams",
        "slug": "delivery-courier-tracking-scams",
        "fraud_category": "delivery_fraud",
        "short_description": "Spot fake missed-delivery alerts asking for address re-confirmation fees or malicious APK downloads.",
        "estimated_minutes": 6,
        "visibility": "public",
        "status": "published",
        "youtube_url": "https://www.youtube.com/watch?v=qQ0ACON8D6U",
        "youtube_url_hindi": "https://www.youtube.com/watch?v=0DaITBOFMNs",
        "learning_content": """## Anatomy of a Delivery Scam
Scammers send mass notifications about a "held parcel" or "incomplete address", hoping you happen to be waiting on an online order.

## Warning Signs
- Requests for a small redelivery or customs fee via a third-party link.
- Links prompting you to download an .apk or tracking app outside official app stores.
- Generic greetings without your actual order number or merchant name.

## How to Verify Safely
- Track packages directly inside the shopping app or official courier website using your known tracking ID.
- Never install mobile apps from SMS or WhatsApp links.""",
    },
    {
        "title": "Phone Call Vishing & Authority Impersonation",
        "slug": "phone-call-vishing-impersonation",
        "fraud_category": "phone_call_fraud",
        "short_description": "Defend against high-pressure voice scams impersonating IT helpdesks, law enforcement, or bank fraud teams.",
        "estimated_minutes": 9,
        "visibility": "registered",
        "status": "published",
        "youtube_url": "https://www.youtube.com/watch?v=-XQ5GrpWiqk",
        "youtube_url_hindi": "https://www.youtube.com/watch?v=7l3agOh6hgI",
        "learning_content": """## Understanding Vishing (Voice Phishing)
Fraudsters use caller ID spoofing and urgent scripts—claiming an unauthorized transaction, legal warrant, or urgent IT security patch—to keep you on the line and override your judgment.

## Manipulation Tactics Used by Callers
- Isolation: telling you not to hang up or speak to anyone else while "resolving" the issue.
- Fear & Urgency: threatening arrest, account closure, or immediate financial loss.
- Authority: impersonating police, tax officers, or internal IT security staff.

## Your Golden Defense Rule
- Hang up and independently call back using an official, verified phone number from your organization directory or the company's website.
- Never read out OTPs, MFA approval codes, or PINs over a voice call—even if the caller already knows your name or partial card digits.""",
    },
    {
        "title": "Social Media Account Takeover & Impersonation",
        "slug": "social-media-account-takeover",
        "fraud_category": "social_media_fraud",
        "short_description": "Learn how scammers hijack accounts to scam friends and family with urgent distress messages and fake investment tips.",
        "estimated_minutes": 8,
        "visibility": "public",
        "status": "published",
        "youtube_url": "https://www.youtube.com/watch?v=iyyT9pARDlM",
        "youtube_url_hindi": "https://www.youtube.com/watch?v=cJAGwvgL0MI",
        "learning_content": """## How Account Takeover Happens
Attackers compromise social accounts using credential stuffing, fake copyright warning DMs, or by tricking you into sending an SMS recovery code.

## The Exploitation Playbook
- Once inside, attackers message close contacts asking for emergency financial aid.
- They post fake crypto investment returns or product discounts from your trusted profile.
- They change the recovery email and phone number to lock you out permanently.

## Prevention & Hardening Steps
- Enable Authenticator app-based MFA instead of SMS-only verification.
- Never share screenshot codes, SMS verification links, or recovery emails with anyone, even a friend asking for help.
- Regularly review logged-in sessions and revoke unknown device access in account settings.""",
    },
    {
        "title": "Spear Phishing & Business Email Compromise (BEC)",
        "slug": "spear-phishing-and-bec-defense",
        "fraud_category": "email_phishing",
        "short_description": "Recognize highly targeted phishing aimed at managers, finance teams, and students using personal context.",
        "estimated_minutes": 11,
        "visibility": "registered",
        "status": "published",
        "youtube_url": "https://www.youtube.com/watch?v=Hvth2-eGLR0",
        "youtube_url_hindi": "https://www.youtube.com/watch?v=ObNNRJhkND4",
        "learning_content": """## What Makes Spear Phishing Dangerous
Unlike spray-and-pray spam, spear phishing uses OSINT (Open Source Intelligence) gathered from LinkedIn, social media, or company websites to tailor plausible requests.

## Common Business Email Compromise Scenarios
- The "CEO / Director Gift Card" or urgent invoice redirect request.
- Payroll direct deposit change requests sent to HR from lookalike executive domains.
- Fake supplier notices claiming bank accounts have changed due to an ongoing audit.

## Multi-Channel Verification Protocol
- Any request to change bank details, wire money, or purchase vouchers requires out-of-band phone/voice verification.
- Always check the full RFC 5322 Reply-To header and domain spelling.""",
    },
    {
        "title": "Work-From-Home & Fake Job Offer Scams",
        "slug": "fake-job-offers-work-from-home-scams",
        "fraud_category": "other",
        "short_description": "Protect yourself from deceptive part-time job offers on WhatsApp or Telegram involving task scams and prepaid tasks.",
        "estimated_minutes": 7,
        "visibility": "public",
        "status": "published",
        "youtube_url": "https://www.youtube.com/watch?v=Izq9uGiVUuI",
        "youtube_url_hindi": "https://www.youtube.com/watch?v=Wby34oBJFH4",
        "learning_content": """## The Anatomy of Job Offer Scams
Scammers contact job seekers and students via WhatsApp, Telegram, or LinkedIn offering flexible part-time work like "liking YouTube videos" or "reviewing hotels".

## The Trap: Prepaid Task Schemes
- Victims receive small initial payouts (e.g., $5 - $10) to build trust.
- They are added to VIP chat groups with fake members celebrating massive daily earnings.
- The next tasks require depositing personal money into "merchant accounts" to unlock higher commission tiers, which can never be withdrawn.

## Key Rules
- Legitimate employers never ask candidates to pay money, purchase cryptocurrency, or recharge balance to work.
- Research official company careers portals before accepting unscheduled messaging app interviews.""",
    },
    {
        "title": "Remote Access Trojan & Fake Support Scams",
        "slug": "remote-access-fake-tech-support",
        "fraud_category": "other",
        "short_description": "Identify full-screen browser lockups and fake virus warnings designed to trick you into granting remote desktop control.",
        "estimated_minutes": 8,
        "visibility": "registered",
        "status": "published",
        "youtube_url": "https://www.youtube.com/watch?v=yHuPpTS4eMg",
        "youtube_url_hindi": "https://www.youtube.com/watch?v=JFBH0rZoBSc",
        "learning_content": """## Browser Lockups & Fake Security Alerts
A malicious webpage pops up in full-screen with loud siren audio, claiming your PC is infected with trojans and displaying a toll-free support number.

## The Scam Execution
- The "technician" instructs you to download AnyDesk, TeamViewer, or UltraViewer.
- They run normal Windows commands (such as 'tree' or Event Viewer) and claim normal system logs are critical trojans.
- They blank your screen while transferring money or installing persistent spyware.

## How to Break Free
- Press Alt + F4 or open Task Manager (Ctrl + Shift + Esc) to close the frozen browser tab.
- Legitimate tech companies (Microsoft, Apple, Google) NEVER display phone numbers in popups requesting you to call them.""",
    },
]


def seed_starter_modules():
    connection = get_db_connection()
    cursor = connection.cursor(dictionary=True)

    inserted = 0
    skipped = 0

    try:
        for mod in STARTER_MODULES:
            cursor.execute(
                "SELECT module_id, youtube_url, youtube_url_hindi FROM learning_modules WHERE slug = %s",
                (mod["slug"],),
            )
            existing = cursor.fetchone()
            if existing:
                if not existing.get("youtube_url") and mod.get("youtube_url"):
                    cursor.execute(
                        "UPDATE learning_modules SET youtube_url = %s WHERE module_id = %s",
                        (mod["youtube_url"], existing["module_id"]),
                    )
                if not existing.get("youtube_url_hindi") and mod.get("youtube_url_hindi"):
                    cursor.execute(
                        "UPDATE learning_modules SET youtube_url_hindi = %s WHERE module_id = %s",
                        (mod["youtube_url_hindi"], existing["module_id"]),
                    )
                skipped += 1
                continue

            cursor.execute(
                """
                INSERT INTO learning_modules
                (title, slug, fraud_category, short_description, learning_content,
                 youtube_url, youtube_url_hindi, estimated_minutes, visibility, status, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL)
                """,
                (
                    mod["title"],
                    mod["slug"],
                    mod["fraud_category"],
                    mod["short_description"],
                    mod["learning_content"],
                    mod["youtube_url"],
                    mod.get("youtube_url_hindi"),
                    mod["estimated_minutes"],
                    mod["visibility"],
                    mod["status"],
                ),
            )
            inserted += 1

        connection.commit()
        print(f"Seed complete: {inserted} inserted, {skipped} already existed.")
    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":
    seed_starter_modules()
