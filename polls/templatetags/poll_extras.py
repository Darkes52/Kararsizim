from django import template
from django.utils import timezone
from django.utils.timesince import timesince

register = template.Library()


@register.filter
def ago(moment):
    """"3 saat önce": only the largest unit, and "az önce" within a minute."""
    if (timezone.now() - moment).total_seconds() < 60:
        return "az önce"
    return f"{timesince(moment, depth=1)} önce"
