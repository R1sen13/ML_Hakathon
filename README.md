# ML Hakathon Dashboard

## Запуск через Docker

Из корня проекта:

```cmd
docker compose up --build
```

После запуска:

- frontend: http://localhost:5173
- backend: http://localhost:8000/docs

## Локальный запуск

Backend запускается из `dashboard-back`:

```cmd
uvicorn app.main:app --reload
```

Frontend запускается из `dashboard-web`:

```cmd
npm ci
npm run dev
```
