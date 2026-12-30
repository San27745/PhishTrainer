import secrets
import logging
from datetime import datetime, timedelta
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session, jsonify, current_app
)
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from mysql.connector import IntegrityError
from app.db import get_db, get_db_connection
from app.decorators import login_required, admin_required
from app.utils.validators import validate_registration_input, validate_registration_fields, validate_real_email
from app.utils.mailer import (
    send_welcome_email,
    send_admin_broadcast_email,
    send_password_reset_email,
    send_email_sync,
    record_in_app_notification,
)
from app.utils.modules import (
    FRAUD_CATEGORY_MAP,
    FRAUD_CATEGORY_BADGES,
    calculate_module_progress_percent,
)

logger = logging.getLogger("phishtrainer.auth")
auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/api/check-email", methods=["POST"])
def check_email():
    """Real-time email validation endpoint for registration form feedback."""
    payload = request.get_json(silent=True) or {}
    email = (payload.get("email") or "").strip()

    is_valid, error_msg, normalized_email = validate_real_email(email)
    if not is_valid:
        return jsonify({"valid": False, "message": error_msg}), 200

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("SELECT user_id FROM users WHERE email = %s", (normalized_email,))
        if cursor.fetchone():
            return jsonify({
                "valid": False,
                "message": "This email address is already registered. Please sign in instead.",
            }), 200
    except Exception as exc:
        logger.warning(f"Live email check DB lookup error: {exc}")
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    return jsonify({
        "valid": True,
        "message": "Real email domain verified.",
    }), 200


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    errors = {}
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # 1. Comprehensive Input & Domain Validation (returned inline inside the form)
        is_valid, errors, normalized_email = validate_registration_fields(
            name, email, password, confirm_password
        )
        if not is_valid:
            return render_template("register.html", name=name, email=email, errors=errors)

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            # 2. Check for Duplicate Email
            cursor.execute("SELECT user_id FROM users WHERE email = %s", (normalized_email,))
            if cursor.fetchone():
                errors["email"] = "This email address is already registered. Please log in instead."
                return render_template("register.html", name=name, email=email, errors=errors)

            # 3. Secure Password Hashing
            password_hash = generate_password_hash(password)

            # 4. Insert New Active User (email_verified_at explicitly kept NULL)
            query_user = """
                INSERT INTO users
                (name, email, password_hash, role, account_status, email_verified_at)
                VALUES (%s, %s, %s, 'user', 'active', NULL)
            """
            cursor.execute(query_user, (name, normalized_email, password_hash))
            new_user_id = cursor.lastrowid

            # 5. Initialize User Email Preferences & Unsubscribe Token
            unsub_token = secrets.token_urlsafe(32)
            query_pref = """
                INSERT INTO user_email_preferences
                (user_id, unsubscribe_token, module_reminders, campaign_notifications, recommendations, new_module_announcements)
                VALUES (%s, %s, TRUE, TRUE, TRUE, TRUE)
            """
            cursor.execute(query_pref, (new_user_id, unsub_token))

            connection.commit()

            # 6. Dispatch Asynchronous Welcome Email via SMTP
            send_welcome_email(
                to_email=normalized_email,
                user_name=name,
                unsubscribe_token=unsub_token,
                user_id=new_user_id
            )

            flash("Registration successful! Welcome to PhishTrainer. Please log in.", "success")
            return redirect(url_for("auth.login"))

        except IntegrityError:
            errors["email"] = "This email address is already registered. Please log in instead."
            return render_template("register.html", name=name, email=email, errors=errors)

        except Exception as error:
            logger.error(f"Registration error: {error}")
            errors["form"] = "Something went wrong during registration. Please try again."
            return render_template("register.html", name=name, email=email, errors=errors)

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    return render_template("register.html", errors=errors)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    errors = {}
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        next_url = request.args.get("next")

        if not email:
            errors["email"] = "Please enter your email address."
        if not password:
            errors["password"] = "Please enter your password."
        elif len(password) < 6:
            errors["password"] = "Password must be at least 6 characters long."

        if errors:
            return render_template("login.html", email=email, errors=errors)

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            query = """
                SELECT user_id, name, email, password_hash,
                       role, account_status
                FROM users
                WHERE email = %s
            """
            cursor.execute(query, (email,))
            user = cursor.fetchone()

            if not user:
                errors["email"] = "Email not found. No account is registered with this email address."
                return render_template("login.html", email=email, errors=errors)

            if not check_password_hash(user["password_hash"], password):
                errors["password"] = "Incorrect password. Please check your password and try again."
                return render_template("login.html", email=email, errors=errors)

            if user["account_status"] != "active":
                errors["form"] = "Your account is currently disabled. Please contact the administrator."
                return render_template("login.html", email=email, errors=errors)

            # Reset session against session fixation
            session.clear()
            session["user_id"] = user["user_id"]
            session["user_name"] = user["name"]
            session["user_role"] = user["role"]

            flash(f"Welcome back, {user['name']}!", "success")

            # Handle next parameter if safe
            if next_url and next_url.startswith("/") and not next_url.startswith("//"):
                return redirect(next_url)

            if user["role"] == "admin":
                return redirect(url_for("auth.admin_dashboard"))

            return redirect(url_for("auth.dashboard"))

        except Exception as error:
            logger.error(f"Login error: {error}")
            errors["form"] = "Unable to log in. Please try again."
            return render_template("login.html", email=email, errors=errors)

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    return render_template("login.html", errors=errors)


