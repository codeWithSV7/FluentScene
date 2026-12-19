from rest_framework import serializers as s
from .scenes import SCENES


class Answer(s.Serializer):
    scene = s.ChoiceField(choices=list(SCENES))
    text = s.CharField(min_length=3, max_length=1800)

    def validate_text(self, value):
        if not any(c.isalpha() for c in value):
            raise s.ValidationError("Try a few words about the scene.")
        return value


class Message(s.Serializer):
    attempt = s.IntegerField(required=False, min_value=1, allow_null=True)
    question = s.CharField(max_length=1000)


class Preferences(s.Serializer):
    name = s.CharField(max_length=40)
    level = s.ChoiceField(choices=[1, 2, 3])
    goal = s.ChoiceField(choices=["Everyday", "Work", "Travel"])
    speed = s.FloatField(min_value=0.8, max_value=1.2)
    voice = s.BooleanField()
    remote = s.BooleanField()

    def validate_speed(self, value):
        if value not in (0.8, 1, 1.2):
            raise s.ValidationError("Select one of the three speaking speeds.")
        return value


class Bookmark(s.Serializer):
    attempt = s.IntegerField(min_value=1)
    index = s.IntegerField(min_value=0, max_value=4)


class Review(s.Serializer):
    learned = s.BooleanField()
