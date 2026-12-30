import logging
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session, current_app, jsonify
)
from mysql.connector import IntegrityError
from app.db import get_db_connection
from app.decorators import login_required, admin_required
from app.utils.mailer import send_new_module_announcement_email, record_in_app_notification
from app.utils.modules import (
    FRAUD_CATEGORIES,
    FRAUD_CATEGORY_MAP,
    FRAUD_CATEGORY_BADGES,
    VISIBILITY_OPTIONS,
    VISIBILITY_MAP,
    STATUS_OPTIONS,
    STATUS_MAP,
    generate_unique_slug,
    extract_youtube_video_id,
    extract_youtube_embed_url,
    get_youtube_thumbnail_url,
    get_module_subtitles,
    calculate_module_progress_percent,
    validate_module_input,
    format_learning_content,
    log_audit,
)

logger = logging.getLogger("phishtrainer.modules")
modules_bp = Blueprint("modules", __name__)


def _notify_subscribed_users(cursor, module_title: str, category_key: str, slug: str):
    """Queue announcement emails for active users opted in to new module notifications."""
    cursor.execute(
        """
        SELECT u.user_id, u.name, u.email, p.unsubscribe_token
        FROM users u
        JOIN user_email_preferences p ON p.user_id = u.user_id
        WHERE u.account_status = 'active'
          AND p.new_module_announcements = TRUE
        """
    )
    recipients = cursor.fetchall()
    if not recipients:
        return 0

    module_url = url_for("modules.detail", slug=slug, _external=True)
    category_label = FRAUD_CATEGORY_MAP.get(category_key, category_key)
    app_obj = current_app._get_current_object()

    for user in recipients:
        send_new_module_announcement_email(
            to_email=user["email"],
            user_name=user["name"],
            module_title=module_title,
            category_name=category_label,
            module_url=module_url,
            unsubscribe_token=user["unsubscribe_token"],
            user_id=user["user_id"],
            app=app_obj,
        )
    return len(recipients)


