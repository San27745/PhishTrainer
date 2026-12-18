import logging
from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash, session
)
from app.db import get_db_connection
from app.decorators import login_required, admin_required
from app.utils.modules import FRAUD_CATEGORY_MAP, FRAUD_CATEGORY_BADGES, extract_youtube_video_id, log_audit

logger = logging.getLogger("phishtrainer.quizzes")
quizzes_bp = Blueprint("quizzes", __name__)


# --- Learner Assessment Routes ---

@quizzes_bp.route("/modules/<slug>/quiz", methods=["GET", "POST"])
@login_required
def take_quiz(slug: str):
    """Deliver module quiz questions and evaluate user submission."""
    if session.get("user_role") == "admin":
        flash("Administrators manage quizzes and do not take learner assessments.", "info")
        return redirect(url_for("modules.admin_list"))

    user_id = session.get("user_id")
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT module_id, title, slug, fraud_category, youtube_url, status FROM learning_modules WHERE slug = %s", (slug,))
        module = cursor.fetchone()

        if not module or module["status"] != "published":
            flash("Quiz is not available for this module.", "warning")
            return redirect(url_for("modules.catalog"))

        module_id = module["module_id"]

        cursor.execute(
            """
            SELECT question_id, question_text, option_a, option_b, option_c, option_d, correct_option, explanation
            FROM quiz_questions
            WHERE module_id = %s
            ORDER BY question_id ASC
            """,
            (module_id,)
        )
        questions = cursor.fetchall()

        if not questions:
            flash(f"No quiz questions have been added yet for '{module['title']}'.", "info")
            return redirect(url_for("modules.detail", slug=slug))

        # Check existing attempts
        cursor.execute(
            """
            SELECT attempt_id, score, total_questions, correct_answers, attempted_at
            FROM quiz_attempts
            WHERE user_id = %s AND module_id = %s
            ORDER BY attempted_at DESC
            LIMIT 1
            """,
            (user_id, module_id)
        )
        last_attempt = cursor.fetchone()

        if request.method == "POST":
            total_q = len(questions)
            correct_count = 0
            results = []

            for q in questions:
                qid = str(q["question_id"])
                user_selected = request.form.get(f"q_{qid}", "").strip().upper()
                is_correct = (user_selected == q["correct_option"])
                if is_correct:
                    correct_count += 1
                results.append({
                    "question_id": q["question_id"],
                    "question_text": q["question_text"],
                    "selected": user_selected,
                    "correct": q["correct_option"],
                    "is_correct": is_correct,
                    "explanation": q["explanation"],
                    "options": {
                        "A": q["option_a"],
                        "B": q["option_b"],
                        "C": q["option_c"],
                        "D": q["option_d"]
                    }
                })

            score_percent = round((correct_count / total_q) * 100, 2)

            # Insert attempt record
            cursor.execute(
                """
                INSERT INTO quiz_attempts (user_id, module_id, score, total_questions, correct_answers)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (user_id, module_id, score_percent, total_q, correct_count)
            )

            # Complete module on >= 60% ONLY if the full module video is watched (when module has a video)
            has_video = bool(extract_youtube_video_id(module.get("youtube_url")))
            video_completed = True
            if has_video:
                cursor.execute(
                    "SELECT video_completed FROM module_progress WHERE user_id = %s AND module_id = %s",
                    (user_id, module_id),
                )
                vp_row = cursor.fetchone() or {}
                video_completed = bool(vp_row.get("video_completed"))

            video_required_pending = (score_percent >= 60.0 and has_video and not video_completed)

            if score_percent >= 60.0 and video_completed:
                cursor.execute(
                    """
                    INSERT INTO module_progress (user_id, module_id, progress_status, started_at, completed_at, last_accessed_at)
                    VALUES (%s, %s, 'completed', NOW(), NOW(), NOW())
                    ON DUPLICATE KEY UPDATE
                        progress_status = 'completed',
                        completed_at = COALESCE(completed_at, NOW()),
                        last_accessed_at = NOW()
                    """,
                    (user_id, module_id)
                )
                # Mark linked campaign assignment completed
                cursor.execute(
                    """
                    UPDATE campaign_assignments ca
                    JOIN campaigns c ON c.campaign_id = ca.campaign_id
                    SET ca.assignment_status = 'completed', ca.completed_at = NOW()
                    WHERE ca.user_id = %s AND c.module_id = %s AND ca.assignment_status != 'completed'
                    """,
                    (user_id, module_id)
                )

            connection.commit()

            return render_template(
                "quizzes/quiz_results.html",
                module=module,
                score=score_percent,
                correct_count=correct_count,
                total_questions=total_q,
                results=results,
                passed=(score_percent >= 60.0),
                video_required_pending=video_required_pending,
            )

        return render_template(
            "quizzes/take_quiz.html",
            module=module,
            questions=questions,
            last_attempt=last_attempt
        )

    except Exception as exc:
        logger.error(f"Error handling quiz for '{slug}': {exc}")
        flash("Unable to load the quiz right now.", "danger")
        return redirect(url_for("modules.detail", slug=slug))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


# --- Admin Quiz Management ---

@quizzes_bp.route("/admin/modules/<int:module_id>/questions", methods=["GET", "POST"])
@admin_required
def admin_module_questions(module_id: int):
    """Admin view to inspect and add multiple-choice questions to a learning module."""
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("SELECT module_id, title, slug, fraud_category FROM learning_modules WHERE module_id = %s", (module_id,))
        module = cursor.fetchone()
        if not module:
            flash("Learning module not found.", "warning")
            return redirect(url_for("modules.admin_list"))

        if request.method == "POST":
            question_text = request.form.get("question_text", "").strip()
            opt_a = request.form.get("option_a", "").strip()
            opt_b = request.form.get("option_b", "").strip()
            opt_c = request.form.get("option_c", "").strip()
            opt_d = request.form.get("option_d", "").strip()
            correct = request.form.get("correct_option", "").strip().upper()
            explanation = request.form.get("explanation", "").strip()

            if not question_text or not opt_a or not opt_b or not opt_c or not opt_d or correct not in ("A", "B", "C", "D"):
                flash("All question fields and correct option are required.", "danger")
            else:
                cursor.execute(
                    """
                    INSERT INTO quiz_questions (module_id, question_text, option_a, option_b, option_c, option_d, correct_option, explanation)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (module_id, question_text, opt_a, opt_b, opt_c, opt_d, correct, explanation or None)
                )
                log_audit(cursor, session.get("user_id"), "QUIZ_QUESTION_ADDED", "quiz_questions", f"Added question to module #{module_id}")
                connection.commit()
                flash("Quiz question added successfully.", "success")
                return redirect(url_for("quizzes.admin_module_questions", module_id=module_id))

        cursor.execute("SELECT * FROM quiz_questions WHERE module_id = %s ORDER BY question_id ASC", (module_id,))
        questions = cursor.fetchall()

        return render_template("admin/module_questions.html", module=module, questions=questions)
    except Exception as exc:
        logger.error(f"Error managing questions for module #{module_id}: {exc}")
        flash("Could not load quiz questions.", "danger")
        return redirect(url_for("modules.admin_list"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@quizzes_bp.route("/admin/questions/<int:question_id>/delete", methods=["POST"])
@admin_required
def admin_delete_question(question_id: int):
    """Delete a quiz question."""
    module_id = request.form.get("module_id")
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)
        cursor.execute("DELETE FROM quiz_questions WHERE question_id = %s", (question_id,))
        log_audit(cursor, session.get("user_id"), "QUIZ_QUESTION_DELETED", "quiz_questions", f"Deleted question #{question_id}")
        connection.commit()
        flash("Quiz question removed.", "success")
    except Exception as exc:
        logger.error(f"Error deleting question #{question_id}: {exc}")
        flash("Failed to delete question.", "danger")
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

    if module_id:
        return redirect(url_for("quizzes.admin_module_questions", module_id=module_id))
    return redirect(url_for("modules.admin_list"))


@quizzes_bp.route("/quizzes")
@login_required
def my_quizzes():
    """Learner Quizzes list showing available and completed assessments."""
    user_id = session.get("user_id")
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT lm.module_id, lm.title, lm.slug, lm.fraud_category,
                   COUNT(qq.question_id) AS question_count,
                   MAX(qa.score) AS highest_score,
                   COUNT(qa.attempt_id) AS attempts_count
            FROM learning_modules lm
            LEFT JOIN quiz_questions qq ON qq.module_id = lm.module_id
            LEFT JOIN quiz_attempts qa ON qa.module_id = lm.module_id AND qa.user_id = %s
            WHERE lm.status = 'published'
            GROUP BY lm.module_id
            ORDER BY lm.module_id ASC
        """, (user_id,))
        quizzes = cursor.fetchall()
        return render_template("quizzes/catalog.html", quizzes=quizzes, layout_mode="app", category_map=FRAUD_CATEGORY_MAP)
    except Exception as exc:
        logger.error(f"Error fetching quizzes catalog: {exc}")
        flash("Could not load quizzes.", "danger")
        return redirect(url_for("auth.dashboard"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@quizzes_bp.route("/admin/quizzes")
@admin_required
def admin_quizzes():
    """Admin Quiz Management list."""
    connection = None
    cursor = None
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT lm.module_id, lm.title, lm.slug, lm.fraud_category, lm.status,
                   COUNT(DISTINCT qq.question_id) AS question_count,
                   COUNT(DISTINCT qa.attempt_id) AS total_attempts,
                   AVG(qa.score) AS avg_score
            FROM learning_modules lm
            LEFT JOIN quiz_questions qq ON qq.module_id = lm.module_id
            LEFT JOIN quiz_attempts qa ON qa.module_id = lm.module_id
            GROUP BY lm.module_id
            ORDER BY lm.module_id ASC
        """)
        quizzes = cursor.fetchall()
        return render_template("admin/quizzes_list.html", quizzes=quizzes, layout_mode="app", category_map=FRAUD_CATEGORY_MAP)
    except Exception as exc:
        logger.error(f"Error fetching admin quizzes list: {exc}")
        flash("Could not load admin quizzes.", "danger")
        return redirect(url_for("auth.admin_dashboard"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()


@quizzes_bp.route("/admin/quizzes/new", methods=["GET", "POST"])
@admin_required
def admin_create_quiz():
    """Admin view to create a new quiz (with at least 5 questions) for a learning module."""
    connection = None
    cursor = None
    selected_module_id = request.args.get("module_id", "")

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute("""
            SELECT lm.module_id, lm.title, lm.fraud_category, lm.status,
                   COUNT(qq.question_id) AS question_count
            FROM learning_modules lm
            LEFT JOIN quiz_questions qq ON qq.module_id = lm.module_id
            GROUP BY lm.module_id
            ORDER BY COUNT(qq.question_id) ASC, lm.module_id ASC
        """)
        modules_list = cursor.fetchall()
        module_counts = {str(m["module_id"]): int(m["question_count"] or 0) for m in modules_list}

        if request.method == "POST":
            module_id_raw = (request.form.get("module_id") or "").strip()
            selected_module_id = module_id_raw
            q_texts = request.form.getlist("question_text[]")
            opt_as = request.form.getlist("option_a[]")
            opt_bs = request.form.getlist("option_b[]")
            opt_cs = request.form.getlist("option_c[]")
            opt_ds = request.form.getlist("option_d[]")
            corrects = request.form.getlist("correct_option[]")
            explanations = request.form.getlist("explanation[]")

            submitted_questions = []
            row_count = max(len(q_texts), len(opt_as), len(opt_bs), len(opt_cs), len(opt_ds), len(corrects), 5)
            errors = []

            for idx in range(row_count):
                qt = (q_texts[idx] if idx < len(q_texts) else "").strip()
                oa = (opt_as[idx] if idx < len(opt_as) else "").strip()
                ob = (opt_bs[idx] if idx < len(opt_bs) else "").strip()
                oc = (opt_cs[idx] if idx < len(opt_cs) else "").strip()
                od = (opt_ds[idx] if idx < len(opt_ds) else "").strip()
                corr = (corrects[idx] if idx < len(corrects) else "A").strip().upper()
                exp = (explanations[idx] if idx < len(explanations) else "").strip()

                submitted_questions.append({
                    "question_text": qt,
                    "option_a": oa,
                    "option_b": ob,
                    "option_c": oc,
                    "option_d": od,
                    "correct_option": corr if corr in ("A", "B", "C", "D") else "A",
                    "explanation": exp,
                })

            if module_id_raw not in module_counts:
                errors.append("Please select a valid learning module for this quiz.")

            non_empty_questions = [
                q for q in submitted_questions
                if q["question_text"] or q["option_a"] or q["option_b"] or q["option_c"] or q["option_d"]
            ]

            for i, q in enumerate(non_empty_questions, start=1):
                if not (q["question_text"] and q["option_a"] and q["option_b"] and q["option_c"] and q["option_d"]):
                    errors.append(f"Question {i}: Please fill in the question text and all 4 options (A, B, C, D).")

            existing_cnt = module_counts.get(module_id_raw, 0)
            if existing_cnt + len(non_empty_questions) < 5:
                errors.append(
                    f"Each quiz must have at least 5 questions (currently {existing_cnt} existing + {len(non_empty_questions)} new)."
                )

            if errors:
                return render_template(
                    "admin/quiz_create.html",
                    modules=modules_list,
                    selected_module_id=selected_module_id,
                    questions_draft=submitted_questions if len(submitted_questions) >= 5 else submitted_questions + [{} for _ in range(5 - len(submitted_questions))],
                    errors=errors,
                    category_map=FRAUD_CATEGORY_MAP,
                    layout_mode="app",
                )

            module_id_int = int(module_id_raw)
            for q in non_empty_questions:
                cursor.execute(
                    """
                    INSERT INTO quiz_questions
                    (module_id, question_text, option_a, option_b, option_c, option_d, correct_option, explanation)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        module_id_int,
                        q["question_text"],
                        q["option_a"],
                        q["option_b"],
                        q["option_c"],
                        q["option_d"],
                        q["correct_option"],
                        q["explanation"] or None,
                    ),
                )

            log_audit(
                cursor,
                session.get("user_id"),
                "QUIZ_CREATED",
                "quiz_questions",
                f"Added {len(non_empty_questions)} quiz question(s) to module #{module_id_int}",
            )
            connection.commit()
            flash(f"Quiz saved successfully with {len(non_empty_questions)} question(s)!", "success")
            return redirect(url_for("quizzes.admin_module_questions", module_id=module_id_int))

        return render_template(
            "admin/quiz_create.html",
            modules=modules_list,
            selected_module_id=selected_module_id,
            questions_draft=[{} for _ in range(5)],
            errors=[],
            category_map=FRAUD_CATEGORY_MAP,
            layout_mode="app",
        )
    except Exception as exc:
        logger.error(f"Error creating new quiz: {exc}")
        flash("Could not create quiz.", "danger")
        return redirect(url_for("quizzes.admin_quizzes"))
    finally:
        if cursor:
            cursor.close()
        if connection and connection.is_connected():
            connection.close()

