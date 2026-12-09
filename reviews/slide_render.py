"""Render slide previews (PNG) for a deck so questions can show the slide they
refer to. PPTX -> PDF with LibreOffice (headless, throwaway profile, timeout),
then PDF pages -> PNG with PyMuPDF. Rendering is best-effort: if LibreOffice
is missing or fails, the review still runs without pictures.

Files: <PRIVATE_UPLOAD_ROOT>/slides/<workspace>/<deck id>/slide-<n>.png
(private: served only by views.deck_slide, which checks the workspace)."""
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from django.conf import settings

logger = logging.getLogger(__name__)

SOFFICE_CANDIDATES = (
    r"C:\Program Files\LibreOffice\program\soffice.exe",
    r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    "/Applications/LibreOffice.app/Contents/MacOS/soffice",
    "/usr/bin/soffice",
)
TIMEOUT_SECONDS = 120
WIDTH_PX = 1280


def find_soffice():
    configured = os.environ.get("SOFFICE_PATH") or getattr(settings, "SOFFICE_PATH", "")
    if configured and Path(configured).exists():
        return configured
    for name in ("soffice", "libreoffice"):
        found = shutil.which(name)
        if found:
            return found
    return next((c for c in SOFFICE_CANDIDATES if Path(c).exists()), None)


def slide_dir(deck):
    return Path(settings.PRIVATE_UPLOAD_ROOT) / "slides" / deck.workspace_key / str(deck.pk)


def slide_path(deck, number):
    return slide_dir(deck) / f"slide-{int(number)}.png"


def render_slides(deck):
    """Render every slide of the deck. Returns the number of PNGs written (0 on failure)."""
    soffice = find_soffice()
    if not soffice:
        logger.info("LibreOffice not found; skipping slide previews")
        return 0
    try:
        import pymupdf
    except ImportError:
        logger.info("PyMuPDF not installed; skipping slide previews")
        return 0

    out_dir = slide_dir(deck)
    with tempfile.TemporaryDirectory(prefix="deck-render-") as tmp:
        tmp = Path(tmp)
        source = tmp / "deck.pptx"
        shutil.copyfile(deck.private_file.path, source)
        profile = (tmp / "profile").as_uri()
        try:
            subprocess.run(
                [soffice, f"-env:UserInstallation={profile}", "--headless", "--norestore",
                 "--nolockcheck", "--convert-to", "pdf", "--outdir", str(tmp), str(source)],
                check=True, timeout=TIMEOUT_SECONDS, capture_output=True,
            )
        except (subprocess.SubprocessError, OSError) as exc:
            logger.warning("Slide rendering failed: %s", type(exc).__name__)
            return 0
        pdf = tmp / "deck.pdf"
        if not pdf.exists():
            return 0
        if out_dir.exists():
            shutil.rmtree(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        count = 0
        with pymupdf.open(pdf) as doc:
            for index, page in enumerate(doc, start=1):
                zoom = WIDTH_PX / page.rect.width
                page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).save(out_dir / f"slide-{index}.png")
                count += 1
    return count
