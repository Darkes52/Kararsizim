from django.contrib import admin
from django.db.models import Count
from django.forms.models import BaseInlineFormSet

from .models import Option, Poll, Vote
from .validators import MAX_OPTIONS, MIN_OPTIONS, validate_option_texts


class OptionInlineFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        validate_option_texts(
            [
                form.cleaned_data["text"]
                for form in self.forms
                if form.cleaned_data.get("text") and not form.cleaned_data.get("DELETE")
            ]
        )


class OptionInline(admin.TabularInline):
    model = Option
    formset = OptionInlineFormSet
    extra = 0
    min_num = MIN_OPTIONS
    max_num = MAX_OPTIONS


@admin.register(Poll)
class PollAdmin(admin.ModelAdmin):
    list_display = ("question", "author", "total_votes", "is_active", "created_at")
    list_filter = ("is_active", "created_at")
    list_select_related = ("author",)
    search_fields = ("question", "author__username")
    inlines = [OptionInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(total_votes=Count("votes"))

    @admin.display(description="toplam oy", ordering="total_votes")
    def total_votes(self, poll):
        return poll.total_votes


@admin.register(Option)
class OptionAdmin(admin.ModelAdmin):
    """Read-only: options are edited on the poll page, where the 2-5 rule is enforced."""

    list_display = ("text", "poll", "order")
    list_select_related = ("poll",)
    search_fields = ("text", "poll__question")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        # Block direct deletion, but keep the cascade from deleting a poll or user.
        if request.resolver_match.url_name.startswith("polls_option_"):
            return False
        return super().has_delete_permission(request, obj)


@admin.register(Vote)
class VoteAdmin(admin.ModelAdmin):
    list_display = ("poll", "option", "user", "created_at")
    list_select_related = ("poll", "option", "user")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
