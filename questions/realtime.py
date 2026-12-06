from datetime import timedelta

import jwt
from django.conf import settings
from django.utils import timezone


def question_channel(question_id):
    return f"questions:{question_id}"


def connection_token(user):
    return jwt.encode(
        {"sub": str(user.pk) if user.is_authenticated else "",
         "exp": timezone.now() + timedelta(hours=1)},
        settings.CENTRIFUGO_CLIENT_TOKEN_HMAC_SECRET_KEY,
        algorithm="HS256",
    )
