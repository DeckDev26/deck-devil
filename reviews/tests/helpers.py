import io
import shutil
import tempfile
import zipfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


def make_pptx_bytes(slides=1, macro=False):
    """Smallest archive our upload check accepts. Not a full PowerPoint file."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("ppt/presentation.xml", "<presentation/>")
        for n in range(1, slides + 1):
            archive.writestr(f"ppt/slides/slide{n}.xml", "<sld/>")
        if macro:
            archive.writestr("ppt/vbaProject.bin", b"\x00")
    return buffer.getvalue()


def pptx_upload(name="Live subsidy.pptx", **kwargs):
    return SimpleUploadedFile(name, make_pptx_bytes(**kwargs), content_type=PPTX_MIME)


class TempUploadsMixin:
    """Each test class writes uploads to its own temp folder."""

    @classmethod
    def setUpClass(cls):
        cls._upload_dir = tempfile.mkdtemp(prefix="deck-review-test-")
        cls._upload_override = override_settings(PRIVATE_UPLOAD_ROOT=cls._upload_dir)
        cls._upload_override.enable()
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls._upload_override.disable()
        shutil.rmtree(cls._upload_dir, ignore_errors=True)
