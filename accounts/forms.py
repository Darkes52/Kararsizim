from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import UserCreationForm

from .models import User


class RegisterForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("email", "username")
        help_texts = {"username": "3–30 karakter: İngilizce harf, rakam, alt çizgi ve nokta. Herkese görünür."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].help_text = "Kimseye gösterilmez."
        self.fields["email"].widget.attrs.update({"autocomplete": "email", "autofocus": True})
        self.fields["username"].widget.attrs.pop("autofocus", None)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(User._meta.get_field("email").error_messages["unique"])
        return email


class CurrentPasswordMixin(forms.Form):
    """Ask for the password again before a sensitive change."""

    current_password = forms.CharField(
        label="Mevcut parolan", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"})
    )

    def clean_current_password(self):
        password = self.cleaned_data["current_password"]
        if not self.user.check_password(password):
            raise forms.ValidationError("Parola hatalı.")
        return password


class ProfileForm(CurrentPasswordMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ("email", "username")
        help_texts = {
            "email": "Kimseye gösterilmez.",
            "username": "3–30 karakter: İngilizce harf, rakam, alt çizgi ve nokta. Herkese görünür.",
        }

    def __init__(self, user, *args, **kwargs):
        # Edit a fresh copy: an invalid form must not alter request.user.
        super().__init__(*args, instance=User.objects.get(pk=user.pk), **kwargs)
        self.user = user

    def _unique(self, field, value):
        if User.objects.exclude(pk=self.instance.pk).filter(**{f"{field}__iexact": value}).exists():
            raise forms.ValidationError(User._meta.get_field(field).error_messages["unique"])
        return value

    def clean_email(self):
        return self._unique("email", self.cleaned_data["email"].lower())

    def clean_username(self):
        return self._unique("username", self.cleaned_data["username"])


class DeleteAccountForm(CurrentPasswordMixin):
    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user


class EmailLoginForm(forms.Form):
    """Log in with e-mail and password. The admin site still uses the username."""

    email = forms.EmailField(
        label="E-posta", widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True})
    )
    password = forms.CharField(
        label="Parola", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "current-password"})
    )

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        self.user = None

    def clean(self):
        data = super().clean()
        email, password = data.get("email"), data.get("password")
        if email and password:
            user = User.objects.filter(email__iexact=email).first()
            # authenticate() is called even for unknown addresses so that the
            # response time does not reveal whether an account exists.
            self.user = authenticate(self.request, username=user.username if user else "", password=password)
            if self.user is None:
                raise forms.ValidationError("E-posta veya parola hatalı.")
        return data

    def get_user(self):
        return self.user
