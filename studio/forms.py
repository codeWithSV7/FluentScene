from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User


class JoinForm(UserCreationForm):
    name = forms.CharField(label="First name", max_length=40)
    level = forms.TypedChoiceField(
        choices=[(1, "Beginner"), (2, "Intermediate"), (3, "Advanced")], coerce=int
    )
    goal = forms.ChoiceField(
        choices=[
            ("Everyday", "Everyday conversation"),
            ("Work", "Work and interviews"),
            ("Travel", "Travel"),
        ]
    )

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("name", "username", "level", "goal")
