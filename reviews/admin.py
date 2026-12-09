from django.contrib import admin

from .models import Deck, KnowledgeBase, KnowledgeBaseVersion, Reviewer, ReviewerFeedback


@admin.register(Reviewer)
class ReviewerAdmin(admin.ModelAdmin):
    list_display = ("name", "role", "workspace_key")
    search_fields = ("name", "role")


@admin.register(Deck)
class DeckAdmin(admin.ModelAdmin):
    list_display = ("title", "reviewer", "status", "slide_count", "uploaded_at", "reviewed_at")
    list_filter = ("status", "workspace_key")
    readonly_fields = ("uploaded_at", "reviewed_at")


@admin.register(ReviewerFeedback)
class ReviewerFeedbackAdmin(admin.ModelAdmin):
    """Read-only here: edits must go through the app so the reviewer KB gets a new version."""

    list_display = ("deck", "reviewer", "presented_on", "session_type", "updated_at")
    list_filter = ("session_type",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class KnowledgeBaseVersionInline(admin.TabularInline):
    model = KnowledgeBaseVersion
    fields = ("number", "source", "change_note", "created_at")
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(KnowledgeBase)
class KnowledgeBaseAdmin(admin.ModelAdmin):
    """KBs change only through the KB menu (versioned). No deletes, ever."""

    list_display = ("name", "kind", "workspace_key", "is_archived", "updated_at")
    list_filter = ("kind", "is_archived")
    inlines = [KnowledgeBaseVersionInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
