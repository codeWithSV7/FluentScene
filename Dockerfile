FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home coach
COPY --chown=coach:coach . .
RUN mkdir /data && chown coach:coach /data /app
USER coach
ENV FLUENT_DATA=/data
EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py collectstatic --noinput && exec waitress-serve --max-request-body-size=5242880 --listen=0.0.0.0:8000 fluent.wsgi:application"]
