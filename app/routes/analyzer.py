import logging
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session
)
from app.db import get_db_connection
from app.decorators import login_required, admin_required
from app.utils.analyzer import redact_sensitive_info, analyze_content
from app.utils.modules import FRAUD_CATEGORY_MAP, FRAUD_CATEGORY_BADGES, log_audit

logger = logging.getLogger("phishtrainer.analyzer")
analyzer_bp = Blueprint("analyzer", __name__)


# --- Learner / User Analyzer Routes ---

@analyzer_bp.route("/analyzer", methods=["GET", "POST"])
@login_required
def submit_analysis():
    """Allow users to submit suspicious URLs, SMS texts, or emails for automated threat evaluation."""
    user_id = session.get("user_id")
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":
            submitted_type = request.form.get("submitted_type", "message_text").strip()
            raw_content = request.form.get("content", "").strip()

            if submitted_type not in ("url", "message_text", "email_text"):
                flash("Invalid submission type.", "danger")
                return redirect(url_for("analyzer.submit_analysis"))

            if not raw_content or len(raw_content) < 5:
                flash("Please enter meaningful content to analyze (at least 5 characters).", "danger")
                return render_template("analyzer/submit.html", submitted_type=submitted_type, content=raw_content)

            # 1. PII Redaction
            redacted_content = redact_sensitive_info(raw_content)

            # 2. Heuristics & Pattern Evaluation
            top_cat, risk_level, confidence, explanation = analyze_content(submitted_type, raw_content)

            # 3. Record in content_analyses
            cursor.execute(
                """
                INSERT INTO content_analyses
                (user_id, submitted_type, submitted_content_redacted, predicted_category, risk_level, confidence, explanation, provider_name, analysis_status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'PhishTrainer-Heuristics-Engine', 'completed')
                """,
                (user_id, submitted_type, redacted_content, top_cat, risk_level, confidence, explanation)
            )
            analysis_id = cursor.lastrowid
            connection.commit()

            return redirect(url_for("analyzer.view_analysis", analysis_id=analysis_id))

        # Fetch user's recent analyses
        cursor.execute(
            """
            SELECT analysis_id, submitted_type, predicted_category, risk_level, confidence, created_at
            FROM content_analyses
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT 10
            """,
            (user_id,)
        )
        recent_analyses = cursor.fetchall()

        return render_template(
            "analyzer/submit.html",
            recent_analyses=recent_analyses,
            category_map=FRAUD_CATEGORY_MAP,
            category_badges=FRAUD_CATEGORY_BADGES
        )

    except Exception as exc:
        logger.error(f"Error in submit_analysis: {exc}")
        flash("Unable to process threat analysis right now.", "danger")
        return redirect(url_for("auth.dashboard"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@analyzer_bp.route("/analyzer/<int:analysis_id>")
@login_required
def view_analysis(analysis_id: int):
    """View analysis report and threat breakdown."""
    user_id = session.get("user_id")
    is_admin = session.get("user_role") == "admin"
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT * FROM content_analyses WHERE analysis_id = %s", (analysis_id,))
        item = cursor.fetchone()

        if not item or (item["user_id"] != user_id and not is_admin):
            flash("Analysis record not found.", "warning")
            return redirect(url_for("analyzer.submit_analysis"))

        # Check if already reported
        cursor.execute("SELECT report_id, review_status FROM user_reports WHERE analysis_id = %s", (analysis_id,))
        report = cursor.fetchone()

        return render_template(
            "analyzer/result.html",
            analysis=item,
            report=report,
            category_map=FRAUD_CATEGORY_MAP,
            category_badges=FRAUD_CATEGORY_BADGES
        )

    except Exception as exc:
        logger.error(f"Error loading analysis #{analysis_id}: {exc}")
        flash("Could not load analysis details.", "danger")
        return redirect(url_for("analyzer.submit_analysis"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@analyzer_bp.route("/analyzer/<int:analysis_id>/report", methods=["POST"])
@login_required
def report_analysis(analysis_id: int):
    """Submit a user incident report linked to a suspicious content analysis."""
    user_id = session.get("user_id")
    description = request.form.get("report_description", "").strip()
    connection = None
    cursor = None

    if not description:
        flash("Please provide details for your incident report.", "warning")
        return redirect(url_for("analyzer.view_analysis", analysis_id=analysis_id))

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT analysis_id, predicted_category FROM content_analyses WHERE analysis_id = %s AND user_id = %s", (analysis_id, user_id))
        item = cursor.fetchone()
        if not item:
            flash("Analysis not found.", "warning")
            return redirect(url_for("analyzer.submit_analysis"))

        cursor.execute(
            """
            INSERT INTO user_reports (user_id, analysis_id, report_category, report_description, review_status)
            VALUES (%s, %s, %s, %s, 'pending')
            """,
            (user_id, analysis_id, item["predicted_category"], description)
        )
        connection.commit()
        flash("Incident report submitted to administrators for review.", "success")
        return redirect(url_for("analyzer.view_analysis", analysis_id=analysis_id))

    except Exception as exc:
        logger.error(f"Error creating report: {exc}")
        flash("Could not submit incident report.", "danger")
        return redirect(url_for("analyzer.view_analysis", analysis_id=analysis_id))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@analyzer_bp.route("/reports/new", methods=["GET", "POST"])
@login_required
def create_direct_report():
    """Allow users to directly submit an incident report (with or without an automated analysis)."""
    user_id = session.get("user_id")
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        if request.method == "POST":
            report_category = request.form.get("report_category", "other").strip()
            description = request.form.get("report_description", "").strip()
            suspicious_content = request.form.get("suspicious_content", "").strip()

            if not description:
                flash("Please describe the suspicious incident.", "warning")
                return render_template("analyzer/new_report.html", categories=FRAUD_CATEGORY_MAP)

            analysis_id = None
            if suspicious_content:
                redacted = redact_sensitive_info(suspicious_content)
                top_cat, risk_level, confidence, explanation = analyze_content("message_text", suspicious_content)
                cursor.execute(
                    """
                    INSERT INTO content_analyses
                    (user_id, submitted_type, submitted_content_redacted, predicted_category, risk_level, confidence, explanation, provider_name, analysis_status)
                    VALUES (%s, 'message_text', %s, %s, %s, %s, %s, 'PhishTrainer-Heuristics-Engine', 'completed')
                    """,
                    (user_id, redacted, top_cat, risk_level, confidence, explanation)
                )
                analysis_id = cursor.lastrowid

            cursor.execute(
                """
                INSERT INTO user_reports (user_id, analysis_id, report_category, report_description, review_status)
                VALUES (%s, %s, %s, %s, 'pending')
                """,
                (user_id, analysis_id, report_category, description)
            )
            connection.commit()
            flash("Incident report submitted successfully to administrators.", "success")
            return redirect(url_for("analyzer.my_reports"))

        return render_template("analyzer/new_report.html", categories=FRAUD_CATEGORY_MAP)

    except Exception as exc:
        logger.error(f"Error creating direct report: {exc}")
        flash("Could not submit incident report.", "danger")
        return redirect(url_for("analyzer.submit_analysis"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@analyzer_bp.route("/my-reports")
@login_required
def my_reports():
    """Allow users to view all incident reports they have submitted and check review statuses."""
    user_id = session.get("user_id")
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT ur.*, ca.risk_level, ca.predicted_category, ca.submitted_content_redacted
            FROM user_reports ur
            LEFT JOIN content_analyses ca ON ca.analysis_id = ur.analysis_id
            WHERE ur.user_id = %s
            ORDER BY ur.created_at DESC
            """,
            (user_id,)
        )
        reports = cursor.fetchall()
        return render_template("analyzer/my_reports.html", reports=reports, category_map=FRAUD_CATEGORY_MAP)
    except Exception as exc:
        logger.error(f"Error loading my_reports: {exc}")
        flash("Could not load your incident reports.", "danger")
        return redirect(url_for("auth.dashboard"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# --- Administrator Incident Report Review Routes ---

@analyzer_bp.route("/admin/reports")
@admin_required
def admin_reports():
    """Admin view to review user-reported suspicious phishing content."""
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT ur.*, u.name AS user_name, u.email AS user_email,
                   ca.submitted_type, ca.risk_level, ca.submitted_content_redacted
            FROM user_reports ur
            JOIN users u ON u.user_id = ur.user_id
            LEFT JOIN content_analyses ca ON ca.analysis_id = ur.analysis_id
            ORDER BY ur.created_at DESC
            """
        )
        reports = cursor.fetchall()
        return render_template("admin/reports_list.html", reports=reports)

    except Exception as exc:
        logger.error(f"Error loading admin reports: {exc}")
        flash("Could not load user reports.", "danger")
        return redirect(url_for("auth.admin_dashboard"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@analyzer_bp.route("/admin/reports/<int:report_id>/update", methods=["POST"])
@admin_required
def admin_update_report(report_id: int):
    """Admin updates report status and adds notes."""
    review_status = request.form.get("review_status", "reviewed").strip()
    admin_notes = request.form.get("admin_notes", "").strip()
    connection = None
    cursor = None

    if review_status not in ("pending", "reviewed", "closed"):
        review_status = "reviewed"

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            UPDATE user_reports
            SET review_status = %s, admin_notes = %s
            WHERE report_id = %s
            """,
            (review_status, admin_notes or None, report_id)
        )
        log_audit(cursor, session.get("user_id"), "REPORT_REVIEWED", "user_reports", f"Report #{report_id} status updated to {review_status}")
        connection.commit()
        flash(f"Report #{report_id} updated.", "success")
    except Exception as exc:
        logger.error(f"Error updating report #{report_id}: {exc}")
        flash("Could not update report.", "danger")
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    return redirect(url_for("analyzer.admin_reports"))
