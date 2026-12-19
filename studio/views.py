import logging

from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from . import coach, serializers, voice
from .models import Attempt, Profile, SavedWord, Turn
from .scenes import SCENES
from .forms import JoinForm

log = logging.getLogger(__name__)


def validated(serializer, request):
    fields = serializer(data=request.data)
    fields.is_valid(raise_exception=True)
    return fields.validated_data


def learner(user):
    return Profile.objects.get_or_create(user=user, defaults={"name": user.get_username()[:40]})[0]


def access(request, joining):
    if request.user.is_authenticated:
        return redirect("home")
    post = request.POST if request.method == "POST" else None
    form = JoinForm(post) if joining else AuthenticationForm(request, data=post)
    if post is not None:
        key = "access:" + request.META.get("REMOTE_ADDR", "unknown")
        cache.add(key, 0, 300)
        if cache.incr(key) > 25:
            return render(request, "access.html", dict(limited=True, joining=joining), status=429)
        if form.is_valid():
            if joining:
                with transaction.atomic():
                    user = form.save()
                    Profile.objects.create(
                        user=user, **{k: form.cleaned_data[k] for k in ("name", "level", "goal")}
                    )
            else:
                user = form.get_user()
            login(request, user)
            return redirect("home")
    return render(request, "access.html", dict(form=form, joining=joining))


@never_cache
@require_http_methods(["GET", "POST"])
def sign_in(request):
    return access(request, False)


@never_cache
@require_http_methods(["GET", "POST"])
def register(request):
    return access(request, True)


@never_cache
@login_required
def home(request):
    return render(request, "studio.html")


def summary(a):
    local = timezone.localtime(a.created)
    return dict(
        id=a.pk,
        scene=a.scene,
        text=a.text,
        hits=a.feedback["hits"],
        date=local.date().isoformat(),
        time=local.strftime("%d %b, %H:%M"),
    )


def recent(user):
    return list(Attempt.objects.filter(user=user)[:100])


def conversations(user, attempt):
    return list(
        Turn.objects.filter(user=user, attempt=attempt).values("question", "answer", "engine")[:24]
    )[::-1]


def wordbook(user):
    return list(
        SavedWord.objects.filter(user=user).values(
            "id", "term", "example", "meaning", "scene", "register", "learned"
        )
    )


@api_view(["GET", "PUT"])
def me(request):
    p = learner(request.user)
    if request.method == "PUT":
        data = validated(serializers.Preferences, request)
        for field, val in data.items():
            setattr(p, field, val)
        p.remote = p.remote and coach.configured()
        p.save()
    items = recent(request.user)
    suggested, level = coach.recommend(p, items)
    scenes = [
        dict(
            id=k,
            **{field: s[field] for field in ("title", "category", "level", "prompt", "dialogue")},
        )
        for k, s in SCENES.items()
    ]
    return Response(
        dict(
            profile=serializers.Preferences(p).data,
            scenes=scenes,
            suggested=suggested,
            level=level,
            history=[summary(a) for a in items],
            total=Attempt.objects.filter(user=request.user).count(),
            words=wordbook(request.user),
            chat=conversations(request.user, None),
            today=timezone.localdate(),
            ai=coach.configured(),
            whisper=bool(settings.WHISPER_MODEL),
        )
    )


@api_view(["POST"])
def practice(request):
    data = validated(serializers.Answer, request)
    p = learner(request.user)
    items = recent(request.user)
    _, level = coach.recommend(p, items)
    previous = next((a for a in items if a.scene == data["scene"]), None)
    learned = list(
        SavedWord.objects.filter(user=request.user, learned=True).values_list("term", flat=True)
    )
    feedback = coach.evaluate(p, data["scene"], data["text"], level, learned, previous)
    a = Attempt.objects.create(user=request.user, feedback=feedback, **data)
    return Response({**summary(a), "feedback": feedback, "chat": []}, status=201)


@api_view(["GET", "DELETE"])
def attempt(request, pk):
    a = get_object_or_404(Attempt, user=request.user, pk=pk)
    if request.method == "DELETE":
        a.delete()
        return Response(status=204)
    return Response({**summary(a), "feedback": a.feedback, "chat": conversations(request.user, a)})


@api_view(["POST"])
def chat(request):
    data = validated(serializers.Message, request)
    a = None
    if data.get("attempt"):
        a = get_object_or_404(Attempt, user=request.user, pk=data["attempt"])
    p = learner(request.user)
    items = recent(request.user)
    next_key, _ = coach.recommend(p, items)
    past = conversations(request.user, a)[::-1]
    saved = [w for w in wordbook(request.user) if not w["learned"]]
    answer, engine = coach.reply(
        p, data["question"], a or (items[0] if items else None), past, saved, next_key
    )
    turn = Turn.objects.create(
        user=request.user, attempt=a, question=data["question"], answer=answer, engine=engine
    )
    return Response(dict(question=turn.question, answer=answer, engine=engine), status=201)


@api_view(["POST"])
def save_word(request):
    data = validated(serializers.Bookmark, request)
    a = get_object_or_404(Attempt, user=request.user, pk=data["attempt"])
    try:
        word = a.feedback["words"][data["index"]]
    except IndexError:
        return Response({"detail": "This suggestion is unavailable."}, status=400)
    fields = {k: word[k] for k in ("meaning", "example", "register")}
    SavedWord.objects.get_or_create(
        user=request.user, term=word["term"], defaults=dict(scene=a.scene, **fields)
    )
    return Response(wordbook(request.user))


@api_view(["PATCH", "DELETE"])
def review(request, pk):
    w = get_object_or_404(SavedWord, user=request.user, pk=pk)
    if request.method == "PATCH":
        w.learned = validated(serializers.Review, request)["learned"]
        w.save(update_fields=["learned"])
    else:
        w.delete()
    return Response(wordbook(request.user))


@api_view(["DELETE"])
def clear_history(request):
    with transaction.atomic():
        for model in [Turn, Attempt, SavedWord]:
            model.objects.filter(user=request.user).delete()
    return Response(status=204)


@api_view(["POST"])
@parser_classes([MultiPartParser])
def transcribe(request):
    if not settings.WHISPER_MODEL:
        return Response(
            {"detail": "Server dictation is off. Use browser dictation or type."}, status=503
        )
    upload = request.FILES.get("audio")
    if (
        not upload
        or upload.size > 4 * 1024 * 1024
        or upload.content_type not in ("audio/webm", "video/webm")
    ):
        return Response({"detail": "Record up to 85 seconds of WebM audio (max 4 MB)."}, status=400)
    try:
        text = voice.recognize(upload)
    except Exception:
        log.warning("Local transcription unavailable or invalid audio.")
        return Response(
            {"detail": "Couldn’t transcribe. Try again or type your answer."}, status=422
        )
    if not text:
        return Response(
            {"detail": "No speech detected. Try again closer to the microphone."}, status=422
        )
    return Response({"text": text})
