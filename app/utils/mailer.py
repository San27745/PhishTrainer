import os
import smtplib
import ssl
import threading
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import dotenv_values
from flask import current_app, request
from config import Config
from app.db import get_db_connection

logger = logging.getLogger("phishtrainer.mailer")
logging.basicConfig(level=logging.INFO)


def _get_base_url() -> str:
    try:
        return request.url_root.rstrip("/")
    except RuntimeError:
        return "http://127.0.0.1:5000"


def _get_mail_config():
    """Retrieve mail configuration, picking up any updates saved to .env."""
    env_file = {}
    if os.path.exists(".env"):
        env_file = dotenv_values(".env")

    def _pick(key: str, default):
        if key in env_file and env_file[key] is not None:
            return env_file[key]
        try:
            return current_app.config.get(key, default)
        except RuntimeError:
            return default

    raw_pw = str(_pick("MAIL_PASSWORD", Config.MAIL_PASSWORD) or "")
    use_tls_val = _pick("MAIL_USE_TLS", Config.MAIL_USE_TLS)
    use_ssl_val = _pick("MAIL_USE_SSL", Config.MAIL_USE_SSL)
    if isinstance(use_tls_val, str):
        use_tls_val = use_tls_val.lower() in ("true", "1", "yes")
    if isinstance(use_ssl_val, str):
        use_ssl_val = use_ssl_val.lower() in ("true", "1", "yes")

    return {
        "server": str(_pick("MAIL_SERVER", Config.MAIL_SERVER) or "smtp.gmail.com").strip(),
        "port": int(_pick("MAIL_PORT", Config.MAIL_PORT) or 587),
        "use_tls": bool(use_tls_val),
        "use_ssl": bool(use_ssl_val),
        "username": str(_pick("MAIL_USERNAME", Config.MAIL_USERNAME) or "").strip(),
        "password": raw_pw.replace(" ", "").strip(),
        "sender": str(_pick("MAIL_DEFAULT_SENDER", Config.MAIL_DEFAULT_SENDER) or "").strip(),
    }


def send_email_sync(
    to_email: str,
    subject: str,
    html_content: str,
    text_content: str = None,
    user_id: int = None,
    notification_type: str = "account",
):
    """
    Send an email via SMTP and record the notification in the database.
    Returns: (success: bool, error_message: str | None)
    """
    cfg = _get_mail_config()
    sender = cfg["sender"] or cfg["username"] or "noreply@phishtrainer.local"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"PhishTrainer Security <{sender}>"
    msg["To"] = to_email

    plain_text = text_content or "Please enable HTML view to read this PhishTrainer security update."
    msg.attach(MIMEText(plain_text, "plain", "utf-8"))
    msg.attach(MIMEText(html_content, "html", "utf-8"))

    delivery_status = "sent"
    sent_ok = False
    error_msg = None

    if not cfg["username"] or not cfg["password"]:
        error_msg = "SMTP credentials (MAIL_USERNAME / MAIL_PASSWORD) are not configured in .env."
        delivery_status = "failed"
        logger.warning(f"[SMTP Not Configured] Email to '{to_email}' with subject '{subject}' could not be sent.")
    else:
        try:
            if cfg["use_ssl"]:
                context = ssl.create_default_context()
                with smtplib.SMTP_SSL(cfg["server"], cfg["port"], context=context, timeout=15) as server:
                    server.login(cfg["username"], cfg["password"])
                    server.sendmail(sender, [to_email], msg.as_string())
            else:
                with smtplib.SMTP(cfg["server"], cfg["port"], timeout=15) as server:
                    if cfg["use_tls"]:
                        context = ssl.create_default_context()
                        server.starttls(context=context)
                    server.login(cfg["username"], cfg["password"])
                    server.sendmail(sender, [to_email], msg.as_string())
            sent_ok = True
            logger.info(f"[SMTP Success] Email successfully sent to '{to_email}'.")
        except smtplib.SMTPAuthenticationError as exc:
            error_msg = "Gmail rejected the SMTP username or App Password (535). Please generate a fresh 16-character Gmail App Password and update MAIL_PASSWORD in .env."
            delivery_status = "failed"
            logger.error(f"[SMTP Auth Error] Failed to send email to '{to_email}': {exc}")
        except smtplib.SMTPServerDisconnected as exc:
            error_msg = "Gmail rejected the SMTP credentials (535 BadCredentials) and closed the connection. Please generate a new 16-character Gmail App Password and update MAIL_PASSWORD in .env."
            delivery_status = "failed"
            logger.error(f"[SMTP Disconnected] Failed to send email to '{to_email}': {exc}")
        except Exception as exc:
            error_msg = f"SMTP delivery failed: {exc}"
            delivery_status = "failed"
            logger.error(f"[SMTP Error] Failed to send email to '{to_email}': {exc}")

    if user_id:
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            query = """
                INSERT INTO notifications (user_id, notification_type, subject, message, is_read, sent_at, delivery_status)
                VALUES (%s, %s, %s, %s, 0, NOW(), %s)
            """
            cursor.execute(query, (user_id, notification_type, subject, plain_text[:500], delivery_status))
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as db_err:
            logger.warning(f"[DB Notification Log Warning] Could not save notification log: {db_err}")

    return sent_ok, error_msg


