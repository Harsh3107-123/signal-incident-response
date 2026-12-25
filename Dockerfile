FROM node:24-slim AS ui
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HF_HOME=/signal/models
WORKDIR /signal
COPY backend/requirements.lock .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.16.0
RUN pip install --no-cache-dir -r requirements.lock && pip check
RUN useradd --create-home signal && mkdir storage models && chown signal:signal storage models
COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/knowledge ./knowledge
COPY backend/alembic.ini ./
COPY --from=ui /ui/dist ./web
USER signal
EXPOSE 8000
CMD ["sh","-ec","python -m alembic upgrade head && python -m app.knowledge && exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000"]
