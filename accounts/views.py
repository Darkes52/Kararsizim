from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.decorators.debug import sensitive_post_parameters

from .forms import DeleteAccountForm, EmailLoginForm, ProfileForm, RegisterForm


@sensitive_post_parameters()
def register(request):
    if request.user.is_authenticated:
        return redirect("polls:home")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Hoş geldin @{user.username}!")
        return redirect("polls:home")
    return render(request, "accounts/register.html", {"form": form})


class EmailLoginView(LoginView):
    form_class = EmailLoginForm
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


@login_required
def account(request):
    """The member's own information. The only page that shows an e-mail address."""
    context = {
        "poll_count": request.user.polls.count(),
        "vote_count": request.user.votes.count(),
    }
    return render(request, "accounts/account.html", context)


@sensitive_post_parameters()
@login_required
def edit_profile(request):
    form = ProfileForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Bilgilerin güncellendi.")
        return redirect("accounts:account")
    return render(request, "accounts/edit.html", {"form": form})


class ChangePasswordView(SuccessMessageMixin, PasswordChangeView):
    """Keeps this session logged in and ends the member's other sessions."""

    template_name = "accounts/password.html"
    success_url = reverse_lazy("accounts:account")
    success_message = "Parolan değiştirildi."


@sensitive_post_parameters()
@login_required
def delete_account(request):
    # An administrator removing themselves here could leave the site unmanaged.
    if request.user.is_superuser:
        messages.error(request, "Yönetici hesabı buradan silinemez.")
        return redirect("accounts:account")
    form = DeleteAccountForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = request.user
        logout(request)
        user.delete()
        messages.success(request, "Hesabın ve anketlerin silindi.")
        return redirect("polls:home")
    return render(request, "accounts/delete.html", {"form": form})
