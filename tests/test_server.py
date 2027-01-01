import unittest
from pydantic import ValidationError

from server import VideoRequest, health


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
        self.assertEqual(health(), {"status": "healthy"})


if __name__ == "__main__":
    unittest.main()
