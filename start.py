"""Local launcher. Use a reverse proxy with HTTPS for a real deployment."""

import argparse
import os
import threading
import webbrowser
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    os.chdir(Path(__file__).resolve().parent)
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "fluent.settings")
    import django
    from django.core.management import call_command
    from waitress import create_server

    django.setup()
    call_command("migrate", interactive=False, verbosity=0)
    call_command("collectstatic", interactive=False, verbosity=0)
    from fluent.wsgi import application

    server = create_server(
        application, host="127.0.0.1", port=args.port, max_request_body_size=5 * 1024 * 1024
    )
    url = f"http://127.0.0.1:{args.port}/"
    print(f"FluentScene is running at {url}\nPress Ctrl+C to stop.", flush=True)
    if not args.no_browser:
        threading.Timer(0.6, webbrowser.open, args=(url,)).start()
    server.run()


if __name__ == "__main__":
    main()
