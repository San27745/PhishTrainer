import sys
sys.path.insert(0, r"C:\PhishTrainer\PhishTrainer_Phase1")

from werkzeug.security import generate_password_hash
from app import create_app
from app.db import get_db_connection

app = create_app()
app.config["WTF_CSRF_ENABLED"] = False

learner_email = "test.learner.quizzes@gmail.com"
admin_email = "test.admin.quizzes@gmail.com"

with app.app_context():
    conn = get_db_connection()
    c = conn.cursor(dictionary=True)
    c.execute("DELETE FROM users WHERE email IN (%s, %s)", (learner_email, admin_email))
    conn.commit()

    pw_hash = generate_password_hash("StrongPass123")
    c.execute("INSERT INTO users (name, email, password_hash, role, account_status) VALUES (%s, %s, %s, 'user', 'active')", ("Test Learner", learner_email, pw_hash))
    learner_id = c.lastrowid

    c.execute("INSERT INTO users (name, email, password_hash, role, account_status) VALUES (%s, %s, %s, 'admin', 'active')", ("Test Admin", admin_email, pw_hash))
    admin_id = c.lastrowid
    conn.commit()
    c.close()
    conn.close()

try:
    print("=== Test 1: Admin Question Management & Broadcast Email ===")
    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user_id"] = admin_id
            sess["user_name"] = "Test Admin"
            sess["user_role"] = "admin"

        # Admin broadcast email page loads and posts
        resp_email = client.get("/admin/send-email")
        assert resp_email.status_code == 200
        assert b"Broadcast Security Notice" in resp_email.data

        post_email = client.post("/admin/send-email", data={
            "recipient_target": "all",
            "subject": "PhishTrainer Test Security Alert",
            "message": "Please review all urgent payment notices."
        }, follow_redirects=True)
        assert post_email.status_code == 200
        assert b"Email broadcast initiated" in post_email.data

        # Admin question management
        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("SELECT module_id FROM learning_modules WHERE slug = 'spotting-email-phishing-red-flags'")
            mod = c.fetchone()
            mod_id = mod["module_id"]
            c.close()
            conn.close()

        resp_q = client.get(f"/admin/modules/{mod_id}/questions")
        assert resp_q.status_code == 200
        assert b"Quiz Question Manager" in resp_q.data

        # Admin "Add New Quiz" page loads and enforces >= 5 questions
        resp_new_quiz = client.get("/admin/quizzes/new")
        assert resp_new_quiz.status_code == 200
        assert b"Quiz Builder" in resp_new_quiz.data

        # Create a temporary module with 0 questions and verify <5 questions is rejected and 5 questions succeeds
        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("DELETE FROM learning_modules WHERE slug = 'temp-quiz-builder-module'")
            c.execute(
                """
                INSERT INTO learning_modules (title, slug, fraud_category, learning_content, status, visibility)
                VALUES ('Temp Quiz Builder Module', 'temp-quiz-builder-module', 'other', 'Temporary content for testing quiz builder.', 'draft', 'public')
                """
            )
            temp_mod_id = c.lastrowid
            conn.commit()
            c.close()
            conn.close()

        try:
            bad_quiz_resp = client.post("/admin/quizzes/new", data={
                "module_id": str(temp_mod_id),
                "question_text[]": ["Q1?"],
                "option_a[]": ["A1"],
                "option_b[]": ["B1"],
                "option_c[]": ["C1"],
                "option_d[]": ["D1"],
                "correct_option[]": ["A"],
                "explanation[]": ["Exp1"],
            }, follow_redirects=False)
            assert bad_quiz_resp.status_code == 200
            assert b"at least 5 questions" in bad_quiz_resp.data

            good_quiz_resp = client.post("/admin/quizzes/new", data={
                "module_id": str(temp_mod_id),
                "question_text[]": [f"Temp Q{i}?" for i in range(1, 6)],
                "option_a[]": [f"Opt A{i}" for i in range(1, 6)],
                "option_b[]": [f"Opt B{i}" for i in range(1, 6)],
                "option_c[]": [f"Opt C{i}" for i in range(1, 6)],
                "option_d[]": [f"Opt D{i}" for i in range(1, 6)],
                "correct_option[]": ["A", "B", "C", "D", "A"],
                "explanation[]": [f"Exp {i}" for i in range(1, 6)],
            }, follow_redirects=True)
            assert good_quiz_resp.status_code == 200
            assert b"Quiz saved successfully with 5 question(s)" in good_quiz_resp.data
        finally:
            with app.app_context():
                conn = get_db_connection()
                c = conn.cursor()
                c.execute("DELETE FROM learning_modules WHERE module_id = %s", (temp_mod_id,))
                conn.commit()
                c.close()
                conn.close()

        # Verify every published module has at least 5 quiz questions
        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("""
                SELECT lm.slug, COUNT(qq.question_id) AS cnt
                FROM learning_modules lm
                LEFT JOIN quiz_questions qq ON qq.module_id = lm.module_id
                WHERE lm.status = 'published'
                GROUP BY lm.module_id
            """)
            counts = c.fetchall()
            assert all(row["cnt"] >= 5 for row in counts), f"All quizzes must have >= 5 questions: {counts}"
            c.close()
            conn.close()

        # Add new question
        post_q = client.post(f"/admin/modules/{mod_id}/questions", data={
            "question_text": "Temporary Test Question",
            "option_a": "Correct answer",
            "option_b": "Wrong answer 1",
            "option_c": "Wrong answer 2",
            "option_d": "Wrong answer 3",
            "correct_option": "A",
            "explanation": "Testing explanation."
        }, follow_redirects=True)
        assert post_q.status_code == 200
        assert b"Quiz question added successfully" in post_q.data

        # Delete question
        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("SELECT question_id FROM quiz_questions WHERE question_text = 'Temporary Test Question'")
            qid = c.fetchone()["question_id"]
            c.close()
            conn.close()

        del_q = client.post(f"/admin/questions/{qid}/delete", data={"module_id": mod_id}, follow_redirects=True)
        assert del_q.status_code == 200
        assert b"Quiz question removed" in del_q.data
    print("Admin email broadcast and question CRUD passed!")

    print("\n=== Test 2: Learner Knowledge Assessment & Score Evaluation ===")
    with app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user_id"] = learner_id
            sess["user_name"] = "Test Learner"
            sess["user_role"] = "user"

        slug = "spotting-email-phishing-red-flags"
        resp_quiz = client.get(f"/modules/{slug}/quiz")
        assert resp_quiz.status_code == 200
        assert b"Phishing Awareness Quiz" in resp_quiz.data

        # Submit answers before watching video -> Quiz passes, but module stays in_progress until video watched
        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("""
                SELECT question_id, correct_option FROM quiz_questions
                WHERE module_id = (SELECT module_id FROM learning_modules WHERE slug = %s)
            """, (slug,))
            questions = c.fetchall()
            c.close()
            conn.close()

        assert len(questions) >= 5
        form_data = {}
        for q in questions:
            form_data[f"q_{q['question_id']}"] = q["correct_option"]

        eval_resp = client.post(f"/modules/{slug}/quiz", data=form_data, follow_redirects=True)
        assert eval_resp.status_code == 200
        assert b"100.0%" in eval_resp.data
        assert b"Watch Video to Complete" in eval_resp.data

        # Now finish full video -> marks module completed
        vp_done = client.post(
            f"/modules/{slug}/video-progress",
            json={"watched_seconds": 120, "duration_seconds": 120, "completed": True},
        )
        assert vp_done.status_code == 200 and vp_done.get_json()["video_completed"] is True

        # Verify attempt record and progress completion
        with app.app_context():
            conn = get_db_connection()
            c = conn.cursor(dictionary=True)
            c.execute("""
                SELECT score, total_questions, correct_answers FROM quiz_attempts
                WHERE user_id = %s
            """, (learner_id,))
            attempt = c.fetchone()
            assert attempt is not None and attempt["score"] == 100.0

            c.execute("""
                SELECT progress_status, video_completed FROM module_progress
                WHERE user_id = %s AND module_id = (SELECT module_id FROM learning_modules WHERE slug = %s)
            """, (learner_id, slug))
            prog = c.fetchone()
            assert prog is not None and prog["progress_status"] == "completed" and prog["video_completed"] == 1
            c.close()
            conn.close()

        # Check dashboard metrics
        dash = client.get("/dashboard")
        assert dash.status_code == 200
        assert b"100%" in dash.data
    print("Learner quiz evaluation and scoring passed!")

finally:
    with app.app_context():
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("DELETE FROM users WHERE email IN (%s, %s)", (learner_email, admin_email))
        conn.commit()
        c.close()
        conn.close()

print("\n>>> ALL PHASE 3 TESTS PASSED! <<<")