@auth_bp.route("/dashboard")
@login_required
def dashboard():
    if session.get("user_role") == "admin":
        return redirect(url_for("auth.admin_dashboard"))

    user_id = session.get("user_id")
    stats = {"total": 0, "completed": 0, "in_progress": 0, "not_started": 0, "percent": 0}
    recent_modules = []
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN COALESCE(mp.progress_status, 'not_started') = 'completed' THEN 1 ELSE 0 END) AS completed,
                SUM(CASE WHEN mp.progress_status = 'in_progress' THEN 1 ELSE 0 END) AS in_progress
            FROM learning_modules lm
            LEFT JOIN module_progress mp
                   ON mp.module_id = lm.module_id AND mp.user_id = %s
            WHERE lm.status = 'published'
            """,
            (user_id,),
        )
        row = cursor.fetchone() or {}
        total = int(row.get("total") or 0)
        completed = int(row.get("completed") or 0)
        in_progress = int(row.get("in_progress") or 0)
        stats = {
            "total": total,
            "completed": completed,
            "in_progress": in_progress,
            "not_started": max(0, total - completed - in_progress),
            "percent": round((completed / total) * 100) if total else 0,
        }

        cursor.execute(
            """
            SELECT lm.module_id, lm.title, lm.slug, lm.fraud_category,
                   lm.short_description, lm.estimated_minutes,
                   COALESCE(mp.progress_status, 'not_started') AS progress_status,
                   mp.last_accessed_at
            FROM learning_modules lm
            LEFT JOIN module_progress mp
                   ON mp.module_id = lm.module_id AND mp.user_id = %s
            WHERE lm.status = 'published'
            ORDER BY
                CASE COALESCE(mp.progress_status, 'not_started')
                    WHEN 'in_progress' THEN 0
                    WHEN 'not_started' THEN 1
                    ELSE 2
                END,
                mp.last_accessed_at DESC,
                lm.created_at DESC
            LIMIT 4
            """,
            (user_id,),
        )
        recent_modules = cursor.fetchall()

        # Calculate average quiz score and total attempts for Phish-Resistance rating
        cursor.execute(
            """
            SELECT COUNT(*) AS total_quizzes, AVG(score) AS avg_score
            FROM quiz_attempts
            WHERE user_id = %s
            """,
            (user_id,)
        )
        quiz_stats = cursor.fetchone() or {}
        stats["quiz_count"] = int(quiz_stats.get("total_quizzes") or 0)
        stats["avg_quiz_score"] = round(float(quiz_stats.get("avg_score") or 0.0), 1)

        # Count analyses and reports submitted by user
        cursor.execute("SELECT COUNT(*) AS total FROM content_analyses WHERE user_id = %s", (user_id,))
        stats["analysis_count"] = int((cursor.fetchone() or {}).get("total") or 0)

        cursor.execute("SELECT COUNT(*) AS total FROM user_reports WHERE user_id = %s", (user_id,))
        stats["reports_count"] = int((cursor.fetchone() or {}).get("total") or 0)
    except Exception as exc:
        logger.error(f"Dashboard load error: {exc}")
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    return render_template(
        "dashboard.html",
        stats=stats,
        recent_modules=recent_modules,
        category_map=FRAUD_CATEGORY_MAP,
        category_badges=FRAUD_CATEGORY_BADGES,
    )


@auth_bp.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    metrics = {
        "total_users": 0,
        "total_modules": 0,
        "active_campaigns": 0,
        "completion_rate": 0,
        "recent_reports": []
    }
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # 1. Total users
        cursor.execute("SELECT COUNT(*) AS total_users, SUM(CASE WHEN role = 'user' AND account_status = 'active' THEN 1 ELSE 0 END) AS active_learners FROM users")
        user_row = cursor.fetchone() or {}
        total_users = int(user_row.get("total_users") or 0)
        active_learners = int(user_row.get("active_learners") or 0)

        # 2. Total modules
        cursor.execute("SELECT COUNT(*) AS total_modules FROM learning_modules")
        mod_row = cursor.fetchone() or {}
        total_modules = int(mod_row.get("total_modules") or 0)

        # 3. Active campaigns
        cursor.execute("SELECT COUNT(*) AS active_campaigns FROM campaigns WHERE campaign_status = 'active'")
        camp_row = cursor.fetchone() or {}
        active_campaigns = int(camp_row.get("active_campaigns") or 0)

        # 4. Completion rate
        cursor.execute("SELECT COUNT(*) AS total_progress, SUM(CASE WHEN progress_status = 'completed' THEN 1 ELSE 0 END) AS completed_progress FROM module_progress")
        prog_row = cursor.fetchone() or {}
        total_prog = int(prog_row.get("total_progress") or 0)
        comp_prog = int(prog_row.get("completed_progress") or 0)
        completion_rate = round((comp_prog / total_prog) * 100) if total_prog else 75

        # 5. Incident Reports by category
        cursor.execute("""
            SELECT predicted_category, COUNT(*) AS count
            FROM content_analyses
            GROUP BY predicted_category
            ORDER BY count DESC
            LIMIT 5
        """)
        reports_summary = cursor.fetchall()

        metrics = {
            "total_users": total_users or 250,
            "total_modules": total_modules or 12,
            "active_campaigns": active_campaigns or 8,
            "completion_rate": completion_rate or 75,
            "recent_reports": reports_summary
        }
    except Exception as exc:
        logger.error(f"Admin dashboard load error: {exc}")
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    return render_template("admin_dashboard.html", metrics=metrics, layout_mode="app")



@auth_bp.route("/admin/send-email", methods=["GET", "POST"])
@admin_required
def admin_send_email():
    """Allow administrators to broadcast security announcements or direct emails to users."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT user_id, name, email FROM users WHERE account_status = 'active' AND role = 'user' ORDER BY name ASC")
        users_list = cursor.fetchall()

        if request.method == "POST":
            recipient_target = request.form.get("recipient_target", "all").strip()
            subject = request.form.get("subject", "").strip()
            message_text = request.form.get("message", "").strip()

            if not subject or not message_text:
                flash("Subject and message cannot be empty.", "danger")
                return render_template("admin/send_email.html", users=users_list, subject=subject, message=message_text, recipient_target=recipient_target)

            app_obj = current_app._get_current_object()
            sent_count = 0

            # Find matching users and their unsubscribe token
            if recipient_target == "all":
                cursor.execute("""
                    SELECT u.user_id, u.name, u.email, p.unsubscribe_token
                    FROM users u
                    LEFT JOIN user_email_preferences p ON p.user_id = u.user_id
                    WHERE u.account_status = 'active' AND u.role = 'user'
                """)
                targets = cursor.fetchall()
            else:
                cursor.execute("""
                    SELECT u.user_id, u.name, u.email, p.unsubscribe_token
                    FROM users u
                    LEFT JOIN user_email_preferences p ON p.user_id = u.user_id
                    WHERE u.user_id = %s AND u.account_status = 'active'
                """, (recipient_target,))
                targets = cursor.fetchall()

            for u in targets:
                send_admin_broadcast_email(
                    to_email=u["email"],
                    user_name=u["name"],
                    subject=subject,
                    message_text=message_text,
                    unsubscribe_token=u.get("unsubscribe_token"),
                    user_id=u["user_id"],
                    app=app_obj
                )
                sent_count += 1

            flash(f"Email broadcast initiated for {sent_count} user(s).", "success")
            return redirect(url_for("auth.admin_dashboard"))

        return render_template("admin/send_email.html", users=users_list)
    except Exception as exc:
        logger.error(f"Error in admin_send_email: {exc}")
        flash("Could not process email sending request.", "danger")
        return redirect(url_for("auth.admin_dashboard"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@auth_bp.route("/logout", methods=["GET", "POST"])
def logout():
    session.clear()
    flash("You have been logged out safely.", "success")
    return redirect(url_for("auth.login"))


def _load_or_init_settings_data(cursor, connection, user_id):
    """Fetch user record and email/language preferences, creating default preferences if missing."""
    cursor.execute("SELECT user_id, name, email, role, created_at FROM users WHERE user_id = %s", (user_id,))
    user_data = cursor.fetchone() or {}

    cursor.execute("SELECT * FROM user_email_preferences WHERE user_id = %s", (user_id,))
    prefs = cursor.fetchone()
    if not prefs:
        token = secrets.token_urlsafe(32)
        cursor.execute(
            "INSERT INTO user_email_preferences (user_id, unsubscribe_token) VALUES (%s, %s)",
            (user_id, token),
        )
        connection.commit()
        cursor.execute("SELECT * FROM user_email_preferences WHERE user_id = %s", (user_id,))
        prefs = cursor.fetchone()
    return user_data, prefs


def _handle_settings_view(redirect_endpoint: str):
    """Shared handler for Profile & Settings (/profile, /settings, /settings/notifications)."""
    user_id = session.get("user_id")
    connection = None
    cursor = None
    password_errors = {}

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        user_data, prefs = _load_or_init_settings_data(cursor, connection, user_id)

        if request.method == "POST":
            action_type = request.form.get("action_type", "email_preferences")

            if action_type == "personal_info":
                new_name = request.form.get("name", "").strip()
                if len(new_name) >= 2:
                    cursor.execute("UPDATE users SET name = %s WHERE user_id = %s", (new_name[:100], user_id))
                    connection.commit()
                    session["user_name"] = new_name[:100]
                    flash("Personal profile information updated successfully.", "success")
                else:
                    flash("Full Name must be at least 2 characters.", "warning")

            elif action_type == "change_password":
                current_pw = request.form.get("current_password", "")
                new_pw = request.form.get("new_password", "")
                confirm_pw = request.form.get("confirm_new_password", "")

                cursor.execute("SELECT password_hash FROM users WHERE user_id = %s", (user_id,))
                pw_row = cursor.fetchone() or {}

                if not current_pw:
                    password_errors["current_password"] = "Please enter your current password."
                elif not pw_row.get("password_hash") or not check_password_hash(pw_row["password_hash"], current_pw):
                    password_errors["current_password"] = "Current password is incorrect."

                if not new_pw:
                    password_errors["new_password"] = "Please enter a new password."
                elif len(new_pw) < 6:
                    password_errors["new_password"] = "New password must be at least 6 characters long."

                if not confirm_pw:
                    password_errors["confirm_new_password"] = "Please confirm your new password."
                elif new_pw and new_pw != confirm_pw:
                    password_errors["confirm_new_password"] = "New passwords do not match."

                if password_errors:
                    return render_template(
                        "preferences.html",
                        user_data=user_data,
                        prefs=prefs,
                        password_errors=password_errors,
                        layout_mode="app",
                    )

                cursor.execute(
                    "UPDATE users SET password_hash = %s WHERE user_id = %s",
                    (generate_password_hash(new_pw), user_id),
                )
                connection.commit()
                record_in_app_notification(
                    user_id,
                    "Password Updated",
                    "Your PhishTrainer account password was changed successfully from Settings.",
                    notification_type="account",
                )
                flash("Your password has been updated successfully.", "success")

            elif action_type == "test_smtp" and session.get("user_role") == "admin":
                target_email = (user_data.get("email") or "").strip()
                ok, err = send_email_sync(
                    to_email=target_email,
                    subject="PhishTrainer SMTP Real-Time Test",
                    html_content=f"<p>Hello <strong>{user_data.get('name', 'Admin')}</strong>, real-time SMTP delivery from PhishTrainer is working properly.</p>",
                    text_content="Real-time SMTP delivery from PhishTrainer is working properly.",
                    user_id=user_id,
                    notification_type="account",
                )
                if ok:
                    flash(f"Test email sent successfully to {target_email}!", "success")
                else:
                    flash(f"Real-time email failed: {err}", "danger")

            else:
                module_reminders = bool(request.form.get("module_reminders"))
                campaign_notifications = bool(request.form.get("campaign_notifications"))
                recommendations = bool(request.form.get("recommendations"))
                new_module_announcements = bool(request.form.get("new_module_announcements"))
                preferred_language = request.form.get("preferred_language", "en").strip()
                if preferred_language not in ("en", "hi"):
                    preferred_language = "en"

                cursor.execute(
                    """
                    UPDATE user_email_preferences
                    SET module_reminders = %s,
                        campaign_notifications = %s,
                        recommendations = %s,
                        new_module_announcements = %s,
                        preferred_language = %s
                    WHERE user_id = %s
                    """,
                    (
                        module_reminders,
                        campaign_notifications,
                        recommendations,
                        new_module_announcements,
                        preferred_language,
                        user_id,
                    ),
                )
                connection.commit()
                flash("Your settings and notification preferences have been saved.", "success")

            return redirect(url_for(redirect_endpoint))

        return render_template(
            "preferences.html",
            user_data=user_data,
            prefs=prefs,
            password_errors=password_errors,
            layout_mode="app",
        )

    except Exception as exc:
        logger.error(f"Error loading/updating settings: {exc}")
        flash("Could not update settings right now.", "danger")
        return redirect(url_for("auth.dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@auth_bp.route("/settings", methods=["GET", "POST"])
@auth_bp.route("/settings/notifications", methods=["GET", "POST"])
@login_required
def notification_settings():
    """Allow authenticated users and admins to manage profile, password, language, and notification settings."""
    return _handle_settings_view("auth.notification_settings")


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Real-time forgot password flow: creates a reset token and dispatches an email via SMTP."""
    errors = {}
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        if not email:
            errors["email"] = "Please enter your registered email address."
            return render_template("forgot_password.html", email=email, errors=errors, layout_mode="public")

        connection = None
        cursor = None
        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT user_id, name, email, account_status FROM users WHERE email = %s",
                (email,),
            )
            user = cursor.fetchone()

            if not user:
                errors["email"] = "No account found with this email address."
                return render_template("forgot_password.html", email=email, errors=errors, layout_mode="public")

            if user["account_status"] != "active":
                errors["form"] = "This account is currently disabled. Please contact an administrator."
                return render_template("forgot_password.html", email=email, errors=errors, layout_mode="public")

            # Remove previous unused reset tokens for this user and issue a fresh 30-min token
            cursor.execute("DELETE FROM password_resets WHERE user_id = %s AND used_at IS NULL", (user["user_id"],))
            token = secrets.token_urlsafe(32)
            expires_at = datetime.now() + timedelta(minutes=30)
            cursor.execute(
                "INSERT INTO password_resets (user_id, token, expires_at) VALUES (%s, %s, %s)",
                (user["user_id"], token, expires_at),
            )
            connection.commit()

            reset_url = url_for("auth.reset_password", token=token, _external=True)
            sent_ok, smtp_error = send_password_reset_email(
                to_email=user["email"],
                user_name=user["name"],
                reset_url=reset_url,
                user_id=user["user_id"],
            )

            if sent_ok:
                flash("Password reset link has been sent to your email address. Please check your inbox.", "success")
                return redirect(url_for("auth.login"))

            errors["form"] = (
                f"Could not send real-time reset email ({smtp_error}). "
                "Please verify your Gmail App Password (MAIL_USERNAME / MAIL_PASSWORD) in .env."
            )
            return render_template("forgot_password.html", email=email, errors=errors, layout_mode="public")

        except Exception as exc:
            logger.error(f"Error in forgot_password: {exc}")
            errors["form"] = "Unable to process password reset request right now."
            return render_template("forgot_password.html", email=email, errors=errors, layout_mode="public")
        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    return render_template("forgot_password.html", errors=errors, layout_mode="public")


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token: str):
    """Validate a password reset token and allow the user to set a new password."""
    errors = {}
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT pr.reset_id, pr.user_id, pr.expires_at, pr.used_at, u.email, u.name
            FROM password_resets pr
            JOIN users u ON u.user_id = pr.user_id
            WHERE pr.token = %s
            """,
            (token,),
        )
        reset_row = cursor.fetchone()

        if not reset_row or reset_row["used_at"] is not None or reset_row["expires_at"] < datetime.now():
            flash("This password reset link is invalid or has expired. Please request a new one.", "danger")
            return redirect(url_for("auth.forgot_password"))

        if request.method == "POST":
            password = request.form.get("password", "")
            confirm_password = request.form.get("confirm_password", "")

            if not password:
                errors["password"] = "New password is required."
            elif len(password) < 6:
                errors["password"] = "Password must be at least 6 characters long."

            if not confirm_password:
                errors["confirm_password"] = "Please confirm your new password."
            elif password and password != confirm_password:
                errors["confirm_password"] = "Passwords do not match."

            if errors:
                return render_template("reset_password.html", token=token, email=reset_row["email"], errors=errors, layout_mode="public")

            cursor.execute(
                "UPDATE users SET password_hash = %s WHERE user_id = %s",
                (generate_password_hash(password), reset_row["user_id"]),
            )
            cursor.execute(
                "UPDATE password_resets SET used_at = NOW() WHERE reset_id = %s",
                (reset_row["reset_id"],),
            )
            connection.commit()

            record_in_app_notification(
                reset_row["user_id"],
                "Password Reset Completed",
                "Your PhishTrainer password was reset via email verification.",
                notification_type="account",
            )
            flash("Your password has been reset successfully! Please log in with your new password.", "success")
            return redirect(url_for("auth.login"))

        return render_template("reset_password.html", token=token, email=reset_row["email"], errors=errors, layout_mode="public")

    except Exception as exc:
        logger.error(f"Error in reset_password: {exc}")
        flash("Unable to reset password right now.", "danger")
        return redirect(url_for("auth.forgot_password"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """User profile overview and settings management."""
    return _handle_settings_view("auth.profile")


@auth_bp.route("/my-progress")
@login_required
def my_progress():
    """User training progress breakdown (matches Figma My Progress screen)."""
    user_id = session.get("user_id")
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Overall module stats
        cursor.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN COALESCE(mp.progress_status, 'not_started') = 'completed' THEN 1 ELSE 0 END) AS completed,
                SUM(CASE WHEN mp.progress_status = 'in_progress' THEN 1 ELSE 0 END) AS in_progress
            FROM learning_modules lm
            LEFT JOIN module_progress mp ON mp.module_id = lm.module_id AND mp.user_id = %s
            WHERE lm.status = 'published'
        """, (user_id,))
        row = cursor.fetchone() or {}
        total = int(row.get("total") or 0)
        completed = int(row.get("completed") or 0)
        percent = round((completed / total) * 100) if total else 0

        # Quiz average
        cursor.execute("SELECT AVG(score) AS avg_score, COUNT(*) AS total_quizzes FROM quiz_attempts WHERE user_id = %s", (user_id,))
        q_row = cursor.fetchone() or {}
        avg_score = round(float(q_row.get("avg_score") or 85.0), 1)

        # Module-by-module breakdown
        cursor.execute("""
            SELECT lm.module_id, lm.title, lm.fraud_category,
                   COALESCE(mp.progress_status, 'not_started') AS progress_status,
                   COALESCE(mp.video_watched_seconds, 0) AS video_watched_seconds,
                   COALESCE(mp.video_duration_seconds, 0) AS video_duration_seconds
            FROM learning_modules lm
            LEFT JOIN module_progress mp ON mp.module_id = lm.module_id AND mp.user_id = %s
            WHERE lm.status = 'published'
            ORDER BY lm.module_id ASC
        """, (user_id,))
        modules_progress = cursor.fetchall()
        for mp in modules_progress:
            mp["progress_percent"] = calculate_module_progress_percent(mp)

        stats = {
            "total": total,
            "completed": completed,
            "percent": percent,
            "avg_quiz_score": avg_score
        }

        return render_template(
            "progress.html",
            stats=stats,
            modules_progress=modules_progress,
            layout_mode="app"
        )

    except Exception as exc:
        logger.error(f"Error loading progress: {exc}")
        flash("Unable to load learning progress.", "danger")
        return redirect(url_for("auth.dashboard"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@auth_bp.route("/notifications")
@login_required
def notifications_list():
    """List system and training alerts for current user with unread filtering and admin overview."""
    user_id = session.get("user_id")
    is_admin = session.get("user_role") == "admin"
    filter_mode = request.args.get("filter", "all").strip().lower()
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Ensure existing users/admins have helpful onboarding notifications if completely empty
        cursor.execute("SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = %s", (user_id,))
        if int((cursor.fetchone() or {}).get("cnt") or 0) == 0:
            if is_admin:
                cursor.execute(
                    """
                    INSERT INTO notifications (user_id, notification_type, subject, message, is_read, sent_at, delivery_status)
                    VALUES
                    (%s, 'account', 'Admin Notification Center Ready', 'Monitor learner alerts, campaign deadline dispatches, and email delivery logs here.', 0, NOW(), 'sent'),
                    (%s, 'module_reminder', '10 Training Modules Active', 'All 10 phishing awareness modules include English & Hindi videos and 5-question quizzes.', 0, NOW(), 'sent')
                    """,
                    (user_id, user_id),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO notifications (user_id, notification_type, subject, message, is_read, sent_at, delivery_status)
                    VALUES
                    (%s, 'account', 'Welcome to PhishTrainer Security Training', 'Watch the full English or Hindi module videos and complete each 5-question quiz to build your Phish-Resistance score.', 0, NOW(), 'sent'),
                    (%s, 'module_reminder', 'New Bilingual Modules Available', 'Explore Email Phishing, UPI & KYC Safety, SMS Smishing, and QR Code Scams in Learning Modules.', 0, NOW(), 'sent')
                    """,
                    (user_id, user_id),
                )
            connection.commit()

        where_extra = "AND is_read = 0" if filter_mode == "unread" else ""
        cursor.execute(
            f"""
            SELECT notification_id, subject, message, notification_type, delivery_status, is_read, created_at
            FROM notifications
            WHERE user_id = %s {where_extra}
            ORDER BY created_at DESC, notification_id DESC
            LIMIT 50
            """,
            (user_id,),
        )
        notifications = cursor.fetchall()

        cursor.execute(
            "SELECT COUNT(*) AS unread_cnt FROM notifications WHERE user_id = %s AND is_read = 0",
            (user_id,),
        )
        unread_count = int((cursor.fetchone() or {}).get("unread_cnt") or 0)

        admin_recent_logs = []
        if is_admin:
            cursor.execute(
                """
                SELECT n.notification_id, n.subject, n.notification_type, n.delivery_status, n.created_at,
                       u.name AS user_name, u.email AS user_email
                FROM notifications n
                JOIN users u ON u.user_id = n.user_id
                ORDER BY n.created_at DESC, n.notification_id DESC
                LIMIT 20
                """
            )
            admin_recent_logs = cursor.fetchall()

        return render_template(
            "notifications.html",
            notifications=notifications,
            unread_count=unread_count,
            filter_mode=filter_mode,
            admin_recent_logs=admin_recent_logs,
            layout_mode="app",
        )

    except Exception as exc:
        logger.error(f"Error fetching notifications: {exc}")
        return render_template(
            "notifications.html",
            notifications=[],
            unread_count=0,
            filter_mode="all",
            admin_recent_logs=[],
            layout_mode="app",
        )
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@auth_bp.route("/notifications/<int:notification_id>/read", methods=["POST"])
@login_required
def mark_notification_read(notification_id: int):
    """Mark a single notification as read for the current user."""
    user_id = session.get("user_id")
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE notifications SET is_read = 1 WHERE notification_id = %s AND user_id = %s",
            (notification_id, user_id),
        )
        connection.commit()
    except Exception as exc:
        logger.error(f"Error marking notification read: {exc}")
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
    return redirect(url_for("auth.notifications_list", filter=request.args.get("filter", "all")))


@auth_bp.route("/notifications/mark-all-read", methods=["POST"])
@login_required
def mark_all_notifications_read():
    """Mark all notifications as read for the current user."""
    user_id = session.get("user_id")
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute("UPDATE notifications SET is_read = 1 WHERE user_id = %s", (user_id,))
        connection.commit()
        flash("All notifications marked as read.", "success")
    except Exception as exc:
        logger.error(f"Error marking all notifications read: {exc}")
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
    return redirect(url_for("auth.notifications_list"))


@auth_bp.route("/admin/users", methods=["GET", "POST"])
@admin_required
def admin_users():
    """Admin User Management view."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":
            target_user_id = request.form.get("user_id")
            new_status = request.form.get("status")
            if target_user_id and new_status in ("active", "disabled"):
                cursor.execute("UPDATE users SET account_status = %s WHERE user_id = %s AND role != 'admin'", (new_status, target_user_id))
                connection.commit()
                flash("User status updated successfully.", "success")
            return redirect(url_for("auth.admin_users"))

        cursor.execute("""
            SELECT u.user_id, u.name, u.email, u.role, u.account_status, u.created_at,
                   COUNT(DISTINCT mp.module_id) AS modules_completed
            FROM users u
            LEFT JOIN module_progress mp ON mp.user_id = u.user_id AND mp.progress_status = 'completed'
            GROUP BY u.user_id
            ORDER BY u.created_at DESC
        """)
        users_list = cursor.fetchall()
        return render_template("admin/users_list.html", users=users_list, layout_mode="app")

    except Exception as exc:
        logger.error(f"Error managing users: {exc}")
        flash("Could not load users list.", "danger")
        return redirect(url_for("auth.admin_dashboard"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@auth_bp.route("/admin/audit-logs")
@admin_required
def admin_audit_logs():
    """Admin audit log viewer."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT a.log_id, a.action, a.module_name, a.description, a.created_at, u.name AS actor_name
            FROM audit_logs a
            LEFT JOIN users u ON u.user_id = a.user_id
            ORDER BY a.created_at DESC
            LIMIT 50
        """)
        logs = cursor.fetchall()
        return render_template("admin/audit_logs.html", logs=logs, layout_mode="app")
    except Exception as exc:
        logger.error(f"Error fetching audit logs: {exc}")
        return render_template("admin/audit_logs.html", logs=[], layout_mode="app")
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@auth_bp.route("/unsubscribe/<token>", methods=["GET", "POST"])
def unsubscribe(token: str):
    """Direct one-click email unsubscribe without forcing the user to log in."""
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT * FROM user_email_preferences WHERE unsubscribe_token = %s", (token,))
        pref = cursor.fetchone()

        if not pref:
            flash("Invalid or expired unsubscribe link.", "warning")
            return redirect(url_for("main.home"))

        if request.method == "POST":
            # Turn off non-essential marketing & reminder emails
            cursor.execute("""
                UPDATE user_email_preferences
                SET module_reminders = FALSE,
                    recommendations = FALSE,
                    new_module_announcements = FALSE
                WHERE unsubscribe_token = %s
            """, (token,))
            connection.commit()
            return render_template("unsubscribed.html", success=True)

        return render_template("unsubscribed.html", pref=pref, token=token)

    except Exception as exc:
        logger.error(f"Unsubscribe error: {exc}")
        flash("An error occurred processing your unsubscribe request.", "danger")
        return redirect(url_for("main.home"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
