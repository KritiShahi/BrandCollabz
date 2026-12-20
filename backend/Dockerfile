# Build from the project root, because the image also needs data/ and evaluation/results/:
#   docker build -f backend/Dockerfile -t brandcollabz .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app/backend

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY data/creators.json data/campaigns.json data/base_policy.json /app/data/
COPY evaluation/results /app/evaluation/results

RUN useradd --create-home app && chown app /app/backend
USER app

EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
