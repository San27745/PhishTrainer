import unittest
from app import create_app
from app.db import get_db_connection

class TestUIRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config["TESTING"] = True
        cls.client = cls.app.test_client()

    def test_public_pages(self):
        routes = ["/", "/health", "/login", "/register", "/forgot-password", "/modules"]
        for r in routes:
            response = self.client.get(r)
            self.assertEqual(response.status_code, 200, f"Failed on public route {r}")

    def test_learner_portal_pages(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = 10
            sess["user_name"] = "Sanika Kale"
            sess["user_role"] = "user"

        learner_routes = [
            "/dashboard",
            "/modules",
            "/quizzes",
            "/my-progress",
            "/analyzer",
            "/profile",
            "/settings",
            "/settings/notifications",
            "/notifications",
            "/my-campaigns",
            "/my-reports",
        ]
        for r in learner_routes:
            response = self.client.get(r)
            self.assertEqual(response.status_code, 200, f"Failed on learner route {r}")

    def test_admin_portal_pages(self):
        with self.client.session_transaction() as sess:
            sess["user_id"] = 14
            sess["user_name"] = "Sanika Admin"
            sess["user_role"] = "admin"

        admin_routes = [
            "/admin/dashboard",
            "/admin/users",
            "/admin/modules",
            "/admin/modules/new",
            "/admin/quizzes",
            "/admin/quizzes/new",
            "/admin/campaigns",
            "/admin/campaigns/new",
            "/admin/reports",
            "/admin/audit-logs",
            "/admin/send-email",
        ]
        for r in admin_routes:
            response = self.client.get(r)
            self.assertEqual(response.status_code, 200, f"Failed on admin route {r}")

if __name__ == "__main__":
    unittest.main()
