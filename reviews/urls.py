from django.urls import path

from . import views

app_name = "reviews"

# Routes from handbook/CONTRACTS.md v0.2.
urlpatterns = [
    path("", views.home, name="home"),
    path("decks/", views.deck_create, name="deck_create"),
    path("history/", views.history, name="history"),
    path("decks/<int:deck_id>/", views.deck_detail, name="deck_detail"),
    path("decks/<int:deck_id>/feedback/", views.deck_feedback, name="deck_feedback"),
    path("decks/<int:deck_id>/retry/", views.deck_retry, name="deck_retry"),
    path("decks/<int:deck_id>/slides/<int:n>.png", views.deck_slide, name="deck_slide"),
    path("decks/<int:deck_id>/questions/<int:n>/flag/", views.question_flag, name="question_flag"),
    path("decks/<int:deck_id>/questions/<int:n>/unflag/", views.question_unflag, name="question_unflag"),
    path("feedback/<int:feedback_id>/edit/", views.feedback_edit, name="feedback_edit"),
    path("reviewers/", views.reviewers, name="reviewers"),
    path("reviewers/<int:reviewer_id>/", views.reviewer_detail, name="reviewer_detail"),
    path("kb/", views.kb_list, name="kb_list"),
    path("kb/<int:kb_id>/", views.kb_detail, name="kb_detail"),
    path("kb/<int:kb_id>/edit/", views.kb_edit, name="kb_edit"),
    path("kb/<int:kb_id>/entries/new/", views.kb_entry_new, name="kb_entry_new"),
    path("kb/<int:kb_id>/entries/<path:entry_id>/edit/", views.kb_entry_edit, name="kb_entry_edit"),
    path("kb/<int:kb_id>/entries/<path:entry_id>/remove/", views.kb_entry_remove, name="kb_entry_remove"),
    path("kb/<int:kb_id>/versions/<int:number>/", views.kb_version, name="kb_version"),
    path("kb/<int:kb_id>/versions/<int:number>/restore/", views.kb_restore, name="kb_restore"),
    path("kb/<int:kb_id>/archive/", views.kb_archive, name="kb_archive"),
    path("kb/<int:kb_id>/unarchive/", views.kb_unarchive, name="kb_unarchive"),
    path("help/", views.help_page, name="help"),
]
