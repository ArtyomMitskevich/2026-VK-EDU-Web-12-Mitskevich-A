import requests
from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.core.mail import EmailMessage

from .models import Answer
from .realtime import question_channel
from .sidebar import BEST_MEMBERS_KEY, POPULAR_TAGS_KEY, best_members, popular_tags


@shared_task
def refresh_popular_tags():
    cache.set(POPULAR_TAGS_KEY, popular_tags())


@shared_task
def refresh_best_members():
    cache.set(BEST_MEMBERS_KEY, best_members())


@shared_task(autoretry_for=(requests.ConnectionError, requests.Timeout), retry_backoff=True)
def publish_new_answer(answer_id):
    if not settings.CENTRIFUGO_HTTP_API_KEY:
        return
    question_id = Answer.objects.filter(pk=answer_id).values_list("question_id", flat=True).first()
    if question_id is None:
        return
    response = requests.post(
        f"{settings.CENTRIFUGO_API_URL.rstrip('/')}/publish",
        headers={"X-API-Key": settings.CENTRIFUGO_HTTP_API_KEY},
        json={"channel": question_channel(question_id), "data": {"answer_id": answer_id}},
        timeout=5,
    )
    response.raise_for_status()
    error = response.json().get("error")
    if error:
        raise RuntimeError(f"Centrifugo: {error}")


@shared_task
def email_new_answer(answer_id):
    answer = Answer.objects.select_related("question__author").filter(pk=answer_id).first()
    if answer is None or not answer.question.author.email:
        return
    question = answer.question
    link = f"{settings.SITE_URL}{question.get_absolute_url()}"
    EmailMessage(
        subject="Новый ответ на ваш вопрос",
        body=f'На вопрос «{question.title}» появился новый ответ.\n\n{link}',
        to=[question.author.email],
    ).send()