@modules_bp.route("/modules")
def catalog():
    """Public and authenticated learning module catalog with search, filtering, and progress."""
    if session.get("user_role") == "admin":
        return redirect(url_for("modules.admin_list"))

    user_id = session.get("user_id")
    selected_category = request.args.get("category", "").strip()
    search_query = request.args.get("q", "").strip()
    progress_filter = request.args.get("progress", "").strip()

    if selected_category and selected_category not in FRAUD_CATEGORY_MAP:
        selected_category = ""

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        where_clauses = ["lm.status = 'published'"]
        params = []

        if not user_id:
            where_clauses.append("lm.visibility = 'public'")

        if selected_category:
            where_clauses.append("lm.fraud_category = %s")
            params.append(selected_category)

        if search_query:
            where_clauses.append("(lm.title LIKE %s OR lm.short_description LIKE %s)")
            like_term = f"%{search_query}%"
            params.extend([like_term, like_term])

        where_sql = " AND ".join(where_clauses)

        if user_id:
            sql = f"""
                SELECT lm.module_id, lm.title, lm.slug, lm.fraud_category,
                       lm.short_description, lm.youtube_url, lm.estimated_minutes,
                       lm.visibility, lm.created_at,
                       COALESCE(mp.progress_status, 'not_started') AS progress_status,
                       COALESCE(mp.video_completed, 0) AS video_completed,
                       COALESCE(mp.video_watched_seconds, 0) AS video_watched_seconds,
                       COALESCE(mp.video_duration_seconds, 0) AS video_duration_seconds,
                       mp.started_at, mp.completed_at, mp.last_accessed_at
                FROM learning_modules lm
                LEFT JOIN module_progress mp
                       ON mp.module_id = lm.module_id AND mp.user_id = %s
                WHERE {where_sql}
                ORDER BY lm.created_at DESC, lm.module_id DESC
            """
            cursor.execute(sql, [user_id] + params)
        else:
            sql = f"""
                SELECT lm.module_id, lm.title, lm.slug, lm.fraud_category,
                       lm.short_description, lm.youtube_url, lm.estimated_minutes,
                       lm.visibility, lm.created_at,
                       'not_started' AS progress_status,
                       0 AS video_completed,
                       0 AS video_watched_seconds,
                       0 AS video_duration_seconds,
                       NULL AS started_at, NULL AS completed_at, NULL AS last_accessed_at
                FROM learning_modules lm
                WHERE {where_sql}
                ORDER BY lm.created_at DESC, lm.module_id DESC
            """
            cursor.execute(sql, params)

        modules = cursor.fetchall()
        for mod in modules:
            mod["progress_percent"] = calculate_module_progress_percent(mod)

        if user_id and progress_filter in ("not_started", "in_progress", "completed"):
            modules = [m for m in modules if m["progress_status"] == progress_filter]

        # Overall progress summary for authenticated users
        summary = {"total": 0, "completed": 0, "in_progress": 0, "not_started": 0, "percent": 0}
        registered_locked_count = 0

        if user_id:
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
            stats = cursor.fetchone() or {}
            total = int(stats.get("total") or 0)
            completed = int(stats.get("completed") or 0)
            in_progress = int(stats.get("in_progress") or 0)
            summary = {
                "total": total,
                "completed": completed,
                "in_progress": in_progress,
                "not_started": max(0, total - completed - in_progress),
                "percent": round((completed / total) * 100) if total else 0,
            }
        else:
            cursor.execute(
                """
                SELECT COUNT(*) AS locked_count
                FROM learning_modules
                WHERE status = 'published' AND visibility = 'registered'
                """
            )
            row = cursor.fetchone() or {}
            registered_locked_count = int(row.get("locked_count") or 0)

        return render_template(
            "modules/catalog.html",
            modules=modules,
            categories=FRAUD_CATEGORIES,
            category_map=FRAUD_CATEGORY_MAP,
            category_badges=FRAUD_CATEGORY_BADGES,
            selected_category=selected_category,
            search_query=search_query,
            progress_filter=progress_filter,
            summary=summary,
            registered_locked_count=registered_locked_count,
        )

    except Exception as exc:
        logger.error(f"Error loading module catalog: {exc}")
        flash("Unable to load learning modules right now.", "danger")
        return redirect(url_for("main.home"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@modules_bp.route("/modules/<slug>")
def detail(slug: str):
    """Display a learning module and automatically track 'in_progress' for signed-in users."""
    user_id = session.get("user_id")
    is_admin = session.get("user_role") == "admin"

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT lm.*, u.name AS author_name
            FROM learning_modules lm
            LEFT JOIN users u ON u.user_id = lm.created_by
            WHERE lm.slug = %s
            """,
            (slug,),
        )
        module = cursor.fetchone()

        if not module:
            flash("Learning module not found.", "warning")
            return redirect(url_for("modules.catalog"))

        if module["status"] != "published" and not is_admin:
            flash("This learning module is not currently available.", "warning")
            return redirect(url_for("modules.catalog"))

        if module["visibility"] == "registered" and not user_id:
            flash("Please log in to access this member-only learning module.", "warning")
            return redirect(url_for("auth.login", next=request.path))

        progress = None
        if user_id and not is_admin and module["status"] == "published":
            cursor.execute(
                """
                INSERT INTO module_progress (user_id, module_id, progress_status, started_at, last_accessed_at)
                VALUES (%s, %s, 'in_progress', NOW(), NOW())
                ON DUPLICATE KEY UPDATE
                    progress_status = IF(progress_status = 'not_started', 'in_progress', progress_status),
                    started_at = COALESCE(started_at, NOW()),
                    last_accessed_at = NOW()
                """,
                (user_id, module["module_id"]),
            )
            connection.commit()

            cursor.execute(
                """
                SELECT progress_status, video_completed, video_watched_seconds,
                       video_duration_seconds, started_at, completed_at, last_accessed_at
                FROM module_progress
                WHERE user_id = %s AND module_id = %s
                """,
                (user_id, module["module_id"]),
            )
            progress = cursor.fetchone()
            if progress:
                progress["progress_percent"] = calculate_module_progress_percent(progress)

        # Fetch up to 3 related published modules in the same category
        rel_visibility = "" if user_id else "AND visibility = 'public'"
        cursor.execute(
            f"""
            SELECT module_id, title, slug, estimated_minutes, visibility
            FROM learning_modules
            WHERE status = 'published'
              AND fraud_category = %s
              AND module_id != %s
              {rel_visibility}
            ORDER BY created_at DESC
            LIMIT 3
            """,
            (module["fraud_category"], module["module_id"]),
        )
        related_modules = cursor.fetchall()

        youtube_video_id = extract_youtube_video_id(module.get("youtube_url"))
        youtube_video_id_hindi = extract_youtube_video_id(module.get("youtube_url_hindi"))
        embed_url = extract_youtube_embed_url(module.get("youtube_url"))
        embed_url_hindi = extract_youtube_embed_url(module.get("youtube_url_hindi"))
        thumbnail_url = get_youtube_thumbnail_url(module.get("youtube_url"))
        thumbnail_url_hindi = get_youtube_thumbnail_url(module.get("youtube_url_hindi"))
        bilingual_subtitles = get_module_subtitles(module["slug"])

        preferred_language = "en"
        if user_id:
            cursor.execute(
                "SELECT preferred_language FROM user_email_preferences WHERE user_id = %s",
                (user_id,),
            )
            pref_row = cursor.fetchone()
            if pref_row and pref_row.get("preferred_language") in ("en", "hi"):
                preferred_language = pref_row["preferred_language"]

        rendered_content = format_learning_content(module.get("learning_content", ""))

        return render_template(
            "modules/detail.html",
            module=module,
            progress=progress,
            youtube_video_id=youtube_video_id,
            youtube_video_id_hindi=youtube_video_id_hindi,
            embed_url=embed_url,
            embed_url_hindi=embed_url_hindi,
            thumbnail_url=thumbnail_url,
            thumbnail_url_hindi=thumbnail_url_hindi,
            preferred_language=preferred_language,
            bilingual_subtitles=bilingual_subtitles,
            rendered_content=rendered_content,
            related_modules=related_modules,
            category_map=FRAUD_CATEGORY_MAP,
            category_badges=FRAUD_CATEGORY_BADGES,
        )

    except Exception as exc:
        logger.error(f"Error loading module '{slug}': {exc}")
        flash("Unable to load the selected learning module.", "danger")
        return redirect(url_for("modules.catalog"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@modules_bp.route("/modules/<slug>/video-progress", methods=["POST"])
@login_required
def update_video_progress(slug: str):
    """Record watched video duration and mark module complete once the full video is watched."""
    if session.get("user_role") == "admin":
        return jsonify({"ok": False, "error": "Admins do not record learner progress."}), 403

    user_id = session.get("user_id")
    payload = request.get_json(silent=True) or {}

    try:
        watched_seconds = max(0, int(float(payload.get("watched_seconds", 0))))
        duration_seconds = max(0, int(float(payload.get("duration_seconds", 0))))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "Invalid video timestamps."}), 400

    completed_flag = bool(payload.get("completed"))

    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT module_id, title, status, youtube_url FROM learning_modules WHERE slug = %s",
            (slug,),
        )
        module = cursor.fetchone()
        if not module or module["status"] != "published":
            return jsonify({"ok": False, "error": "Module not found or unavailable."}), 404

        cursor.execute(
            """
            SELECT progress_status, video_completed, video_watched_seconds, video_duration_seconds
            FROM module_progress
            WHERE user_id = %s AND module_id = %s
            """,
            (user_id, module["module_id"]),
        )
        existing = cursor.fetchone() or {}

        prev_watched = int(existing.get("video_watched_seconds") or 0)
        prev_duration = int(existing.get("video_duration_seconds") or 0)
        prev_completed = int(existing.get("video_completed") or 0)

        new_watched = max(prev_watched, watched_seconds)
        new_duration = max(prev_duration, duration_seconds)

        # Verify full watch: user must have reached near the end of the real duration
        full_watch_verified = (
            completed_flag
            and new_duration > 0
            and new_watched >= max(1, new_duration - 3)
        )
        video_completed = 1 if (prev_completed or full_watch_verified) else 0
        new_status = "completed" if video_completed else (existing.get("progress_status") or "in_progress")
        if new_status == "not_started":
            new_status = "in_progress"

        if video_completed:
            cursor.execute(
                """
                INSERT INTO module_progress
                (user_id, module_id, progress_status, video_completed, video_watched_seconds, video_duration_seconds,
                 started_at, completed_at, last_accessed_at)
                VALUES (%s, %s, 'completed', 1, %s, %s, NOW(), NOW(), NOW())
                ON DUPLICATE KEY UPDATE
                    progress_status = 'completed',
                    video_completed = 1,
                    video_watched_seconds = GREATEST(video_watched_seconds, VALUES(video_watched_seconds)),
                    video_duration_seconds = GREATEST(video_duration_seconds, VALUES(video_duration_seconds)),
                    started_at = COALESCE(started_at, NOW()),
                    completed_at = COALESCE(completed_at, NOW()),
                    last_accessed_at = NOW()
                """,
                (user_id, module["module_id"], new_watched, new_duration),
            )
            cursor.execute(
                """
                UPDATE campaign_assignments ca
                JOIN campaigns c ON c.campaign_id = ca.campaign_id
                SET ca.assignment_status = 'completed', ca.completed_at = NOW()
                WHERE ca.user_id = %s AND c.module_id = %s AND ca.assignment_status != 'completed'
                """,
                (user_id, module["module_id"]),
            )
        else:
            cursor.execute(
                """
                INSERT INTO module_progress
                (user_id, module_id, progress_status, video_completed, video_watched_seconds, video_duration_seconds,
                 started_at, last_accessed_at)
                VALUES (%s, %s, %s, 0, %s, %s, NOW(), NOW())
                ON DUPLICATE KEY UPDATE
                    progress_status = IF(progress_status = 'not_started', 'in_progress', progress_status),
                    video_watched_seconds = GREATEST(video_watched_seconds, VALUES(video_watched_seconds)),
                    video_duration_seconds = GREATEST(video_duration_seconds, VALUES(video_duration_seconds)),
                    started_at = COALESCE(started_at, NOW()),
                    last_accessed_at = NOW()
                """,
                (user_id, module["module_id"], new_status, new_watched, new_duration),
            )

        connection.commit()
        if video_completed and not prev_completed:
            record_in_app_notification(
                user_id,
                f"Module Completed: {module['title']}",
                f"You watched the full educational video and completed '{module['title']}'. Try the 5-question quiz to boost your score!",
                notification_type="completion",
            )
        progress_percent = calculate_module_progress_percent({
            "progress_status": new_status,
            "video_watched_seconds": new_watched,
            "video_duration_seconds": new_duration,
        })
        return jsonify({
            "ok": True,
            "video_completed": bool(video_completed),
            "progress_status": new_status,
            "progress_percent": progress_percent,
            "watched_seconds": new_watched,
            "duration_seconds": new_duration,
        }), 200
    except Exception as exc:
        logger.error(f"Error recording video progress for '{slug}': {exc}")
        return jsonify({"ok": False, "error": "Unable to save video progress."}), 500
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@modules_bp.route("/modules/<slug>/progress", methods=["POST"])
@login_required
def update_progress(slug: str):
    """Mark a published module as completed or reopen it as in_progress."""
    if session.get("user_role") == "admin":
        flash("Administrators manage modules and do not record learner progress.", "info")
        return redirect(url_for("modules.admin_list"))

    user_id = session.get("user_id")
    action = request.form.get("action", "complete").strip()

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT module_id, title, status, youtube_url FROM learning_modules WHERE slug = %s",
            (slug,),
        )
        module = cursor.fetchone()

        if not module or module["status"] != "published":
            flash("Learning module not found or unavailable.", "warning")
            return redirect(url_for("modules.catalog"))

        if action == "reopen":
            cursor.execute(
                """
                INSERT INTO module_progress (user_id, module_id, progress_status, started_at, completed_at, last_accessed_at)
                VALUES (%s, %s, 'in_progress', NOW(), NULL, NOW())
                ON DUPLICATE KEY UPDATE
                    progress_status = 'in_progress',
                    started_at = COALESCE(started_at, NOW()),
                    completed_at = NULL,
                    last_accessed_at = NOW()
                """,
                (user_id, module["module_id"]),
            )
            connection.commit()
            flash(f"'{module['title']}' reopened as In Progress.", "info")
        else:
            has_video = bool(extract_youtube_video_id(module.get("youtube_url")))
            if has_video:
                cursor.execute(
                    "SELECT video_completed FROM module_progress WHERE user_id = %s AND module_id = %s",
                    (user_id, module["module_id"]),
                )
                prog_row = cursor.fetchone() or {}
                if not prog_row.get("video_completed"):
                    flash(
                        "Please watch the full educational video without skipping to complete this module.",
                        "warning",
                    )
                    return redirect(url_for("modules.detail", slug=slug))

            cursor.execute(
                """
                INSERT INTO module_progress (user_id, module_id, progress_status, started_at, completed_at, last_accessed_at)
                VALUES (%s, %s, 'completed', NOW(), NOW(), NOW())
                ON DUPLICATE KEY UPDATE
                    progress_status = 'completed',
                    started_at = COALESCE(started_at, NOW()),
                    completed_at = NOW(),
                    last_accessed_at = NOW()
                """,
                (user_id, module["module_id"]),
            )
            # Update any active campaign assignments for this module
            cursor.execute(
                """
                UPDATE campaign_assignments ca
                JOIN campaigns c ON c.campaign_id = ca.campaign_id
                SET ca.assignment_status = 'completed', ca.completed_at = NOW()
                WHERE ca.user_id = %s AND c.module_id = %s AND ca.assignment_status != 'completed'
                """,
                (user_id, module["module_id"]),
            )
            connection.commit()
            flash(f"Great work! You completed '{module['title']}'.", "success")

        return redirect(url_for("modules.detail", slug=slug))

    except Exception as exc:
        logger.error(f"Error updating progress for '{slug}': {exc}")
        flash("Could not update your module progress. Please try again.", "danger")
        return redirect(url_for("modules.detail", slug=slug))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# --- Administrator Module Management ---


@modules_bp.route("/admin/modules")
@admin_required
def admin_list():
    """Admin view listing all learning modules with status filters and learner statistics."""
    status_filter = request.args.get("status", "").strip()
    category_filter = request.args.get("category", "").strip()
    search_query = request.args.get("q", "").strip()

    if status_filter not in STATUS_MAP:
        status_filter = ""
    if category_filter not in FRAUD_CATEGORY_MAP:
        category_filter = ""

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        where_clauses = ["1=1"]
        params = []

        if status_filter:
            where_clauses.append("lm.status = %s")
            params.append(status_filter)

        if category_filter:
            where_clauses.append("lm.fraud_category = %s")
            params.append(category_filter)

        if search_query:
            where_clauses.append("(lm.title LIKE %s OR lm.slug LIKE %s)")
            like_term = f"%{search_query}%"
            params.extend([like_term, like_term])

        where_sql = " AND ".join(where_clauses)

        cursor.execute(
            f"""
            SELECT lm.module_id, lm.title, lm.slug, lm.fraud_category,
                   lm.estimated_minutes, lm.visibility, lm.status,
                   lm.created_at, lm.updated_at,
                   u.name AS author_name,
                   SUM(CASE WHEN mp.progress_status = 'in_progress' THEN 1 ELSE 0 END) AS in_progress_count,
                   SUM(CASE WHEN mp.progress_status = 'completed' THEN 1 ELSE 0 END) AS completed_count
            FROM learning_modules lm
            LEFT JOIN users u ON u.user_id = lm.created_by
            LEFT JOIN module_progress mp ON mp.module_id = lm.module_id
            WHERE {where_sql}
            GROUP BY lm.module_id
            ORDER BY lm.updated_at DESC, lm.module_id DESC
            """,
            params,
        )
        modules = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN status = 'published' THEN 1 ELSE 0 END) AS published,
                SUM(CASE WHEN status = 'draft' THEN 1 ELSE 0 END) AS draft,
                SUM(CASE WHEN status = 'archived' THEN 1 ELSE 0 END) AS archived
            FROM learning_modules
            """
        )
        counts = cursor.fetchone() or {}

        return render_template(
            "admin/modules_list.html",
            modules=modules,
            counts={
                "total": int(counts.get("total") or 0),
                "published": int(counts.get("published") or 0),
                "draft": int(counts.get("draft") or 0),
                "archived": int(counts.get("archived") or 0),
            },
            categories=FRAUD_CATEGORIES,
            category_map=FRAUD_CATEGORY_MAP,
            category_badges=FRAUD_CATEGORY_BADGES,
            status_options=STATUS_OPTIONS,
            status_filter=status_filter,
            category_filter=category_filter,
            search_query=search_query,
        )

    except Exception as exc:
        logger.error(f"Error loading admin module list: {exc}")
        flash("Could not load admin module list.", "danger")
        return redirect(url_for("auth.admin_dashboard"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@modules_bp.route("/admin/modules/new", methods=["GET", "POST"])
@admin_required
def admin_create():
    """Create a new learning module."""
    if request.method == "POST":
        is_valid, errors, cleaned = validate_module_input(request.form)
        notify_users = request.form.get("notify_users") == "1"

        if not is_valid:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "admin/module_form.html",
                mode="create",
                form_data=request.form,
                categories=FRAUD_CATEGORIES,
                visibility_options=VISIBILITY_OPTIONS,
                status_options=STATUS_OPTIONS,
            )

        connection = None
        cursor = None

        try:
            connection = get_db_connection()
            cursor = connection.cursor(dictionary=True)

            slug = generate_unique_slug(cursor, cleaned["slug_source"])

            cursor.execute(
                """
                INSERT INTO learning_modules
                (title, slug, fraud_category, short_description, learning_content,
                 youtube_url, youtube_url_hindi, estimated_minutes, visibility, status, created_by)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    cleaned["title"],
                    slug,
                    cleaned["fraud_category"],
                    cleaned["short_description"],
                    cleaned["learning_content"],
                    cleaned["youtube_url"],
                    cleaned["youtube_url_hindi"],
                    cleaned["estimated_minutes"],
                    cleaned["visibility"],
                    cleaned["status"],
                    session.get("user_id"),
                ),
            )
            new_id = cursor.lastrowid
            log_audit(
                cursor,
                session.get("user_id"),
                "MODULE_CREATED",
                "learning_modules",
                f"Created module #{new_id}: {cleaned['title']} ({cleaned['status']})",
            )
            connection.commit()

            notified = 0
            if cleaned["status"] == "published" and notify_users:
                notified = _notify_subscribed_users(
                    cursor, cleaned["title"], cleaned["fraud_category"], slug
                )

            msg = f"Learning module '{cleaned['title']}' created successfully."
            if notified:
                msg += f" Announcement queued for {notified} subscribed user(s)."
            flash(msg, "success")
            return redirect(url_for("modules.admin_list"))

        except Exception as exc:
            logger.error(f"Error creating module: {exc}")
            flash("An error occurred while creating the module.", "danger")
            return render_template(
                "admin/module_form.html",
                mode="create",
                form_data=request.form,
                categories=FRAUD_CATEGORIES,
                visibility_options=VISIBILITY_OPTIONS,
                status_options=STATUS_OPTIONS,
            )

        finally:
            if cursor:
                cursor.close()
            if connection and connection.is_connected():
                connection.close()

    return render_template(
        "admin/module_form.html",
        mode="create",
        form_data={"visibility": "public", "status": "draft", "estimated_minutes": "10"},
        categories=FRAUD_CATEGORIES,
        visibility_options=VISIBILITY_OPTIONS,
        status_options=STATUS_OPTIONS,
    )


@modules_bp.route("/admin/modules/<int:module_id>/edit", methods=["GET", "POST"])
@admin_required
def admin_edit(module_id: int):
    """Edit an existing learning module."""
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT * FROM learning_modules WHERE module_id = %s", (module_id,))
        existing = cursor.fetchone()

        if not existing:
            flash("Learning module not found.", "warning")
            return redirect(url_for("modules.admin_list"))

        if request.method == "POST":
            is_valid, errors, cleaned = validate_module_input(request.form)
            notify_users = request.form.get("notify_users") == "1"

            if not is_valid:
                for err in errors:
                    flash(err, "danger")
                return render_template(
                    "admin/module_form.html",
                    mode="edit",
                    module_id=module_id,
                    form_data=request.form,
                    categories=FRAUD_CATEGORIES,
                    visibility_options=VISIBILITY_OPTIONS,
                    status_options=STATUS_OPTIONS,
                )

            slug = generate_unique_slug(
                cursor, cleaned["slug_source"], exclude_module_id=module_id
            )

            cursor.execute(
                """
                UPDATE learning_modules
                SET title = %s,
                    slug = %s,
                    fraud_category = %s,
                    short_description = %s,
                    learning_content = %s,
                    youtube_url = %s,
                    youtube_url_hindi = %s,
                    estimated_minutes = %s,
                    visibility = %s,
                    status = %s
                WHERE module_id = %s
                """,
                (
                    cleaned["title"],
                    slug,
                    cleaned["fraud_category"],
                    cleaned["short_description"],
                    cleaned["learning_content"],
                    cleaned["youtube_url"],
                    cleaned["youtube_url_hindi"],
                    cleaned["estimated_minutes"],
                    cleaned["visibility"],
                    cleaned["status"],
                    module_id,
                ),
            )
            log_audit(
                cursor,
                session.get("user_id"),
                "MODULE_UPDATED",
                "learning_modules",
                f"Updated module #{module_id}: {cleaned['title']} ({cleaned['status']})",
            )
            connection.commit()

            notified = 0
            if (
                existing["status"] != "published"
                and cleaned["status"] == "published"
                and notify_users
            ):
                notified = _notify_subscribed_users(
                    cursor, cleaned["title"], cleaned["fraud_category"], slug
                )

            msg = f"Learning module '{cleaned['title']}' updated."
            if notified:
                msg += f" Announcement queued for {notified} subscribed user(s)."
            flash(msg, "success")
            return redirect(url_for("modules.admin_list"))

        return render_template(
            "admin/module_form.html",
            mode="edit",
            module_id=module_id,
            form_data=existing,
            categories=FRAUD_CATEGORIES,
            visibility_options=VISIBILITY_OPTIONS,
            status_options=STATUS_OPTIONS,
        )

    except Exception as exc:
        logger.error(f"Error editing module #{module_id}: {exc}")
        flash("An error occurred while updating the module.", "danger")
        return redirect(url_for("modules.admin_list"))

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@modules_bp.route("/admin/modules/<int:module_id>/status", methods=["POST"])
@admin_required
def admin_change_status(module_id: int):
    """Quickly transition a module between draft, published, and archived."""
    new_status = request.form.get("status", "").strip()
    if new_status not in STATUS_MAP:
        flash("Invalid status requested.", "danger")
        return redirect(url_for("modules.admin_list"))

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT module_id, title, status FROM learning_modules WHERE module_id = %s",
            (module_id,),
        )
        module = cursor.fetchone()
        if not module:
            flash("Learning module not found.", "warning")
            return redirect(url_for("modules.admin_list"))

        cursor.execute(
            "UPDATE learning_modules SET status = %s WHERE module_id = %s",
            (new_status, module_id),
        )
        log_audit(
            cursor,
            session.get("user_id"),
            "MODULE_STATUS_CHANGED",
            "learning_modules",
            f"Module #{module_id} ({module['title']}): {module['status']} -> {new_status}",
        )
        connection.commit()
        flash(f"'{module['title']}' status changed to {STATUS_MAP[new_status]}.", "success")

    except Exception as exc:
        logger.error(f"Error changing status for module #{module_id}: {exc}")
        flash("Could not update module status.", "danger")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    return redirect(url_for("modules.admin_list"))


@modules_bp.route("/admin/modules/<int:module_id>/delete", methods=["POST"])
@admin_required
def admin_delete(module_id: int):
    """Delete a learning module if no dependent campaigns block deletion."""
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT module_id, title FROM learning_modules WHERE module_id = %s",
            (module_id,),
        )
        module = cursor.fetchone()
        if not module:
            flash("Learning module not found.", "warning")
            return redirect(url_for("modules.admin_list"))

        cursor.execute("DELETE FROM learning_modules WHERE module_id = %s", (module_id,))
        log_audit(
            cursor,
            session.get("user_id"),
            "MODULE_DELETED",
            "learning_modules",
            f"Deleted module #{module_id}: {module['title']}",
        )
        connection.commit()
        flash(f"Module '{module['title']}' deleted.", "success")

    except IntegrityError:
        flash(
            "This module cannot be deleted because it is referenced by an active or historical campaign. Archive it instead.",
            "warning",
        )
    except Exception as exc:
        logger.error(f"Error deleting module #{module_id}: {exc}")
        flash("Could not delete the module.", "danger")

    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    return redirect(url_for("modules.admin_list"))
