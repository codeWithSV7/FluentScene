"""Run with python manage.py test. No paid services or microphone required."""

from pathlib import Path
from unittest.mock import patch
import json

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from . import coach
from .models import Attempt, Profile, SavedWord, Turn
from .scenes import SCENES


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    COACH_URL="",
    WHISPER_MODEL="",
)
class StudioTests(TestCase):
    def setUp(self):
        cache.clear()
        self.api = APIClient()
        self.user = User.objects.create_user("reader")
        self.profile = Profile.objects.create(user=self.user, name="Maya")
        self.api.force_login(self.user)

    def answer(self, text="She want a iced coffee. It came hot. He gave her a free cookie."):
        result = self.api.post("/api/attempts/", {"scene": "coffee", "text": text}, format="json")
        self.assertEqual(result.status_code, 201)
        return result.json()

    def test_unauthenticated(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(self.client.get("/api/me/").status_code, 403)
        self.assertEqual(self.client.post("/api/coach/").status_code, 403)

    def test_registration_login_logout(self):
        data = {
            "name": "Sam",
            "username": "sam",
            "level": 2,
            "goal": "Work",
            "password1": "pass-demo-A22*now",
            "password2": "pass-demo-A22*now",
        }
        self.assertRedirects(self.client.post("/register/", data), "/")
        self.assertEqual(self.client.get("/api/me/").json()["profile"]["goal"], "Work")
        self.assertNotEqual(User.objects.get(username="sam").password, data["password1"])
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.client.post("/logout/")
        self.assertEqual(self.client.get("/api/me/").status_code, 403)
        self.assertRedirects(
            self.client.post("/login/", {"username": "sam", "password": data["password1"]}), "/"
        )

    def test_csrf(self):
        c = APIClient(enforce_csrf_checks=True)
        c.force_login(self.user)
        self.assertEqual(c.post("/api/coach/", {"question": "Hello"}).status_code, 403)
        c.get("/")
        self.assertEqual(
            c.post(
                "/api/coach/", {"question": "Hello"}, HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value
            ).status_code,
            201,
        )

    def test_validation(self):
        for text in ("  ", "a" * 1801, "123456"):
            self.assertEqual(
                self.api.post("/api/attempts/", {"scene": "coffee", "text": text}).status_code, 400
            )
        self.assertEqual(
            self.api.post("/api/attempts/", {"scene": "unknown", "text": "Hello"}).status_code, 400
        )
        self.assertEqual(self.api.post("/api/words/", {"attempt": 4, "index": -1}).status_code, 400)
        self.assertEqual(self.api.post("/api/coach/", {"question": " "}).status_code, 400)
        self.assertEqual(Attempt.objects.count(), 0)

    def test_guided_feedback(self):
        a = self.answer()
        self.assertEqual(a["feedback"]["engine"], "Guided")
        self.assertEqual(a["hits"], 3)
        self.assertIn("She wants an iced coffee", a["feedback"]["version"])
        self.assertEqual(a["feedback"]["words"][0]["term"], "on the house")
        self.assertEqual(self.answer("He is fixing a motorcycle.")["hits"], 0)
        self.assertEqual(
            self.answer("The customer was very happy.")["feedback"]["words"][0]["term"], "delighted"
        )
        self.assertFalse(coach.grammar("If she were ready, she would help.")[0])
        self.assertEqual(self.api.get(f"/api/attempts/{a['id']}/").json(), a)

    def test_all_lessons(self):
        self.assertEqual(len(SCENES), 5)
        for key, item in SCENES.items():
            self.assertEqual(len(item["dialogue"]), 6)
            for ext in ["mp4", "mp3", "webp", "vtt"]:
                self.assertGreater(
                    (Path(settings.BASE_DIR) / "static" / "films" / f"{key}.{ext}").stat().st_size,
                    250,
                )
            data = coach.evaluate(self.profile, key, item["sample"], 2, [])
            self.assertEqual(data["hits"], 3, key)
            self.assertEqual(len(data["words"]), 3)
            self.assertTrue(data["follow"])

    def test_student_boundaries(self):
        a = self.answer()
        data = dict(attempt=a["id"], index=0)
        pk = self.api.post("/api/words/", data).json()[0]["id"]
        self.api.post("/api/coach/", dict(attempt=a["id"], question="Quiz me"))
        self.api.force_login(User.objects.create_user("second"))
        for method, path, body in [
            ("get", f"/api/attempts/{a['id']}/", {}),
            ("delete", f"/api/attempts/{a['id']}/", {}),
            ("post", "/api/words/", data),
            ("patch", f"/api/words/{pk}/", dict(learned=True)),
            ("delete", f"/api/words/{pk}/", {}),
            ("post", "/api/coach/", dict(attempt=a["id"], question="Explain")),
        ]:
            self.assertEqual(getattr(self.api, method)(path, body).status_code, 404)
        me = self.api.get("/api/me/").json()
        self.assertFalse(me["history"] or me["chat"] or me["words"])
        self.api.delete("/api/history/")
        self.assertEqual(
            [Attempt.objects.count(), Turn.objects.count(), SavedWord.objects.count()], [1, 1, 1]
        )

    def test_wordbook_and_quiz(self):
        a = self.answer()
        for _ in range(2):
            saved = self.api.post("/api/words/", dict(attempt=a["id"], index=0)).json()
            self.assertEqual(len(saved), 1)
        self.assertIn(
            "clue", self.api.post("/api/coach/", dict(question="Quiz me")).json()["answer"]
        )
        self.assertIn(
            "Yes",
            self.api.post("/api/coach/", dict(question="The cookie was on the house")).json()[
                "answer"
            ],
        )
        url = f"/api/words/{saved[0]['id']}/"
        self.assertTrue(self.api.patch(url, dict(learned=True), format="json").json()[0]["learned"])
        self.assertFalse(self.api.delete(url).json())
        self.api.delete("/api/history/")
        self.assertFalse(Attempt.objects.exists() or Turn.objects.exists())
        self.assertTrue(Profile.objects.exists())

    def test_preferences(self):
        prefs = self.api.get("/api/me/").json()["profile"]
        prefs.update(goal="Work", level=3, speed=1, remote=True)
        updated = self.api.put("/api/me/", prefs, format="json").json()
        self.assertEqual(updated["suggested"], "interview")
        self.assertFalse(updated["profile"]["remote"])
        prefs["speed"] = 99
        self.assertEqual(self.api.put("/api/me/", prefs, format="json").status_code, 400)

    def test_adapts(self):
        self.answer()
        self.answer()
        data = self.api.get("/api/me/").json()
        self.assertEqual(data["level"], 2)
        self.assertNotEqual(data["suggested"], "coffee")
        self.assertEqual(data["total"], 2)

    @override_settings(
        COACH_MODEL="example", COACH_URL="https://example.invalid/v1/chat/completions"
    )
    @patch("studio.coach.urllib.request.build_opener")
    def test_model_opt_in_and_fallback(self, opener):
        self.answer()
        opener.assert_not_called()
        self.profile.remote = True
        self.profile.save()
        result = opener.return_value.open.return_value.__enter__.return_value

        def simulate(data):
            result.read.return_value = json.dumps(
                {"choices": [{"message": {"content": json.dumps(data)}}]}
            ).encode()

        simulate(
            {
                "tip": "Try a connector.",
                "version": "She ordered an iced coffee.",
                "follow": "What would you do?",
                "edits": [{"before": "made up", "after": "other", "why": "none"}],
                "words": [{}],
            }
        )
        a = self.answer()
        self.assertEqual(a["feedback"]["engine"], "AI")
        self.assertEqual(a["feedback"]["edits"], [])
        self.assertEqual(len(a["feedback"]["words"]), 3)
        simulate({"answer": "Try saying it politely."})
        self.assertEqual(
            self.api.post("/api/coach/", {"question": "How do I apologise?"}).json()["engine"], "AI"
        )
        simulate({"tip": False})
        self.assertEqual(self.answer()["feedback"]["engine"], "Guided")
        opener.return_value.open.side_effect = TimeoutError
        self.assertEqual(self.answer()["feedback"]["engine"], "Guided")

    def test_dictation_limits(self):
        self.assertEqual(self.api.post("/api/transcribe/").status_code, 503)
        with (
            self.settings(WHISPER_MODEL="tiny.en"),
            patch("studio.voice.recognize", return_value="Hello") as stt,
        ):
            self.assertEqual(
                self.api.post(
                    "/api/transcribe/", dict(audio=SimpleUploadedFile("test.txt", b"bad"))
                ).status_code,
                400,
            )
            stt.assert_not_called()
            data = self.api.post(
                "/api/transcribe/",
                dict(audio=SimpleUploadedFile("test.webm", b"ok", content_type="audio/webm")),
            )
            self.assertEqual(data.json()["text"], "Hello")
