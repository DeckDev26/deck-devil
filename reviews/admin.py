from django.contrib import admin

from .models import Deck, Reviewer, ReviewerFeedback


@admin.register(Reviewer)
class ReviewerAdmin(admin.ModelAdmin):
    list_display = ("name", "workspace_key")
    search_fields = ("name",)


@admin.register(Deck)
class DeckAdmin(admin.ModelAdmin):
    list_display = ("title", "reviewer", "status", "uploaded_at", "reviewed_at")
    list_filter = ("status", "workspace_key")
    readonly_fields = ("uploaded_at", "reviewed_at")


@admin.register(ReviewerFeedback)
class ReviewerFeedbackAdmin(admin.ModelAdmin):
    list_display = ("deck", "reviewer", "created_at")
    readonly_fields = ("reviewer", "created_at")
