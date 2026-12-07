from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import User

from .forms import OPTION_MAX_LENGTH, PollForm
from .models import Poll
from .validators import MAX_OPTIONS, MIN_OPTIONS

PAGE_SIZE = 10
ORDERINGS = {
    "yeni": ("-created_at", "-id"),
    "populer": ("-total_votes", "-created_at", "-id"),
}


def polls_with_details():
    """Everything a poll card needs, in a fixed number of queries."""
    return (
        Poll.objects.select_related("author")
        .prefetch_related("options")
        .annotate(total_votes=Count("votes"))
    )


def paginate(request, queryset):
    return Paginator(queryset, PAGE_SIZE).get_page(request.GET.get("sayfa"))


def home(request):
    sort = request.GET.get("sirala")
    if sort not in ORDERINGS:
        sort = "yeni"
    page = paginate(request, polls_with_details().order_by(*ORDERINGS[sort]))
    return render(request, "polls/home.html", {"page": page, "sort": sort})


def user_polls(request, username):
    author = get_object_or_404(User, username__iexact=username)
    page = paginate(request, polls_with_details().filter(author=author).order_by(*ORDERINGS["yeni"]))
    return render(request, "polls/user_polls.html", {"page": page, "author": author})


def poll_detail(request, poll_id):
    poll = get_object_or_404(polls_with_details(), pk=poll_id)
    return render(request, "polls/detail.html", {"poll": poll})


@login_required
def poll_create(request):
    form = PollForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        poll = form.save(author=request.user)
        messages.success(request, "Anketin yayında!")
        return redirect("polls:detail", poll_id=poll.pk)
    context = {
        "form": form,
        "min_options": MIN_OPTIONS,
        "max_options": MAX_OPTIONS,
        "option_max_length": OPTION_MAX_LENGTH,
    }
    return render(request, "polls/create.html", context)


def get_own_poll(request, poll_id):
    poll = get_object_or_404(Poll, pk=poll_id)
    if poll.author_id != request.user.id:
        raise PermissionDenied
    return poll


@require_POST
@login_required
def poll_close(request, poll_id):
    poll = get_own_poll(request, poll_id)
    poll.is_active = False
    poll.save(update_fields=["is_active"])
    messages.success(request, "Anket oylamaya kapatıldı.")
    return redirect("polls:detail", poll_id=poll.pk)


@require_POST
@login_required
def poll_delete(request, poll_id):
    get_own_poll(request, poll_id).delete()
    messages.success(request, "Anket silindi.")
    return redirect("polls:home")
