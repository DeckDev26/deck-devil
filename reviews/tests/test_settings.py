import os
import tempfile
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from config.settings import _load_dotenv


class DotenvTests(SimpleTestCase):
    def test_empty_values_are_skipped_and_real_env_wins(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".env"
            path.write_text("# comment\nDJANGO_SECRET_KEY=\nDECK_REVIEW_MODE=service\nOPENAI_MODEL='m'\n",
                            encoding="utf-8")
            with mock.patch.dict(os.environ, {"OPENAI_MODEL": "from-shell"}, clear=False):
                os.environ.pop("DJANGO_SECRET_KEY", None)
                os.environ.pop("DECK_REVIEW_MODE", None)
                _load_dotenv(path)
                self.assertNotIn("DJANGO_SECRET_KEY", os.environ)
                self.assertEqual(os.environ["DECK_REVIEW_MODE"], "service")
                self.assertEqual(os.environ["OPENAI_MODEL"], "from-shell")
