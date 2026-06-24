# StrikeZone Backend

Backend-репозиторий для Django API и админ-панели.

## Render

1. Создай новый `Web Service` из этого репозитория.
2. Render сам подхватит `render.yaml`, либо укажи вручную:
   - `Build Command`: `./build.sh`
   - `Start Command`: `gunicorn strikezone.wsgi:application`
3. Добавь переменные окружения:
   - `SECRET_KEY`
   - `DEBUG=False`
   - `DATABASE_URL`
   - `FRONTEND_URLS=https://your-frontend.vercel.app`
   - `ALLOWED_HOSTS=your-backend.onrender.com,localhost,127.0.0.1`

`build.sh` уже устанавливает зависимости, применяет миграции и собирает статику.

