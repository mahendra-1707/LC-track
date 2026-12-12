"""Exercise feedback storage in a rollback-only database transaction."""
import os
import secrets
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi import HTTPException, Request
from fastapi.security import HTTPBasicCredentials
from sqlalchemy.orm import Session
from app.admin_auth import require_admin
from app.admin_routes import list_feedback
from app.database.connection import engine
from app.routes.feedback import FeedbackInput, submit_feedback


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(bind=self.connection, join_transaction_mode="create_savepoint")
        self.request = Request({"type": "http", "method": "POST", "path": "/api/feedback", "headers": [], "client": (secrets.token_hex(8), 1)})

    def tearDown(self):
        self.db.close()
        self.transaction.rollback()
        self.connection.close()

    def test_submission_is_saved_and_listed_for_admin(self):
        text = "Suggestion " + secrets.token_hex(8)
        result = submit_feedback(FeedbackInput(name="  Visitor  ", email="user@example.com", message=text), self.request, self.db)
        self.assertIn("Thank you", result["message"])
        item = next(row for row in list_feedback(self.db) if row["message"] == text)
        self.assertEqual((item["name"], item["email"]), ("Visitor", "user@example.com"))
        self.assertTrue(item["created_at"])
        with patch.dict(os.environ, {"ADMIN_USERNAME": "admin", "ADMIN_PASSWORD": "secret"}):
            with self.assertRaises(HTTPException) as error:
                require_admin(HTTPBasicCredentials(username="admin", password="incorrect"))
            self.assertEqual(error.exception.status_code, 401)

    def test_rejects_whitespace_and_invalid_email(self):
        for item in (FeedbackInput(name=" ", message="hi"), FeedbackInput(name="Visitor", message=" "), FeedbackInput(name="Visitor", message="hi", email="invalid")):
            with self.assertRaises(HTTPException) as error:
                submit_feedback(item, self.request, self.db)
            self.assertEqual(error.exception.status_code, 422)


if __name__ == "__main__":
    unittest.main()
