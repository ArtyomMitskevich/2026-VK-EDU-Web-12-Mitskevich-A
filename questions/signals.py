from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Answer
from .tasks import email_new_answer, publish_new_answer


@receiver(post_save, sender=Answer)
def notify_about_answer(sender, instance, created, raw, using, **kwargs):
    if created and not raw:
        transaction.on_commit(lambda: publish_new_answer.delay(instance.pk), using=using, robust=True)
        transaction.on_commit(lambda: email_new_answer.delay(instance.pk), using=using, robust=True)
