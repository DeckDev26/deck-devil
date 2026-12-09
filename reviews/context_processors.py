"""Template context shared by every page."""


def undo_toast(request):
    """One-shot "Undo" offer after a KB change (set by views._offer_undo)."""
    undo = request.session.pop("kb_undo", None) if hasattr(request, "session") else None
    return {"undo": undo}
