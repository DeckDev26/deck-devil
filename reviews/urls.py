from django.urls import path

from . import views

app_name = "reviews"

# Routes from handbook/CONTRACTS.md.
urlpatterns = [
    path("", views.upload, name="upload"),
    path("decks/", views.deck_create, name="deck_create"),
    path("history/", views.history, name="history"),
    path("decks/<int:deck_id>/", views.deck_detail, name="deck_detail"),
    path("decks/<int:deck_id>/feedback/", views.deck_feedback, name="deck_feedback"),
    path("decks/<int:deck_id>/retry/", views.deck_retry, name="deck_retry"),
]
