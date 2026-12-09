"""Error codes stored on Deck.error_code and the short text shown in the UI."""

INVALID_DECK = "invalid_deck"
TOPLINE_DATA = "topline_data"
SERVICE_UNAVAILABLE = "service_unavailable"
PROVIDER_FAILED = "provider_failed"
INVALID_RESULT = "invalid_result"
UNKNOWN = "unknown"

MESSAGES = {
    INVALID_DECK: "File PowerPoint tidak bisa dibaca. Periksa file lalu upload ulang.",
    TOPLINE_DATA: "Data top line pembanding tidak valid.",
    SERVICE_UNAVAILABLE: "Layanan review belum tersedia. Coba lagi atau pakai mode demo.",
    PROVIDER_FAILED: "Model AI gagal merespons. Coba lagi.",
    INVALID_RESULT: "Hasil review tidak sesuai format. Coba lagi.",
    UNKNOWN: "Review gagal. Coba lagi.",
}


def message_for(code):
    return MESSAGES.get(code, MESSAGES[UNKNOWN])
