from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.db import connection
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Answer, AnswerLike, Question, QuestionLike, Tag
from .sidebar import BEST_MEMBERS_KEY, POPULAR_TAGS_KEY
from .tasks import email_new_answer, refresh_best_members, refresh_popular_tags


class SearchTests(TestCase):
    def test_title_text_prefix_and_gin_index(self):
        author = User.objects.create_user("author")
        title_match = Question.objects.create(author=author, title="Контроллер", text="Описание")
        text_match = Question.objects.create(author=author, title="Настройка", text="Питание контроллера")
        Question.objects.create(author=author, title="Двигатель", text="Настройка")
        url = reverse("search_suggestions")
        self.assertEqual(self.client.get(url, {"q": "!"}).json(), {"results": []})
        results = self.client.get(url, {"q": "контрол"}).json()["results"]
        self.assertCountEqual(
            [result["url"] for result in results],
            [title_match.get_absolute_url(), text_match.get_absolute_url()],
        )
        self.assertContains(self.client.get("/", {"q": "контроллера"}), "Результаты поиска")
        with connection.cursor() as cursor:
            cursor.execute("SELECT indexdef FROM pg_indexes WHERE indexname = 'question_search_gin'")
            self.assertIn("USING gin", cursor.fetchone()[0])


@override_settings(CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}})
class SidebarTests(TestCase):
    def test_time_windows_fallback_and_refresh(self):
        author = User.objects.create_user("author")
        answerer = User.objects.create_user("answerer")
        former_author = User.objects.create_user("former")
        recent = Question.objects.create(author=author, title="Новый", text="Текст")
        old = Question.objects.create(author=former_author, title="Старый", text="Текст")
        Question.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=120))
        QuestionLike.objects.create(question=old, user=author, value=1)
        live_tag = Tag.objects.create(name="Новый тег", slug="new")
        old_tag = Tag.objects.create(name="Старый тег", slug="old")
        recent.tags.add(live_tag)
        old.tags.add(old_tag)
        answer = Answer.objects.create(question=old, author=answerer, text="Свежий ответ")
        AnswerLike.objects.create(answer=answer, user=author, value=1)

        cache.clear()
        self.assertEqual(list(self.client.get("/").context["popular_tags"]), [live_tag])
        self.assertEqual(cache.get(BEST_MEMBERS_KEY), [answerer, author])

        recent.tags.clear()
        self.assertEqual(list(self.client.get("/").context["popular_tags"]), [live_tag])
        refresh_popular_tags()
        refresh_best_members()
        self.assertEqual(cache.get(POPULAR_TAGS_KEY), [])
        self.assertEqual(cache.get(BEST_MEMBERS_KEY), [answerer, author])


class NewAnswerTests(TestCase):
    @override_settings(
        MAILERS={"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}},
        SITE_URL="http://localhost:8000",
    )
    def test_notifications_and_answer_fragment(self):
        author = User.objects.create_user("author", email="author@example.com")
        reader = User.objects.create_user("reader")
        question = Question.objects.create(author=author, title="Схема", text="Текст")
        first = Answer.objects.create(question=question, author=author, text="Первый", is_correct=True)
        Answer.objects.create(question=question, author=author, text="Второй")
        self.client.force_login(reader)
        with (
            patch("questions.signals.publish_new_answer.delay") as publish,
            patch("questions.signals.email_new_answer.delay") as email,
            self.captureOnCommitCallbacks(execute=True) as callbacks,
        ):
            self.client.post(question.get_absolute_url(), {"text": "Новое решение"})
            publish.assert_not_called()
            email.assert_not_called()

        answer = Answer.objects.get(text="Новое решение")
        self.assertEqual(len(callbacks), 2)
        publish.assert_called_once_with(answer.pk)
        email.assert_called_once_with(answer.pk)
        self.assertEqual(list(self.client.get(question.get_absolute_url()).context["answers"]), [first, answer])
        fragment = self.client.get(reverse("question_answers", args=[question.pk]))
        self.assertContains(fragment, f'id="answer-{answer.pk}"')
        self.assertNotContains(fragment, "Второй")
        self.assertNotContains(fragment, "data-correct-url")
        email_new_answer(answer.pk)
        self.assertEqual(mail.outbox[0].to, [author.email])
        self.assertIn(f"http://localhost:8000{question.get_absolute_url()}", mail.outbox[0].body)
