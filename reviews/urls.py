from django.urls import path

from . import views

app_name = "reviews"

urlpatterns = [
    path("", views.upload, name="upload"),
    path("decks/", views.create_deck, name="create"),
    path("history/", views.history, name="history"),
    path("decks/<int:deck_id>/", views.deck_detail, name="detail"),
    path("decks/<int:deck_id>/questions/", views.deck_questions, name="questions"),
    path("decks/<int:deck_id>/feedback/", views.save_feedback, name="feedback"),
    path("decks/<int:deck_id>/retry/", views.retry_deck, name="retry"),
    path("reviewers/", views.reviewers, name="reviewers"),
    path("kb/", views.kb, name="kb"),
]
