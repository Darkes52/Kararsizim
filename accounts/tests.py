from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import User


class UserModelTests(TestCase):
    def setUp(self):
        User.objects.create_user("Ayse", "ayse@example.com", "test-parola-123")

    def assert_invalid(self, field=None, **kwargs):
        data = {"username": "mehmet", "email": "mehmet@example.com", "password": "x", **kwargs}
        with self.assertRaises(ValidationError) as caught:
            User(**data).full_clean()
        if field:
            self.assertIn(field, caught.exception.message_dict)

    def test_username_rules(self):
        for username in ["ab", "a" * 31, "boş luk", "tire-li", "...", "ali\n"]:
            with self.subTest(username=username):
                self.assert_invalid("username", username=username)
        User(username="ali.veli_9", email="ali@example.com", password="x").full_clean()

    def test_email_is_required(self):
        self.assert_invalid("email", email="")

    def test_username_and_email_are_unique_ignoring_case(self):
        self.assert_invalid(username="AYSE")
        self.assert_invalid(email="AYSE@example.com")
        for username, email in [("ayse", "baska@example.com"), ("baska", "Ayse@Example.com")]:
            with self.subTest(username=username), self.assertRaises(IntegrityError), transaction.atomic():
                User.objects.create_user(username, email, "test-parola-123")

    def test_admin_can_add_user(self):
        admin = User.objects.create_superuser("yonetici", "yonetici@example.com", "test-parola-123")
        self.client.force_login(admin)
        response = self.client.post(
            reverse("admin:accounts_user_add"),
            {
                "username": "zeynep",
                "email": "zeynep@example.com",
                "usable_password": "true",
                "password1": "uzun-ve-zor-parola-42",
                "password2": "uzun-ve-zor-parola-42",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username="zeynep", email="zeynep@example.com").exists())


class RegisterViewTests(TestCase):
    def setUp(self):
        User.objects.create_user("Ayse", "ayse@example.com", "test-parola-123")

    def register(self, **overrides):
        data = {
            "email": "mehmet@example.com",
            "username": "mehmet",
            "password1": "uzun-ve-zor-parola-42",
            "password2": "uzun-ve-zor-parola-42",
            **overrides,
        }
        return self.client.post(reverse("accounts:register"), data)

    def test_register_logs_in_and_hides_email(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "email": "Mehmet@Example.com",
                "username": "mehmet",
                "password1": "uzun-ve-zor-parola-42",
                "password2": "uzun-ve-zor-parola-42",
            },
            follow=True,
        )
        self.assertRedirects(response, reverse("polls:home"))
        self.assertContains(response, "@mehmet")
        self.assertNotContains(response, "mehmet@example.com")
        self.assertEqual(User.objects.get(username="mehmet").email, "mehmet@example.com")

    def test_taken_email_and_username_are_reported_once(self):
        for field, value, message in [
            ("email", "AYSE@example.com", "Bu e-posta adresi zaten kayıtlı."),
            ("username", "ayse", "Bu kullanıcı adı alınmış."),
        ]:
            with self.subTest(field=field):
                response = self.register(**{field: value})
                self.assertContains(response, message, count=1)
        self.assertEqual(User.objects.count(), 1)

    def test_invalid_input_is_rejected(self):
        for overrides in [
            {"username": "boş luk"},
            {"password1": "kisa1", "password2": "kisa1"},
            {"password2": "baska-bir-parola-99"},
            {"email": ""},
        ]:
            with self.subTest(overrides=overrides):
                self.assertEqual(self.register(**overrides).status_code, 200)
        self.assertEqual(User.objects.count(), 1)


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ayse", "ayse@example.com", "test-parola-123")

    def login(self, email="ayse@example.com", password="test-parola-123", **extra):
        return self.client.post(reverse("accounts:login"), {"email": email, "password": password, **extra})

    def test_login_with_email_ignoring_case(self):
        self.assertRedirects(self.login(email="Ayse@Example.com"), reverse("polls:home"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.id)

    def test_wrong_credentials_give_the_same_message(self):
        for email, password in [("ayse@example.com", "yanlis"), ("yok@example.com", "test-parola-123")]:
            with self.subTest(email=email):
                self.assertContains(self.login(email, password), "E-posta veya parola hatalı.")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_next_is_followed_only_within_the_site(self):
        self.assertEqual(self.login(next="/kayit/")["Location"], "/kayit/")
        self.client.logout()
        self.assertEqual(self.login(next="https://kotu.example.com/")["Location"], reverse("polls:home"))

    def test_logged_in_users_are_sent_home(self):
        self.client.force_login(self.user)
        for name in ["accounts:register", "accounts:login"]:
            with self.subTest(name=name):
                self.assertRedirects(self.client.get(reverse(name)), reverse("polls:home"))

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("accounts:logout")), reverse("polls:home"))
        self.assertNotIn("_auth_user_id", self.client.session)
