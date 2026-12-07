from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .models import Option, Poll, Vote
from .validators import validate_option_texts


class OptionRuleTests(TestCase):
    def test_between_two_and_five_options(self):
        for count in [2, 5]:
            validate_option_texts([f"seçenek {i}" for i in range(count)])
        for count in [0, 1, 6]:
            with self.subTest(count=count), self.assertRaises(ValidationError):
                validate_option_texts([f"seçenek {i}" for i in range(count)])

    def test_duplicate_texts_are_rejected(self):
        with self.assertRaises(ValidationError):
            validate_option_texts(["Sinema", " sinema "])


class VoteModelTests(TestCase):
    def setUp(self):
        author = User.objects.create_user("ayse", "ayse@example.com", "test-parola-123")
        self.poll = Poll.objects.create(author=author, question="Sinema mı, restoran mı?")
        self.cinema = Option.objects.create(poll=self.poll, text="Sinema", order=0)
        self.dinner = Option.objects.create(poll=self.poll, text="Restoran", order=1)

    def test_one_vote_per_voter_key(self):
        Vote.objects.create(poll=self.poll, option=self.cinema, voter_key="a:abc")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Vote.objects.create(poll=self.poll, option=self.dinner, voter_key="a:abc")
        Vote.objects.create(poll=self.poll, option=self.dinner, voter_key="a:def")
        self.assertEqual(self.poll.votes.count(), 2)

    def test_option_must_belong_to_poll(self):
        other = Poll.objects.create(author=self.poll.author, question="Çay mı, kahve mi?")
        with self.assertRaises(ValidationError):
            Vote(poll=other, option=self.cinema, voter_key="a:abc").full_clean()

    def test_votes_survive_account_deletion(self):
        voter = User.objects.create_user("veli", "veli@example.com", "test-parola-123")
        Vote.objects.create(poll=self.poll, option=self.cinema, user=voter, voter_key=f"u:{voter.id}")
        voter.delete()
        self.assertIsNone(self.poll.votes.get().user)


class PollAdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("yonetici", "yonetici@example.com", "test-parola-123")
        self.client.force_login(self.admin)

    def add_poll(self, *texts):
        data = {
            "author": self.admin.id,
            "question": "Hangisini yapayım?",
            "description": "",
            "is_active": "on",
            "options-TOTAL_FORMS": len(texts),
            "options-INITIAL_FORMS": 0,
            "options-MIN_NUM_FORMS": 2,
            "options-MAX_NUM_FORMS": 5,
        }
        for i, text in enumerate(texts):
            data[f"options-{i}-text"] = text
            data[f"options-{i}-order"] = min(i, 4)
        return self.client.post(reverse("admin:polls_poll_add"), data)

    def test_add_poll_with_options(self):
        self.assertEqual(self.add_poll("Sinema", "Restoran").status_code, 302)
        self.assertEqual(Poll.objects.get().options.count(), 2)

    def test_invalid_option_sets_are_rejected(self):
        for texts in [("Tek",), ("a", "b", "c", "d", "e", "f"), ("Aynı", "aynı")]:
            with self.subTest(texts=texts):
                self.assertEqual(self.add_poll(*texts).status_code, 200)
        self.assertFalse(Poll.objects.exists())

    def test_list_shows_total_votes_and_poll_can_be_deleted(self):
        self.add_poll("Sinema", "Restoran")
        poll = Poll.objects.get()
        Vote.objects.create(poll=poll, option=poll.options.first(), voter_key="a:abc")
        response = self.client.get(reverse("admin:polls_poll_changelist"))
        self.assertContains(response, '<td class="field-total_votes">1</td>', html=True)

        response = self.client.post(reverse("admin:polls_poll_delete", args=[poll.id]), {"post": "yes"})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Poll.objects.exists() or Option.objects.exists() or Vote.objects.exists())
