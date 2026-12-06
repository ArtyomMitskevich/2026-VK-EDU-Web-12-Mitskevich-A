from django.apps import AppConfig


class QuestionsConfig(AppConfig):
    name = 'questions'
    verbose_name = 'Вопросы и ответы'

    def ready(self):
        from . import signals
