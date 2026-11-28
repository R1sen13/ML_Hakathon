# Dashboard backend

## Запуск

```cmd
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

SQLite-файл создаётся автоматически в `data/app.db` при старте приложения.
