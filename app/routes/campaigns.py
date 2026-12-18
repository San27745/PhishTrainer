import logging
from datetime import datetime
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session, current_app
)
from app.db import get_db_connection
from app.decorators import login_required, admin_required
from app.utils.modules import log_audit, FRAUD_CATEGORY_MAP
from app.utils.mailer import send_campaign_assigned_email, send_campaign_deadline_email

logger = logging.getLogger("phishtrainer.campaigns")
campaigns_bp = Blueprint("campaigns", __name__)


# --- Learner Campaigns Views ---

@campaigns_bp.route("/my-campaigns")
@login_required
def my_campaigns():
    """Display active, upcoming, and completed campaigns assigned to the current user."""
    if session.get("user_role") == "admin":
        return redirect(url_for("campaigns.admin_campaigns"))

    user_id = session.get("user_id")
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT ca.assignment_id, ca.assignment_status, ca.assigned_at, ca.completed_at,
                   c.campaign_id, c.campaign_name, c.description, c.start_at, c.deadline_at, c.campaign_status,
                   lm.title AS module_title, lm.slug AS module_slug, lm.fraud_category, lm.estimated_minutes
            FROM campaign_assignments ca
            JOIN campaigns c ON c.campaign_id = ca.campaign_id
            JOIN learning_modules lm ON lm.module_id = c.module_id
            WHERE ca.user_id = %s
            ORDER BY
                CASE ca.assignment_status
                    WHEN 'assigned' THEN 0
                    WHEN 'in_progress' THEN 1
                    WHEN 'overdue' THEN 2
                    ELSE 3
                END,
                c.deadline_at ASC
            """,
            (user_id,)
        )
        assignments = cursor.fetchall()

        now = datetime.now()
        for a in assignments:
            if a["assignment_status"] in ("assigned", "in_progress") and a["deadline_at"] < now:
                a["assignment_status"] = "overdue"

        return render_template("campaigns/my_campaigns.html", assignments=assignments, category_map=FRAUD_CATEGORY_MAP, now=now)

    except Exception as exc:
        logger.error(f"Error in my_campaigns: {exc}")
        flash("Could not load your training campaigns.", "danger")
        return redirect(url_for("auth.dashboard"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@campaigns_bp.route("/campaigns/<int:campaign_id>/start")
@login_required
def start_campaign(campaign_id: int):
    """Mark assigned campaign as in_progress and forward learner directly to the target module."""
    user_id = session.get("user_id")
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT ca.assignment_id, ca.assignment_status, c.deadline_at, lm.slug AS module_slug
            FROM campaign_assignments ca
            JOIN campaigns c ON c.campaign_id = ca.campaign_id
            JOIN learning_modules lm ON lm.module_id = c.module_id
            WHERE ca.campaign_id = %s AND ca.user_id = %s
            """,
            (campaign_id, user_id)
        )
        item = cursor.fetchone()

        if not item:
            flash("Campaign assignment not found.", "warning")
            return redirect(url_for("campaigns.my_campaigns"))

        if item["assignment_status"] == "assigned":
            cursor.execute(
                "UPDATE campaign_assignments SET assignment_status = 'in_progress' WHERE assignment_id = %s",
                (item["assignment_id"],)
            )
            connection.commit()

        return redirect(url_for("modules.detail", slug=item["module_slug"]))

    except Exception as exc:
        logger.error(f"Error starting campaign #{campaign_id}: {exc}")
        flash("Could not start campaign.", "danger")
        return redirect(url_for("campaigns.my_campaigns"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# --- Administrator Campaign Management ---

@campaigns_bp.route("/admin/campaigns")
@admin_required
def admin_campaigns():
    """List all security simulation campaigns and enrollment progress."""
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT c.*, lm.title AS module_title, u.name AS creator_name,
                   COUNT(ca.assignment_id) AS total_assigned,
                   SUM(CASE WHEN ca.assignment_status = 'completed' THEN 1 ELSE 0 END) AS completed_count,
                   SUM(CASE WHEN ca.assignment_status = 'in_progress' THEN 1 ELSE 0 END) AS in_progress_count
            FROM campaigns c
            JOIN learning_modules lm ON lm.module_id = c.module_id
            LEFT JOIN users u ON u.user_id = c.created_by
            LEFT JOIN campaign_assignments ca ON ca.campaign_id = c.campaign_id
            GROUP BY c.campaign_id
            ORDER BY c.created_at DESC
            """
        )
        campaigns_list = cursor.fetchall()
        return render_template("admin/campaigns_list.html", campaigns=campaigns_list, now=datetime.now())

    except Exception as exc:
        logger.error(f"Error in admin_campaigns: {exc}")
        flash("Could not load campaigns.", "danger")
        return redirect(url_for("auth.admin_dashboard"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@campaigns_bp.route("/admin/campaigns/new", methods=["GET", "POST"])
@admin_required
def admin_create_campaign():
    """Create a new training campaign and enroll target active users."""
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT module_id, title FROM learning_modules WHERE status = 'published' ORDER BY title ASC")
        modules = cursor.fetchall()

        cursor.execute("SELECT user_id, name, email FROM users WHERE role = 'user' AND account_status = 'active' ORDER BY name ASC")
        users = cursor.fetchall()

        if request.method == "POST":
            name = request.form.get("campaign_name", "").strip()
            desc = request.form.get("description", "").strip()
            module_id = request.form.get("module_id")
            start_at_str = request.form.get("start_at", "").strip()
            deadline_at_str = request.form.get("deadline_at", "").strip()
            status = request.form.get("campaign_status", "active").strip()
            selected_users = request.form.getlist("user_ids")
            enroll_all = request.form.get("enroll_all") == "1"
            notify_users = request.form.get("notify_users") == "1"

            if not name or not module_id or not start_at_str or not deadline_at_str:
                flash("Campaign name, module, start time, and deadline are required.", "danger")
                return render_template("admin/campaign_form.html", modules=modules, users=users)

            start_at = datetime.fromisoformat(start_at_str)
            deadline_at = datetime.fromisoformat(deadline_at_str)

            if deadline_at <= start_at:
                flash("Deadline must be after the start date and time.", "danger")
                return render_template("admin/campaign_form.html", modules=modules, users=users)

            cursor.execute(
                """
                INSERT INTO campaigns (campaign_name, description, module_id, start_at, deadline_at, campaign_status, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (name, desc or None, module_id, start_at, deadline_at, status, session.get("user_id"))
            )
            campaign_id = cursor.lastrowid
            log_audit(cursor, session.get("user_id"), "CAMPAIGN_CREATED", "campaigns", f"Created campaign #{campaign_id}: {name}")

            # Assign users
            if enroll_all:
                user_ids_to_assign = [u["user_id"] for u in users]
            else:
                user_ids_to_assign = [int(uid) for uid in selected_users if uid.isdigit()]

            enrolled_count = 0
            app_obj = current_app._get_current_object()

            for uid in user_ids_to_assign:
                cursor.execute(
                    """
                    INSERT IGNORE INTO campaign_assignments (campaign_id, user_id, assignment_status)
                    VALUES (%s, %s, 'assigned')
                    """,
                    (campaign_id, uid)
                )
                enrolled_count += 1

            connection.commit()

            # Email notifications
            if notify_users and status in ("active", "published"):
                cursor.execute(
                    """
                    SELECT u.user_id, u.name, u.email, p.unsubscribe_token
                    FROM users u
                    LEFT JOIN user_email_preferences p ON p.user_id = u.user_id
                    WHERE u.user_id IN ({}) AND (p.campaign_notifications IS NULL OR p.campaign_notifications = TRUE)
                    """.format(",".join(["%s"] * len(user_ids_to_assign))),
                    tuple(user_ids_to_assign)
                )
                notify_targets = cursor.fetchall()
                campaign_url = url_for("campaigns.my_campaigns", _external=True)
                deadline_str = deadline_at.strftime("%d %b %Y, %I:%M %p")

                for tgt in notify_targets:
                    send_campaign_assigned_email(
                        to_email=tgt["email"],
                        user_name=tgt["name"],
                        campaign_name=name,
                        deadline_str=deadline_str,
                        campaign_url=campaign_url,
                        unsubscribe_token=tgt.get("unsubscribe_token"),
                        user_id=tgt["user_id"],
                        app=app_obj
                    )

            flash(f"Campaign '{name}' created with {enrolled_count} user assignment(s).", "success")
            return redirect(url_for("campaigns.admin_campaigns"))

        return render_template("admin/campaign_form.html", modules=modules, users=users)

    except Exception as exc:
        logger.error(f"Error creating campaign: {exc}")
        flash("Could not create campaign.", "danger")
        return redirect(url_for("campaigns.admin_campaigns"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@campaigns_bp.route("/admin/campaigns/send-reminders", methods=["POST"])
@admin_required
def admin_send_deadline_reminders():
    """Trigger automated deadline reminder notices for uncompleted campaign participants."""
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        # Find active campaigns ending within 72 hours with unfinished participants
        cursor.execute(
            """
            SELECT ca.assignment_id, ca.user_id, u.name AS user_name, u.email, p.unsubscribe_token,
                   c.campaign_name, c.deadline_at, TIMESTAMPDIFF(HOUR, NOW(), c.deadline_at) AS hours_left
            FROM campaign_assignments ca
            JOIN campaigns c ON c.campaign_id = ca.campaign_id
            JOIN users u ON u.user_id = ca.user_id
            LEFT JOIN user_email_preferences p ON p.user_id = u.user_id
            WHERE c.campaign_status = 'active'
              AND ca.assignment_status IN ('assigned', 'in_progress')
              AND c.deadline_at > NOW()
              AND c.deadline_at <= DATE_ADD(NOW(), INTERVAL 72 HOUR)
              AND (p.campaign_notifications IS NULL OR p.campaign_notifications = TRUE)
            """
        )
        due_participants = cursor.fetchall()
        app_obj = current_app._get_current_object()
        campaign_url = url_for("campaigns.my_campaigns", _external=True)

        sent = 0
        for p in due_participants:
            send_campaign_deadline_email(
                to_email=p["email"],
                user_name=p["user_name"],
                campaign_name=p["campaign_name"],
                deadline_str=p["deadline_at"].strftime("%d %b %Y, %I:%M %p"),
                hours_left=max(1, int(p["hours_left"])),
                campaign_url=campaign_url,
                unsubscribe_token=p.get("unsubscribe_token"),
                user_id=p["user_id"],
                app=app_obj
            )
            sent += 1

        flash(f"Dispatched deadline reminders to {sent} pending participant(s).", "success")
        return redirect(url_for("campaigns.admin_campaigns"))

    except Exception as exc:
        logger.error(f"Error dispatching reminders: {exc}")
        flash("Could not send campaign reminders.", "danger")
        return redirect(url_for("campaigns.admin_campaigns"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@campaigns_bp.route("/admin/campaigns/<int:campaign_id>")
@admin_required
def admin_campaign_detail(campaign_id: int):
    """View participant progress and status details for a specific campaign."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT c.*, lm.title AS module_title, lm.slug AS module_slug
            FROM campaigns c
            JOIN learning_modules lm ON lm.module_id = c.module_id
            WHERE c.campaign_id = %s
            """,
            (campaign_id,),
        )
        campaign = cursor.fetchone()
        if not campaign:
            flash("Campaign not found.", "warning")
            return redirect(url_for("campaigns.admin_campaigns"))

        cursor.execute(
            """
            SELECT ca.assignment_id, ca.assignment_status, ca.assigned_at, ca.completed_at,
                   u.user_id, u.name AS user_name, u.email AS user_email
            FROM campaign_assignments ca
            JOIN users u ON u.user_id = ca.user_id
            WHERE ca.campaign_id = %s
            ORDER BY
                CASE ca.assignment_status
                    WHEN 'completed' THEN 2
                    WHEN 'in_progress' THEN 1
                    ELSE 0
                END,
                u.name ASC
            """,
            (campaign_id,),
        )
        participants = cursor.fetchall()
        now = datetime.now()
        for p in participants:
            if p["assignment_status"] in ("assigned", "in_progress") and campaign["deadline_at"] < now:
                p["assignment_status"] = "overdue"

        return render_template(
            "admin/campaign_detail.html",
            campaign=campaign,
            participants=participants,
            now=now,
            layout_mode="app",
        )
    except Exception as exc:
        logger.error(f"Error viewing campaign #{campaign_id}: {exc}")
        flash("Could not load campaign details.", "danger")
        return redirect(url_for("campaigns.admin_campaigns"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@campaigns_bp.route("/admin/campaigns/<int:campaign_id>/status", methods=["POST"])
@admin_required
def admin_update_campaign_status(campaign_id: int):
    """Update a campaign's status (active, completed, cancelled)."""
    new_status = request.form.get("status", "").strip()
    if new_status not in ("active", "completed", "cancelled"):
        flash("Invalid campaign status.", "danger")
        return redirect(url_for("campaigns.admin_campaigns"))

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE campaigns SET campaign_status = %s WHERE campaign_id = %s",
            (new_status, campaign_id),
        )
        log_audit(cursor, session.get("user_id"), "CAMPAIGN_STATUS_UPDATED", "campaigns", f"Campaign #{campaign_id} -> {new_status}")
        connection.commit()
        flash(f"Campaign status updated to {new_status}.", "success")
    except Exception as exc:
        logger.error(f"Error updating campaign #{campaign_id} status: {exc}")
        flash("Could not update campaign status.", "danger")
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()
    return redirect(url_for("campaigns.admin_campaigns"))
