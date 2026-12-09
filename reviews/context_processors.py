"""Template context shared by every page."""


def undo_toast(request):
    """One-shot "Undo" offer after a KB change (set by views._offer_undo)."""
    undo = request.session.pop("kb_undo", None) if hasattr(request, "session") else None
    return {"undo": undo}


def asset_version(request):
    """?v=<mtime> on app.css/app.js so browsers never keep an old copy after a change."""
    from pathlib import Path

    from django.conf import settings

    folder = Path(settings.BASE_DIR) / "reviews" / "static" / "reviews"
    try:
        version = int(max((folder / name).stat().st_mtime for name in ("app.css", "app.js")))
    except OSError:
        version = 0
    return {"asset_version": version}
