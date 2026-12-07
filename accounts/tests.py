from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from polls.models import Poll, Vote
from polls.tests import make_poll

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


class AccountTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ayse", "ayse@example.com", "test-parola-123")
        self.other = User.objects.create_user("veli", "veli@example.com", "test-parola-123")
        self.client.force_login(self.user)

    def edit(self, **overrides):
        data = {"email": "ayse@example.com", "username": "ayse", "current_password": "test-parola-123", **overrides}
        return self.client.post(reverse("accounts:edit_profile"), data)

    def test_pages_require_login(self):
        self.client.logout()
        for name in ["accounts:account", "accounts:edit_profile", "accounts:password", "accounts:delete_account", "polls:voted"]:
            with self.subTest(name=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("accounts:login"), response["Location"])

    def test_account_shows_only_own_information(self):
        response = self.client.get(reverse("accounts:account"))
        self.assertContains(response, "ayse@example.com")
        self.assertNotContains(response, "veli@example.com")
        self.assertContains(response, "Çıkış Yap")

    def test_edit_profile(self):
        self.assertRedirects(self.edit(email="Yeni@Example.com", username="Ayse.K"), reverse("accounts:account"))
        self.user.refresh_from_db()
        self.assertEqual((self.user.username, self.user.email), ("Ayse.K", "yeni@example.com"))

    def test_edit_profile_rejects_bad_input(self):
        for overrides, message in [
            ({"current_password": "yanlis", "username": "yeniad"}, "Parola hatalı."),
            ({"email": "VELI@example.com"}, "Bu e-posta adresi zaten kayıtlı."),
            ({"username": "Veli"}, "Bu kullanıcı adı alınmış."),
        ]:
            with self.subTest(overrides=overrides):
                response = self.edit(**overrides)
                self.assertContains(response, message, count=1)
                # The menu still belongs to the saved account, not the rejected input.
                self.assertContains(response, 'title="@ayse"')
        self.user.refresh_from_db()
        self.assertEqual((self.user.username, self.user.email), ("ayse", "ayse@example.com"))

    def test_change_password_keeps_session(self):
        data = {
            "old_password": "test-parola-123",
            "new_password1": "bambaska-zor-parola-7",
            "new_password2": "bambaska-zor-parola-7",
        }
        self.assertRedirects(self.client.post(reverse("accounts:password"), data), reverse("accounts:account"))
        self.assertEqual(self.client.get(reverse("accounts:account")).status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("bambaska-zor-parola-7"))

    def test_delete_account_needs_password(self):
        own = make_poll(self.user)
        foreign = make_poll(self.other, "Velinin sorusu")
        Vote.objects.create(poll=foreign, option=foreign.options.first(), user=self.user, voter_key=f"u:{self.user.id}")
        url = reverse("accounts:delete_account")

        self.assertContains(self.client.post(url, {"current_password": "yanlis"}), "Parola hatalı.")
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

        self.assertRedirects(self.client.post(url, {"current_password": "test-parola-123"}), reverse("polls:home"))
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
        self.assertFalse(Poll.objects.filter(pk=own.pk).exists())
        self.assertEqual(foreign.votes.count(), 1)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_superuser_cannot_delete_account_here(self):
        admin = User.objects.create_superuser("yonetici", "yonetici@example.com", "test-parola-123")
        self.client.force_login(admin)
        self.client.post(reverse("accounts:delete_account"), {"current_password": "test-parola-123"})
        self.assertTrue(User.objects.filter(pk=admin.pk).exists())

    def test_voted_polls_page(self):
        voted = make_poll(self.other, "Oy verdiğim soru")
        make_poll(self.other, "Oy vermediğim soru")
        Vote.objects.create(poll=voted, option=voted.options.first(), user=self.user, voter_key=f"u:{self.user.id}")
        Vote.objects.create(poll=voted, option=voted.options.first(), voter_key="a:baskasi")
        response = self.client.get(reverse("polls:voted"))
        self.assertContains(response, "Oy verdiğim soru")
        self.assertNotContains(response, "Oy vermediğim soru")
        self.assertEqual(response.context["page"][0].total_votes, 2)
