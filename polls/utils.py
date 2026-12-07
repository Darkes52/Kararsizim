"""Who is voting, and what the results look like."""

import uuid

from django.db.models import Count

VOTER_COOKIE = "kz_voter"
VOTER_COOKIE_MAX_AGE = 60 * 60 * 24 * 365


def guest_id(request):
    """The id in the signed guest cookie, or None if missing or tampered with."""
    return request.get_signed_cookie(VOTER_COOKIE, default=None)


def voter_keys(request):
    """Every key under which this visitor may already have voted.

    A member also carries the key of the guest cookie, so that voting as a guest
    and then logging in does not give a second vote.
    """
    keys = []
    if request.user.is_authenticated:
        keys.append(f"u:{request.user.pk}")
    guest = guest_id(request)
    if guest:
        keys.append(f"a:{guest}")
    return keys


def new_voter_key(request):
    """The key to store a new vote under, plus the guest id to put in a cookie."""
    if request.user.is_authenticated:
        return f"u:{request.user.pk}", None
    guest = guest_id(request) or str(uuid.uuid4())
    return f"a:{guest}", guest


def set_guest_cookie(request, response, guest):
    response.set_signed_cookie(
        VOTER_COOKIE,
        guest,
        max_age=VOTER_COOKIE_MAX_AGE,
        httponly=True,
        samesite="Lax",
        secure=request.is_secure(),
    )


def poll_results(poll):
    """Options with their vote count and a whole percentage; percentages add up to 100."""
    options = list(poll.options.annotate(vote_count=Count("votes")).order_by("order", "id"))
    total = sum(option.vote_count for option in options)
    for option in options:
        option.percent = option.vote_count * 100 // total if total else 0
    if total:
        # Hand the points lost to rounding down to the largest remainders.
        by_remainder = sorted(options, key=lambda o: o.vote_count * 100 % total, reverse=True)
        for option in by_remainder[: 100 - sum(o.percent for o in options)]:
            option.percent += 1
    return options, total