def send_email_async(to_email: str, subject: str, html_content: str, text_content: str = None, user_id: int = None, notification_type: str = "account", app=None):
    """Dispatch an email sending job on a background thread."""
    if app is None:
        try:
            app = current_app._get_current_object()
        except RuntimeError:
            app = None

    def worker():
        if app:
            with app.app_context():
                send_email_sync(to_email, subject, html_content, text_content, user_id, notification_type)
        else:
            send_email_sync(to_email, subject, html_content, text_content, user_id, notification_type)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    return thread


# --- Branded Email Templates ---

def _render_email_base(title: str, content_html: str, unsubscribe_token: str = None, base_url: str = None) -> str:
    root = (base_url or _get_base_url()).rstrip("/")
    pref_link = f"{root}/unsubscribe/{unsubscribe_token}" if unsubscribe_token else f"{root}/settings/notifications"
    return f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8">
      <style>
        body {{ font-family: 'Segoe UI', Arial, sans-serif; background-color: #f4f6fa; margin: 0; padding: 20px; }}
        .email-container {{ max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 8px; overflow: hidden; border: 1px solid #e2e8f0; }}
        .header {{ background-color: #5D5FEF; color: #ffffff; padding: 24px; text-align: center; }}
        .header h1 {{ margin: 0; font-size: 24px; letter-spacing: 0.5px; }}
        .content {{ padding: 28px 24px; color: #2d3748; line-height: 1.6; font-size: 15px; }}
        .button {{ display: inline-block; padding: 12px 24px; background-color: #5D5FEF; color: #ffffff !important; text-decoration: none; border-radius: 6px; font-weight: bold; margin: 20px 0; }}
        .footer {{ background-color: #f8fafc; padding: 16px 24px; text-align: center; font-size: 12px; color: #718096; border-top: 1px solid #e2e8f0; }}
        .footer a {{ color: #5D5FEF; text-decoration: underline; }}
      </style>
    </head>
    <body>
      <div class="email-container">
        <div class="header">
          <h1>PhishTrainer</h1>
        </div>
        <div class="content">
          <h2>{title}</h2>
          {content_html}
        </div>
        <div class="footer">
          <p>PhishTrainer &bull; Personalized Phishing Simulation &amp; Security Awareness Platform</p>
          <p><a href="{pref_link}">Manage Email Preferences</a> &bull; <a href="{pref_link}">Unsubscribe</a></p>
        </div>
      </div>
    </body>
    </html>
    """


def send_password_reset_email(to_email: str, user_name: str, reset_url: str, user_id: int = None, app=None):
    """Synchronously send a real-time password reset email and return (ok, error_msg)."""
    subject = "PhishTrainer Password Reset Request"
    html_body = f"""
    <p>Hello <strong>{user_name}</strong>,</p>
    <p>We received a request to reset the password for your PhishTrainer account (<strong>{to_email}</strong>).</p>
    <p>Click the button below to choose a new password (this link expires in 30 minutes):</p>
    <p style="text-align: center;">
      <a href="{reset_url}" class="button">Reset Your Password</a>
    </p>
    <p style="font-size: 13px; color: #64748b;">If the button doesn't work, copy and paste this link into your browser:<br>{reset_url}</p>
    <p>If you did not request a password reset, you can safely ignore this email.</p>
    """
    text_body = f"Hello {user_name}, reset your PhishTrainer password using this link (expires in 30 minutes): {reset_url}"
    full_html = _render_email_base("Reset Your Password", html_body, base_url=_get_base_url())
    return send_email_sync(
        to_email=to_email,
        subject=subject,
        html_content=full_html,
        text_content=text_body,
        user_id=user_id,
        notification_type="account",
    )


def send_welcome_email(to_email: str, user_name: str, unsubscribe_token: str = None, user_id: int = None, app=None):
    """Send a welcoming onboarding email to a newly registered user."""
    base_url = _get_base_url()
    subject = "Welcome to PhishTrainer – Your Security Awareness Training Starts Here"
    html_body = f"""
    <p>Hello <strong>{user_name}</strong>,</p>
    <p>Welcome to <strong>PhishTrainer</strong>! Your account has been registered and activated.</p>
    <p>PhishTrainer helps you learn to recognize real-world phishing attacks, social engineering, and online fraud through interactive simulations and personalized training modules.</p>
    
    <div style="background-color: #e8f4fd; border-left: 4px solid #5D5FEF; padding: 14px; margin: 16px 0; border-radius: 4px;">
      <strong>What's waiting for you:</strong>
      <ul>
        <li>Interactive modules covering Banking, SMS, and QR Code fraud</li>
        <li>Real-time Phish-Resistance scoring and practice quizzes</li>
        <li>Personalized recommendations based on your performance</li>
        <li>AI Suspicious Message Analyzer to scan suspicious messages and URLs</li>
      </ul>
    </div>

    <p style="text-align: center;">
      <a href="{base_url}/login" class="button">Log In to Your Dashboard</a>
    </p>

    <p>Stay safe online,<br><strong>The PhishTrainer Security Team</strong></p>
    """
    text_body = f"Welcome to PhishTrainer, {user_name}! Your account is active. Log in at {base_url}/login to start your cybersecurity training."
    full_html = _render_email_base("Welcome to PhishTrainer!", html_body, unsubscribe_token, base_url=base_url)
    return send_email_async(to_email, subject, full_html, text_content=text_body, user_id=user_id, notification_type="account", app=app)


def record_in_app_notification(user_id: int, subject: str, message: str, notification_type: str = "account", delivery_status: str = "sent"):
    """Insert an immediate in-app notification record for a user."""
    if not user_id:
        return
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO notifications (user_id, notification_type, subject, message, is_read, sent_at, delivery_status)
            VALUES (%s, %s, %s, %s, 0, NOW(), %s)
            """,
            (user_id, notification_type, subject[:200], message[:500], delivery_status),
        )
        conn.commit()
    except Exception as exc:
        logger.warning(f"[DB Notification Warning] Could not record in-app notification: {exc}")
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()


def send_module_reminder_email(to_email: str, user_name: str, module_title: str, module_url: str, unsubscribe_token: str = None, user_id: int = None, app=None):
    """Send reminder for an incomplete learning module."""
    subject = f"Reminder: Continue Your PhishTrainer Module – '{module_title}'"
    text_body = f"Hello {user_name}, you started '{module_title}' and haven't completed it yet. Resume at {module_url}."
    html_body = f"""
    <p>Hello <strong>{user_name}</strong>,</p>
    <p>You recently started the awareness module <strong>'{module_title}'</strong>, but haven't completed it yet.</p>
    <p>Taking just 5 minutes to complete this training will help keep you safe from modern fraud tactics.</p>
    <p style="text-align: center;">
      <a href="{module_url}" class="button">Resume Module</a>
    </p>
    """
    full_html = _render_email_base("Incomplete Training Reminder", html_body, unsubscribe_token)
    return send_email_async(to_email, subject, full_html, text_content=text_body, user_id=user_id, notification_type="module_reminder", app=app)


def send_campaign_assigned_email(to_email: str, user_name: str, campaign_name: str, deadline_str: str, campaign_url: str, unsubscribe_token: str = None, user_id: int = None, app=None):
    """Notify user of a new phishing training campaign assignment."""
    subject = f"Action Required: New Security Campaign '{campaign_name}' Assigned"
    text_body = f"Hello {user_name}, you have been enrolled in '{campaign_name}'. Completion deadline: {deadline_str}."
    html_body = f"""
    <p>Hello <strong>{user_name}</strong>,</p>
    <p>You have been enrolled in a new security awareness campaign: <strong>{campaign_name}</strong>.</p>
    <p><strong>Completion Deadline:</strong> {deadline_str}</p>
    <p>Please complete this training before the deadline to ensure your security compliance score remains up to date.</p>
    <p style="text-align: center;">
      <a href="{campaign_url}" class="button">Start Campaign Training</a>
    </p>
    """
    full_html = _render_email_base("New Campaign Assigned", html_body, unsubscribe_token)
    return send_email_async(to_email, subject, full_html, text_content=text_body, user_id=user_id, notification_type="campaign_assigned", app=app)


def send_campaign_deadline_email(to_email: str, user_name: str, campaign_name: str, deadline_str: str, hours_left: int, campaign_url: str, unsubscribe_token: str = None, user_id: int = None, app=None):
    """Notify user of an approaching campaign deadline."""
    subject = f"Urgent: Campaign '{campaign_name}' Due in {hours_left} Hours"
    text_body = f"Urgent reminder: Campaign '{campaign_name}' is due in {hours_left} hours (Deadline: {deadline_str})."
    html_body = f"""
    <p>Hello <strong>{user_name}</strong>,</p>
    <p>This is a reminder that the training campaign <strong>{campaign_name}</strong> will close in <strong>{hours_left} hours</strong>.</p>
    <p><strong>Deadline:</strong> {deadline_str}</p>
    <p style="text-align: center;">
      <a href="{campaign_url}" class="button" style="background-color: #dc3545;">Complete Before Deadline</a>
    </p>
    """
    full_html = _render_email_base("Campaign Deadline Approaching", html_body, unsubscribe_token)
    return send_email_async(to_email, subject, full_html, text_content=text_body, user_id=user_id, notification_type="campaign_deadline", app=app)


def send_new_module_announcement_email(to_email: str, user_name: str, module_title: str, category_name: str, module_url: str, unsubscribe_token: str = None, user_id: int = None, app=None):
    """Announce publication of a new awareness training module."""
    subject = f"New Training Available: {module_title}"
    text_body = f"New security awareness module added under {category_name}: {module_title}."
    html_body = f"""
    <p>Hello <strong>{user_name}</strong>,</p>
    <p>A new security awareness module has just been added under <strong>{category_name}</strong>:</p>
    <h3 style="color: #5D5FEF;">{module_title}</h3>
    <p>Explore the latest threat techniques and test your detection skills with the included quiz.</p>
    <p style="text-align: center;">
      <a href="{module_url}" class="button">Explore New Module</a>
    </p>
    """
    full_html = _render_email_base("New Training Module Released", html_body, unsubscribe_token)
    return send_email_async(to_email, subject, full_html, text_content=text_body, user_id=user_id, notification_type="account", app=app)


def send_quiz_recommendation_email(to_email: str, user_name: str, weak_category: str, recommended_modules: list, dashboard_url: str, unsubscribe_token: str = None, user_id: int = None, app=None):
    """Send personalized weak-category recommendation email."""
    subject = f"Personalized Recommendation: Sharpen Your {weak_category.replace('_', ' ').title()} Awareness"
    text_body = f"Recommended refresher training for {weak_category.replace('_', ' ').title()} is ready on your dashboard."
    modules_list_html = "".join([f"<li><strong>{m.get('title', 'Module')}</strong> ({m.get('estimated_minutes', 5)} mins)</li>" for m in recommended_modules])
    html_body = f"""
    <p>Hello <strong>{user_name}</strong>,</p>
    <p>Based on your recent quiz activity, our personalized training engine noticed you could improve your score in <strong>{weak_category.replace('_', ' ').title()}</strong>.</p>
    <p>Here are recommended refresher modules and practice questions chosen specifically for you:</p>
    <ul>
      {modules_list_html}
    </ul>
    <p style="text-align: center;">
      <a href="{dashboard_url}" class="button">Go to Personalized Practice</a>
    </p>
    """
    full_html = _render_email_base("Personalized Learning Recommendations", html_body, unsubscribe_token)
    return send_email_async(to_email, subject, full_html, text_content=text_body, user_id=user_id, notification_type="module_reminder", app=app)


def send_admin_broadcast_email(to_email: str, user_name: str, subject: str, message_text: str, unsubscribe_token: str = None, user_id: int = None, app=None):
    """Send an administrator announcement/custom message to a user."""
    safe_lines = "".join(f"<p>{line}</p>" for line in message_text.splitlines() if line.strip())
    html_body = f"""
    <p>Hello <strong>{user_name}</strong>,</p>
    <div style="background-color: #f8fafc; border-left: 4px solid #0d6efd; padding: 14px; margin: 16px 0; border-radius: 4px;">
        {safe_lines}
    </div>
    <p>Best regards,<br><strong>PhishTrainer Administration</strong></p>
    """
    full_html = _render_email_base(subject, html_body, unsubscribe_token)
    return send_email_async(to_email, subject, full_html, text_content=message_text, user_id=user_id, notification_type="account", app=app)

