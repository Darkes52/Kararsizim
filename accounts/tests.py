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
