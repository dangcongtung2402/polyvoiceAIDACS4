import unittest
import uuid

from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    create_network_ticket,
    decode_network_ticket,
)


class SecurityConfigurationTests(unittest.TestCase):
    def test_production_rejects_studio_demo_accounts_and_example_secret(self):
        for overrides in ({"DEMO_ACCOUNTS_ENABLED": True, "SECRET_KEY": "a-production-secret-with-at-least-32-characters"},
                          {"SECRET_KEY": "local-studio-development-change-before-sharing"}):
            with self.subTest(overrides=overrides), self.assertRaises(ValidationError):
                Settings(_env_file=None, APP_ENV="production", **overrides)

    def test_production_rejects_default_secret_and_wildcard_cors(self):
        with self.assertRaises(ValidationError):
            Settings(
                _env_file=None,
                APP_ENV="production",
                SECRET_KEY="development-only-change-me",
                CORS_ORIGINS="*",
            )

    def test_production_accepts_explicit_secret_and_origin(self):
        settings = Settings(
            _env_file=None,
            APP_ENV="production",
            SECRET_KEY="a-production-secret-with-at-least-32-characters",
            CORS_ORIGINS="https://polyvoice.local:8443",
        )
        self.assertTrue(settings.SECRET_KEY.startswith("a-production"))

    def test_network_ticket_is_short_lived_and_rejects_access_tokens(self):
        user_id = uuid.uuid4()
        secret = "test-secret"
        ticket = create_network_ticket(user_id, secret, expires_seconds=120)
        self.assertEqual(decode_network_ticket(ticket, secret), user_id)
        with self.assertRaises(ValueError):
            decode_network_ticket(create_access_token(user_id, secret, 120), secret)

