FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    WORK_DIR=/app/work

RUN apt-get update \
 && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

RUN mkdir -p /app/work /app/logs /app/run

# Render بيبعت PORT، والسيرفر الصغير بيرد عليه. البوت نفسه شغال long polling.
EXPOSE 10000
CMD ["python", "bot.py"]
