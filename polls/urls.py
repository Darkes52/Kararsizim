from django.urls import path

from . import views

app_name = "polls"

urlpatterns = [
    path("", views.home, name="home"),
    path("anket/yeni/", views.poll_create, name="create"),
    path("anket/<int:poll_id>/", views.poll_detail, name="detail"),
    path("anket/<int:poll_id>/oy/", views.poll_vote, name="vote"),
    path("anket/<int:poll_id>/kapat/", views.poll_close, name="close"),
    path("anket/<int:poll_id>/sil/", views.poll_delete, name="delete"),
    path("oylarim/", views.voted_polls, name="voted"),
    path("u/<str:username>/", views.user_polls, name="user_polls"),
]
