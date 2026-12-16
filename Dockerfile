FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends gcc g++ libc6-dev util-linux procps \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY frontend/dist frontend/dist
ENV CODEPAIR_DB=/data/codepair.db
VOLUME /data
WORKDIR /app/backend
EXPOSE 8000
CMD ["uvicorn", "codepair.app:app", "--host", "0.0.0.0", "--port", "8000"]
