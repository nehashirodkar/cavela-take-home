# Cavela Backend Engineering Take Home Test

Running

    docker compose up --build

Create a Django admin superuser

    docker compose exec backend python manage.py migrate
    docker compose exec backend python manage.py createsuperuser

Browser hits Vite at localhost:5173

Vite proxies /api/* to http://backend:8000 (Docker internal network)