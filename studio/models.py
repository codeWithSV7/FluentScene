from django.conf import settings
from django.db import models


class Profile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    name = models.CharField(max_length=40)
    level = models.PositiveSmallIntegerField(default=1)
    goal = models.CharField(max_length=28, default="Everyday")
    voice = models.BooleanField(default=True)
    speed = models.FloatField(default=1.0)
    remote = models.BooleanField(default=False)


class Attempt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    scene = models.CharField(max_length=30)
    text = models.TextField()
    feedback = models.JSONField()
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["user", "scene"])]


class Turn(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    attempt = models.ForeignKey(Attempt, null=True, on_delete=models.CASCADE)
    question = models.TextField()
    answer = models.TextField()
    engine = models.CharField(max_length=30)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class SavedWord(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    term = models.CharField(max_length=80)
    meaning = models.CharField(max_length=350)
    example = models.CharField(max_length=450)
    register = models.CharField(max_length=80)
    scene = models.CharField(max_length=30)
    learned = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "term"], name="one_word_per_learner")
        ]
        ordering = ["learned", "-id"]
