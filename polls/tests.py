from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .models import Option, Poll, Vote
from .utils import poll_results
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


def make_poll(author, question="Sinema mı, restoran mı?", texts=("Sinema", "Restoran")):
    poll = Poll.objects.create(author=author, question=question)
    for order, text in enumerate(texts):
        Option.objects.create(poll=poll, text=text, order=order)
    return poll


class PollCreateTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ayse", "ayse@example.com", "test-parola-123")
        self.url = reverse("polls:create")

    def create(self, *options, **fields):
        data = {"question": "Hangisini yapayım?", "description": "", "options": list(options), **fields}
        return self.client.post(self.url, data)

    def test_guest_is_sent_to_login_with_a_message(self):
        response = self.client.get(self.url, follow=True)
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={self.url}")
        self.assertContains(response, "Anket oluşturmak için giriş yap")
        self.create("a", "b")
        self.assertFalse(Poll.objects.exists())

    def test_member_creates_poll_with_ordered_options(self):
        self.client.force_login(self.user)
        response = self.create(" Sinema ", "", "Restoran", "Ev")
        poll = Poll.objects.get()
        self.assertRedirects(response, reverse("polls:detail", args=[poll.id]))
        self.assertEqual(poll.author, self.user)
        self.assertEqual([(o.order, o.text) for o in poll.options.all()], [(0, "Sinema"), (1, "Restoran"), (2, "Ev")])

    def test_invalid_polls_are_rejected_and_input_is_kept(self):
        self.client.force_login(self.user)
        cases = [
            (["Tek", "  "], {}, "en az 2, en fazla 5"),
            (["a", "b", "c", "d", "e", "f"], {}, "en az 2, en fazla 5"),
            (["İki", "iki"], {}, "birden fazla kez"),
            (["a" * 101, "b"], {}, "en fazla 100 karakter"),
            (["Sinema", "Restoran"], {"question": "Ne?"}, "Sinema"),
        ]
        for options, fields, expected in cases:
            with self.subTest(options=options, fields=fields):
                response = self.create(*options, **fields)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, expected)
        self.assertFalse(Poll.objects.exists())
        self.assertFalse(Option.objects.exists())


class PollPagesTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ayse", "ayse@example.com", "test-parola-123")

    def test_empty_home(self):
        self.assertContains(self.client.get("/"), "İlk kararsızlığı sen paylaş!")

    def test_sorting_and_pagination(self):
        popular = make_poll(self.user, "En çok oy alan anket")
        Vote.objects.create(poll=popular, option=popular.options.first(), voter_key="a:1")
        for i in range(10):
            make_poll(self.user, f"Soru numarası {i}")

        newest = self.client.get("/")
        self.assertEqual(len(newest.context["page"]), 10)
        self.assertNotContains(newest, "En çok oy alan anket")
        self.assertContains(self.client.get("/?sayfa=2"), "En çok oy alan anket")

        by_votes = self.client.get("/?sirala=populer")
        self.assertEqual(by_votes.context["page"][0], popular)
        self.assertContains(by_votes, "?sirala=populer&amp;sayfa=2")
        self.assertEqual(self.client.get("/?sirala=sacma&sayfa=999").status_code, 200)

    def test_query_count_does_not_grow_with_polls(self):
        make_poll(self.user)
        with self.assertNumQueries(3):
            self.client.get("/")
        for i in range(5):
            make_poll(self.user, f"Soru numarası {i}")
        with self.assertNumQueries(3):
            self.client.get("/")

    def test_detail_and_user_pages_never_show_email(self):
        poll = make_poll(self.user)
        other = User.objects.create_user("veli", "veli@example.com", "test-parola-123")
        make_poll(other, "Velinin kendi sorusu")
        for url in ["/", reverse("polls:detail", args=[poll.id]), "/u/AYSE/"]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, "Sinema mı, restoran mı?")
                self.assertContains(response, "@ayse")
                self.assertNotContains(response, "@example.com")
        self.assertNotContains(self.client.get("/u/ayse/"), "Velinin kendi sorusu")
        self.assertEqual(self.client.get("/u/yok/").status_code, 404)
        self.assertEqual(self.client.get("/anket/999999/").status_code, 404)


class PollOwnerTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user("ayse", "ayse@example.com", "test-parola-123")
        self.other = User.objects.create_user("veli", "veli@example.com", "test-parola-123")
        self.poll = make_poll(self.owner)
        self.close_url = reverse("polls:close", args=[self.poll.id])
        self.delete_url = reverse("polls:delete", args=[self.poll.id])

    def test_only_owner_sees_and_uses_management(self):
        for user, status in [(None, 302), (self.other, 403)]:
            with self.subTest(user=user):
                if user:
                    self.client.force_login(user)
                self.assertNotContains(self.client.get(reverse("polls:detail", args=[self.poll.id])), "Anketi sil")
                self.assertEqual(self.client.post(self.close_url).status_code, status)
                self.assertEqual(self.client.post(self.delete_url).status_code, status)
        self.assertTrue(Poll.objects.get().is_active)

    def test_owner_closes_and_deletes_with_post_only(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.close_url).status_code, 405)
        self.assertEqual(self.client.get(self.delete_url).status_code, 405)

        response = self.client.post(self.close_url, follow=True)
        self.assertContains(response, "Bu anket oylamaya kapandı")
        self.assertFalse(Poll.objects.get().is_active)

        self.assertRedirects(self.client.post(self.delete_url), "/")
        self.assertFalse(Poll.objects.exists())


class VotingTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user("ayse", "ayse@example.com", "test-parola-123")
        self.voter = User.objects.create_user("veli", "veli@example.com", "test-parola-123")
        self.poll = make_poll(self.author)
        self.first, self.second = self.poll.options.all()
        self.url = reverse("polls:vote", args=[self.poll.id])
        self.detail_url = reverse("polls:detail", args=[self.poll.id])

    def vote(self, option=None, client=None, **extra):
        option_id = (option or self.first).id
        return (client or self.client).post(self.url, {"option": option_id}, headers={"accept": "application/json"}, **extra)

    def test_guest_vote_sets_cookie_and_returns_results(self):
        response = self.vote()
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual((data["selected"], data["total"]), (self.first.id, 1))
        self.assertEqual([o["percent"] for o in data["options"]], [100, 0])
        cookie = response.cookies["kz_voter"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        vote = Vote.objects.get()
        self.assertTrue(vote.voter_key.startswith("a:"))
        self.assertIsNone(vote.user)
        self.assertNotIn(b"@example.com", response.content)

    def test_guest_cannot_vote_twice(self):
        self.vote()
        response = self.vote(self.second)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["selected"], self.first.id)
        self.assertEqual(Vote.objects.count(), 1)

    def test_tampered_cookie_is_ignored(self):
        self.client.cookies["kz_voter"] = "sahte-deger"
        self.assertEqual(self.vote().status_code, 200)
        self.assertNotEqual(Vote.objects.get().voter_key, "a:sahte-deger")

    def test_member_vote_counts_once_across_devices(self):
        self.client.force_login(self.voter)
        self.assertEqual(self.vote().status_code, 200)
        self.assertEqual(Vote.objects.get().voter_key, f"u:{self.voter.id}")
        other_device = self.client_class()
        other_device.force_login(self.voter)
        self.assertEqual(self.vote(self.second, client=other_device).status_code, 409)

    def test_guest_who_logs_in_cannot_vote_again(self):
        self.vote()
        self.client.force_login(self.voter)
        self.assertEqual(self.vote(self.second).status_code, 409)
        self.assertEqual(Vote.objects.count(), 1)

    def test_closed_poll_and_foreign_option_are_rejected(self):
        other = make_poll(self.author, "Çay mı, kahve mi?", ("Çay", "Kahve"))
        self.assertEqual(self.vote(other.options.first()).status_code, 400)
        for bad in ["", "abc", "999999999999999999999"]:
            with self.subTest(option=bad):
                response = self.client.post(self.url, {"option": bad}, headers={"accept": "application/json"})
                self.assertEqual(response.status_code, 400)
        self.poll.is_active = False
        self.poll.save()
        response = self.vote()
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("options", response.json())
        self.assertFalse(Vote.objects.exists())

    def test_csrf_is_required_and_get_is_not_allowed(self):
        strict = self.client_class(enforce_csrf_checks=True)
        self.assertEqual(self.vote(client=strict).status_code, 403)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.assertFalse(Vote.objects.exists())

    def test_plain_form_post_redirects(self):
        response = self.client.post(self.url, {"option": self.first.id}, follow=True)
        self.assertRedirects(response, self.detail_url)
        self.assertContains(response, "Oyun kaydedildi.")
        self.assertContains(response, "%100 · 1 oy")

    def test_results_are_hidden_until_allowed(self):
        Vote.objects.create(poll=self.poll, option=self.first, voter_key="a:baskasi")
        self.assertNotContains(self.client.get(self.detail_url), "%100")

        self.client.force_login(self.author)
        owner_view = self.client.get(self.detail_url)
        self.assertContains(owner_view, "%100 · 1 oy")
        self.assertTrue(owner_view.context["can_vote"])
        self.client.logout()

        self.poll.is_active = False
        self.poll.save()
        self.assertContains(self.client.get(self.detail_url), "%100 · 1 oy")

    def test_percentages_add_up_to_100(self):
        poll = make_poll(self.author, "Üç seçenekli soru", ("a", "b", "c"))
        for i, option in enumerate(poll.options.all()):
            Vote.objects.create(poll=poll, option=option, voter_key=f"a:{i}")
        options, total = poll_results(poll)
        self.assertEqual(total, 3)
        self.assertEqual([o.percent for o in options], [34, 33, 33])

    def test_voted_badge_on_cards(self):
        self.assertNotContains(self.client.get("/"), "Oy verdin")
        self.vote()
        for url in ["/", "/u/ayse/"]:
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), "Oy verdin ✓")


class NotFoundPageTests(TestCase):
    def test_own_404_page_is_used(self):
        for url in ["/boyle-bir-sayfa-yok/", "/anket/999999/", "/u/yok/"]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, "Bu sayfa da kararsız kalmış", status_code=404)
                self.assertTemplateUsed(response, "404.html")
