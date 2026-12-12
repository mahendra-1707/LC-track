"""Integration tests use a rollback-only transaction against the configured database."""
import os
import secrets
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi import HTTPException, Request
from sqlalchemy.orm import Session
from app.database.connection import engine
from app.models.user_account import UserAccount, UserSession, AccountAction
from app import user_accounts as accounts


class AccountRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.db = Session(bind=self.connection, join_transaction_mode="create_savepoint")
        self.env = patch.dict(os.environ, {"RESEND_API_KEY": "test", "EMAIL_FROM": "test@example.com", "PUBLIC_APP_URL": "https://example.com", "GOOGLE_CLIENT_ID": "test-client"})
        self.env.start()
        self.sent = []
        self.mail = patch.object(accounts, "send_action_email", side_effect=lambda email, purpose, token: self.sent.append((email, purpose, token)))
        self.mail.start()
        self.username = "test_" + secrets.token_hex(8)
        self.email = self.username + "@example.com"

    def tearDown(self):
        self.mail.stop()
        self.env.stop()
        self.db.close()
        self.transaction.rollback()
        self.connection.close()

    def test_verified_email_reset_is_single_use_and_revokes_sessions(self):
        registered = accounts.register(accounts.Registration(username=self.username, display_name="Test", password="initial password", email=self.email), self.db)
        user = self.db.query(UserAccount).filter_by(username=self.username).one()
        self.assertFalse(user.email_verified)
        verification = self.sent[-1][2]
        accounts.verify_email(accounts.TokenInput(token=verification), self.db)
        self.assertTrue(user.email_verified)
        with self.assertRaises(HTTPException):
            accounts.verify_email(accounts.TokenInput(token=verification), self.db)
        accounts.forgot_password(accounts.EmailInput(email=self.email), self.db)
        reset = self.sent[-1][2]
        request = Request({"type": "http", "method": "POST", "path": "/", "headers": [], "client": ("127.0.0.1", 1234)})
        accounts.reset_password(accounts.ResetInput(token=reset, password="new secure password"), request, self.db)
        self.assertEqual(self.db.query(UserSession).filter_by(user_id=user.id).count(), 0)
        with self.assertRaises(HTTPException):
            accounts.reset_password(accounts.ResetInput(token=reset, password="another password"), request, self.db)
        with self.assertRaises(HTTPException):
            accounts.login(accounts.Credentials(username=self.username, password="initial password"), self.db)
        self.assertEqual(accounts.login(accounts.Credentials(username=self.username, password="new secure password"), self.db)["username"], self.username)
        self.assertNotIn(registered["token"], user.password_hash)

    def test_google_identity_does_not_take_over_existing_email_account(self):
        accounts.register(accounts.Registration(username=self.username, display_name="Test", password="initial password", email=self.email), self.db)
        info = {"iss": "https://accounts.google.com", "sub": "test-" + secrets.token_hex(16), "email_verified": True, "email": self.email, "name": "Google User"}
        with patch("google.oauth2.id_token.verify_oauth2_token", return_value=info):
            google_user = accounts.google_login(accounts.GoogleInput(credential="token"), self.db)
            self.assertNotEqual(google_user["username"], self.username)
            self.assertEqual(accounts.google_login(accounts.GoogleInput(credential="token"), self.db)["username"], google_user["username"])

    def test_rate_limit_and_unknown_email_are_generic(self):
        for _ in range(6):
            response = accounts.forgot_password(accounts.EmailInput(email=self.email), self.db)
            self.assertIn("If a verified account exists", response["message"])
        self.assertEqual(self.sent, [])

    def test_expired_link_and_invalid_google_token_are_rejected(self):
        accounts.register(accounts.Registration(username=self.username, display_name="Test", password="initial password", email=self.email), self.db)
        token = self.sent[-1][2]
        action = self.db.query(AccountAction).one()
        action.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        self.db.commit()
        with self.assertRaises(HTTPException):
            accounts.verify_email(accounts.TokenInput(token=token), self.db)
        with patch("google.oauth2.id_token.verify_oauth2_token", side_effect=ValueError("invalid token")):
            with self.assertRaises(HTTPException) as error:
                accounts.google_login(accounts.GoogleInput(credential="invalid"), self.db)
            self.assertEqual(error.exception.status_code, 401)


if __name__ == "__main__":
    unittest.main()
