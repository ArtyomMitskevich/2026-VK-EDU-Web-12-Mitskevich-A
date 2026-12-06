from datetime import timedelta

from dateutil.relativedelta import relativedelta
from django.contrib.auth import get_user_model
from django.db.models import Count, OuterRef, Subquery, Sum
from django.db.models.functions import Greatest
from django.utils import timezone

from .models import Answer, Question, Tag


POPULAR_TAGS_KEY = "sidebar:popular-tags"
BEST_MEMBERS_KEY = "sidebar:best-members"


def popular_tags():
    since = timezone.now() - relativedelta(months=3)
    tags = (
        Tag.objects.filter(questions__created_at__gte=since)
        .annotate(question_count=Count("questions"))
        .order_by("-question_count", "pk")[:10]
    )
    return list(tags)


def best_members():
    since = timezone.now() - timedelta(days=7)

    def best_rating(model):
        return (
            model.objects.filter(author_id=OuterRef("pk"), created_at__gte=since)
            .annotate(rating=Sum("likes__value", default=0))
            .order_by("-rating")
            .values("rating")[:1]
        )

    members = (
        get_user_model().objects.select_related("profile")
        .annotate(rating=Greatest(Subquery(best_rating(Question)), Subquery(best_rating(Answer))))
        .filter(rating__isnull=False)
        .order_by("-rating", "pk")[:10]
    )
    return list(members)
