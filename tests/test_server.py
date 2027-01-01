import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from server import VideoRequest, health, require_app_access


class VideoRequestTests(unittest.TestCase):
    def test_accepts_valid_text_request(self):
        request = VideoRequest(type="text", prompt="A cinematic establishing shot")
        self.assertEqual(request.type, "text")
        self.assertEqual(request.prompt, "A cinematic establishing shot")

    def test_trims_prompt_whitespace(self):
        request = VideoRequest(type="text", prompt="  A quiet street  ")
        self.assertEqual(request.prompt, "A quiet street")

    def test_rejects_blank_prompt(self):
        with self.assertRaises(ValidationError):
            VideoRequest(type="text", prompt="   ")

    def test_rejects_unknown_generation_type(self):
        with self.assertRaises(ValidationError):
            VideoRequest(type="animation", prompt="A scene")

    def test_rejects_extra_fields(self):
        with self.assertRaises(ValidationError):
            VideoRequest(type="text", prompt="A scene", unexpected="value")

    def test_rejects_oversized_prompt(self):
        with self.assertRaises(ValidationError):
            VideoRequest(type="text", prompt="x" * 2001)

    def test_health_endpoint(self):
        status = health()
        self.assertEqual(status["status"], "healthy")
        self.assertIn("generation_enabled", status)
        self.assertIn("setup_required", status)

    def test_access_code_accepts_correct_secret(self):
        with patch.dict(os.environ, {"APP_ACCESS_PASSWORD": "private-test-code"}):
            require_app_access("private-test-code")

    def test_access_code_rejects_wrong_secret(self):
        with patch.dict(os.environ, {"APP_ACCESS_PASSWORD": "private-test-code"}):
            with self.assertRaises(HTTPException) as caught:
                require_app_access("wrong-code")
            self.assertEqual(caught.exception.status_code, 401)

    def test_access_code_fails_closed_when_server_secret_is_missing(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPException) as caught:
                require_app_access("anything")
            self.assertEqual(caught.exception.status_code, 503)

    def test_health_reports_missing_server_configuration(self):
        with patch.dict(os.environ, {}, clear=True):
            status = health()
            self.assertFalse(status["generation_enabled"])
            self.assertIn("APP_ACCESS_PASSWORD", status["setup_required"])
            self.assertIn("MAGIC_HOUR_API_KEY", status["setup_required"])


if __name__ == "__main__":
    unittest.main()
