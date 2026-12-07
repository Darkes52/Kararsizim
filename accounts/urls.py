from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("kayit/", views.register, name="register"),
    path("giris/", views.EmailLoginView.as_view(), name="login"),
    path("cikis/", LogoutView.as_view(), name="logout"),
    path("hesabim/", views.account, name="account"),
    path("hesabim/duzenle/", views.edit_profile, name="edit_profile"),
    path("hesabim/parola/", views.ChangePasswordView.as_view(), name="password"),
    path("hesabim/sil/", views.delete_account, name="delete_account"),
]
