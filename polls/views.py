from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import User

from .forms import OPTION_MAX_LENGTH, PollForm
from .models import Poll, Vote
from .utils import new_voter_key, poll_results, set_guest_cookie, voter_keys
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
    page = Paginator(queryset, PAGE_SIZE).get_page(request.GET.get("sayfa"))
    # Mark the polls this visitor has voted on, with one query for the whole page.
    keys = voter_keys(request)
    voted = set()
    if keys:
        voted = set(Vote.objects.filter(poll__in=page.object_list, voter_key__in=keys).values_list("poll_id", flat=True))
    for poll in page.object_list:
        poll.has_voted = poll.pk in voted
    return page


def find_vote(request, poll):
    return Vote.objects.filter(poll=poll, voter_key__in=voter_keys(request)).first()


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
    vote = find_vote(request, poll)
    options, total = poll_results(poll)
    context = {
        "poll": poll,
        "options": options,
        "total": total,
        "selected_id": vote.option_id if vote else None,
        "can_vote": poll.is_active and vote is None,
        # Counts stay out of the page until the visitor is allowed to see them.
        "show_results": vote is not None or not poll.is_active or request.user == poll.author,
    }
    return render(request, "polls/detail.html", context)


@require_POST
def poll_vote(request, poll_id):
    """Record a vote. Answers JSON to fetch() and redirects a plain form post."""
    poll = get_object_or_404(Poll, pk=poll_id)
    if not poll.is_active:
        return vote_response(request, poll, 403, "Bu anket oylamaya kapandı.")
    option = next((o for o in poll.options.all() if str(o.pk) == request.POST.get("option")), None)
    if option is None:
        return vote_response(request, poll, 400, "Geçersiz seçenek.")

    existing = find_vote(request, poll)
    guest = None
    if existing is None:
        key, guest = new_voter_key(request)
        user = request.user if request.user.is_authenticated else None
        try:
            with transaction.atomic():
                Vote.objects.create(poll=poll, option=option, user=user, voter_key=key)
        except IntegrityError:
            # Two requests from the same voter arrived at once.
            existing = Vote.objects.filter(poll=poll, voter_key=key).first()
            if existing is None:
                raise
    if existing:
        return vote_response(request, poll, 409, "Bu ankete zaten oy verdin.", existing.option_id)

    response = vote_response(request, poll, 200, "Oyun kaydedildi.", option.pk)
    if guest:
        set_guest_cookie(request, response, guest)
    return response


def vote_response(request, poll, status, message, selected_id=None):
    if "application/json" not in request.headers.get("Accept", ""):
        (messages.success if status == 200 else messages.error)(request, message)
        return redirect("polls:detail", poll_id=poll.pk)
    data = {"message": message}
    # Results are only sent to someone who has voted.
    if selected_id:
        options, total = poll_results(poll)
        data.update(
            selected=selected_id,
            total=total,
            options=[{"id": o.pk, "votes": o.vote_count, "percent": o.percent} for o in options],
        )
    return JsonResponse(data, status=status)


@login_required
def voted_polls(request):
    voted = Vote.objects.filter(voter_key__in=voter_keys(request)).values("poll_id")
    page = paginate(request, polls_with_details().filter(pk__in=voted).order_by(*ORDERINGS["yeni"]))
    return render(request, "polls/voted.html", {"page": page})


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
