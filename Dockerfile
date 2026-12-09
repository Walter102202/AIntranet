# Local demo image: Flask dev server plus the database bootstrap. Not a production image.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    FLASK_ENV=development

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

RUN useradd --create-home --uid 10001 app
COPY --chown=app:app . .
USER app

# Compile the UI translations when the catalog exists.
RUN if [ -d translations ]; then pybabel compile -d translations; fi

EXPOSE 5000

# Create or update the schema and the demo data, then start the app.
# docker-compose.yml sets APP_HOST=0.0.0.0 inside the container and publishes
# the port on 127.0.0.1:5050 only.
CMD ["sh", "-c", "python -m scripts.bootstrap && exec python app.py"]
