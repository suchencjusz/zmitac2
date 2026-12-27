FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    FLASK_APP=app \
    FLASK_ENV=production \
    TZ=Europe/Warsaw

WORKDIR /code

COPY requirements.txt /code/
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ /code/app/

EXPOSE 5001

WORKDIR /code/app

# jeden worker: REGISTRATION_CHALLENGES (WebAuthn) i limit prob logowania sa trzymane w pamieci procesu
CMD ["gunicorn", "--bind", "0.0.0.0:5001", "--workers", "1", "--threads", "4", "--access-logfile", "-", "main:app"]