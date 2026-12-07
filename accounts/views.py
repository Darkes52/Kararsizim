from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_post_parameters

from .forms import EmailLoginForm, RegisterForm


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
