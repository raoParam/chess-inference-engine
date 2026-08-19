FROM python:3.13-slim

RUN apt-get update \
    && apt-get install -y stockfish \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend ./backend

ENV STOCKFISH_PATH=/usr/games/stockfish

CMD ["uvicorn", "backend.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
