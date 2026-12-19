# FluentScene

**Watch a 30-second conversation. Retell it in English. Practise a more natural way to say it with Mira.**

FluentScene is a Django application for scenario-based spoken English practice. Each learner gets a private practice history, a vocabulary notebook and a personal coach. The starter version runs locally without an API key. Connect a language model for open-ended conversation.

![FluentScene practice screen showing a café conversation and Mira's prompt](docs/practice.png)

## Run on Windows

1. Install 64-bit Python 3.11 or 3.12. Include Python in PATH during installation.
2. Download this repository as a ZIP and extract it, or clone it with Git.
3. Double-click **Start-FluentScene.bat**. The first run needs internet access for the Python packages. The launcher creates an isolated environment, prepares SQLite, collects the assets and opens [the app](http://127.0.0.1:8000).
4. Choose **Create account**. Enter your first name, choose a username, set a password and select your English level and goal. There are no default credentials.
5. Play a scene. After the question, select **Record answer** and allow microphone access. Stop, check the transcript, then select **Get feedback**. You can also choose **Type instead**.

Use Chrome or Edge on localhost for the first demo. Keep the terminal open while practising. Press Ctrl+C to stop. Your progress stays in the local database when the server stops.

## Run from a terminal

From the extracted project directory, on Windows PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe start.py
```

On macOS or Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python start.py
```

To use another port or skip launching the browser, pass `--port 8080 --no-browser`. For development, run `python manage.py migrate` followed by `python manage.py runserver` in the environment.

## What to try

- **Practice** has five original short animated films with synthetic dialogue, optional captions and a transcript with clickable timestamps. The café mix-up, train platform change, report deadline, rained-out picnic and interview cover everyday, travel and workplace English.
- **Mira** speaks the question after the film, offers specific feedback, suggests expressions with meanings, example sentences and formality labels, and asks a follow-up. Select the speaker icon to replay an example.
- **My coach** uses your level, goal, last lesson and saved expressions. Try “Show me a sample answer”, “Explain on the house” or “Quiz me”. Each retelling also has a separate conversation. Reopen it in **Progress**.
- **Wordbook** saves expressions from feedback. Mark a phrase as learned, filter the collection or return it to practice.
- **Progress** counts submitted retellings and tracks vocabulary. The default daily goal is three retellings. Two recent answers covering all three cues increase the suggested challenge by one level. Consistently low cue coverage lowers it. This adjusts practice difficulty and does not certify proficiency.
- **Preferences**, under your name, controls voice, speaking speed, starting level, focus, optional AI and clearing history.

### A short demo

Play the café scene, then try saying “She want a iced coffee but got a hot one. The barista gave her a free cookie.” Check the two grammar suggestions. Save **on the house** and use it in the follow-up. Open **My coach**, ask for a quiz, and then check **Progress**.

![Example feedback, expression cards and follow-up question](docs/feedback.png)

## Speech options

| Mode | How it works |
| --- | --- |
| Browser dictation | Default. Uses the browser’s SpeechRecognition implementation. This may send audio to the browser vendor, require connectivity or be unavailable on some devices. |
| Local Whisper | Optional. The browser sends a WebM recording to your Django server. Faster Whisper transcribes it on the CPU. The app keeps the text you submit and does not archive recordings. |
| Spoken replies | Browser text-to-speech using an installed English voice. If unavailable, each main scene question also has a recorded fallback. All coaching content is readable. |
| Typed practice | Available even without a microphone or speech recognition. |

For local speech on Windows, stop the app after the first run and double-click **Enable-Whisper.bat**, then restart FluentScene. It installs optional packages and downloads the English `base.en` model. A GPU is unnecessary. For other systems, run these commands in the activated environment:

```sh
python -m pip install -r requirements-voice.txt
python tools/enable_whisper.py
```

For a smaller model, set `WHISPER_MODEL=tiny.en` in `.env` before running the helper. Clear the value and restart to return to browser dictation. Local recording is capped at 85 seconds. Review the transcript because recognition can mishear accents, names or similar-sounding words.

## Coaching options

**Guided mode** uses authored lesson facts, keyword matches, a limited set of grammar patterns, a curated phrase bank and scripted follow-up activities. It works without a model service. It can miss paraphrases, infer a cue from a negated statement or suggest a phrase that needs a different sentence structure. Check the examples. Counts are language practice cues, not accuracy or pronunciation scores.

**AI mode** supports a server-side OpenAI-compatible chat completions endpoint that returns JSON in the message content. For example, with a local Ollama server and a downloaded instruction model, set these lines in `.env` alongside any Whisper settings:

```ini
COACH_URL=http://127.0.0.1:11434/v1/chat/completions
COACH_MODEL=qwen2.5:3b
COACH_KEY=
```

For this example, install Ollama and run `ollama pull qwen2.5:3b` first. Alternatively, provide your own HTTPS endpoint, model name and server-side key. Paid providers may charge for use. Restart the app and enable **Use the configured AI model** in the learner’s preferences. Enabling it sends relevant lesson content, submitted text, recent conversation, level, goal and vocabulary to that server. Keep credentials in `.env` only. Unsuitable or missing model responses fall back to guided feedback. The interface labels the mode actually used.

The five videos are paired with authored transcripts, prompts and reference facts. There is no computer-vision analysis of arbitrary videos. Pronunciation scoring is outside this version.

## Development and verification

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

The tests exercise registration and login, CSRF enforcement, isolation between accounts, validation, guidance, adaptation, saved words, conversation, optional model response handling, audio upload restrictions and data deletion. External model calls are mocked.

| Location | Responsibility |
| --- | --- |
| `fluent/settings.py` and `fluent/urls.py` | Django settings, authentication and routing |
| `studio/scenes.py` | Lesson facts, transcripts, dialogue, follow-ups and vocabulary |
| `studio/coach.py` | Guided feedback, model integration, quiz handling and recommendations |
| `studio/voice.py` | Optional in-memory audio decoding and local transcription |
| `studio/models.py` | Profiles, attempts, conversation turns and saved words |
| `studio/views.py` and `studio/serializers.py` | Session-authenticated REST endpoints and validation |
| `templates/` and `static/` | Responsive HTML, CSS, JavaScript, illustrations and lesson assets |
| `tools/films.py` | Rebuild the included films from original vector scenes |

The app includes its finished media. Rebuilding is optional. The renderer uses Python, `resvg-py==0.5.0`, DejaVu Sans Bold at the Linux path in the script and FFmpeg with libflite, libx264, AAC, WebP and MP3 support. Run `python tools/films.py` from the repository root. The dialogue uses the synthetic SLT and RMS voices. DM Sans and Lucide icons are bundled with their license texts in `static/`.

## Storage and deployment

The default launcher binds to localhost. In a local Docker environment you can instead use the base browser-dictation configuration:

```sh
docker build -t fluentscene .
docker run --rm -p 127.0.0.1:8000:8000 -v fluent-data:/data fluentscene
```

SQLite stores submitted retellings, feedback, preferences, chats, Django password hashes and saved words. A learner can remove one practice entry, remove a word, or clear all practice history and keep their account. The database, environment, local key and virtual environment are excluded from Git.

This is a local portfolio application. Before an internet deployment, set a unique `DJANGO_SECRET_KEY`, `DEBUG=0`, `SECURE_COOKIES=1` and an explicit `ALLOWED_HOSTS` list. Configure TLS and proxy headers, shared rate limits and suitable database storage. Review `python manage.py check --deploy` in the target environment. Never publish your local database or secrets.
