# Moodboard Backend

Бэкенд приложения Moodboard на **FastAPI, SQLModel, PostgreSQL и Alembic**. Зависимости управляются через **uv**, PostgreSQL запускается в Docker.

## Требования

- **Git**
- **Docker** и Docker Compose v2 (на Windows — Docker Desktop с WSL 2)
- **uv** ([инструкция по установке](https://docs.astral.sh/uv/getting-started/installation/))

Проект использует Python 3.13. При необходимости установи его командой `uv python install 3.13`.

## Запуск на Linux и Windows

Все команды выполняются **из корня проекта**. На Windows используй PowerShell.

### 1. Клонировать репозиторий

```bash
git clone https://github.com/liquoree/moodboard-backend.git
cd moodboard-backend
```

### 2. Установить зависимости

```bash
uv sync
```

### 3. Создать файлы окружения

**Linux:**

```bash
cp .env.example .env
cp local/postgres_db/.env.example local/postgres_db/.env
```

**Windows (PowerShell):**

```powershell
Copy-Item .env.example .env
Copy-Item local/postgres_db/.env.example local/postgres_db/.env
```

В `local/postgres_db/.env` укажи параметры PostgreSQL, например:

```dotenv
POSTGRES_USER=moodboard
POSTGRES_PASSWORD=moodboard_dev_password
POSTGRES_DB=moodboard_db
```

В корневом `.env` используй **те же** пользователя, пароль и имя базы:

```dotenv
POSTGRES_DSN=postgresql+asyncpg://moodboard:moodboard_dev_password@127.0.0.1:5432/moodboard_db?ssl=disable
STAGE=LOCAL
JWT_SECRET_KEY=REPLACE_WITH_RANDOM_HEX
JWT_ACCESS_TTL_MINUTES=60
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
```

Для `JWT_SECRET_KEY` сгенерируй случайное значение и замени им заглушку:

```bash
uv run python -c "import secrets; print(secrets.token_hex(32))"
```

> Файлы `.env` не добавляй в Git. Если пароль БД содержит специальные символы, его нужно URL-кодировать в `POSTGRES_DSN`.

### 4. Запустить PostgreSQL

Убедись, что Docker запущен, затем выполни:

```bash
docker compose -f local/postgres_db/docker-compose.yml up -d
```

Проверить контейнер:

```bash
docker compose -f local/postgres_db/docker-compose.yml ps
```

### 5. Применить миграции

```bash
uv run alembic upgrade head
```

### 6. Запустить API

```bash
uv run uvicorn app.main:app --reload
```

- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs

## Тесты

Интеграционным тестам нужна **отдельная база данных**: тесты могут удалять и создавать таблицы. Не указывай для них `moodboard_db`.

Один раз создай `moodboard_test` (если используешь параметры PostgreSQL из примера):

```bash
docker exec moodboard-db psql -U moodboard -d postgres -c "CREATE DATABASE moodboard_test OWNER moodboard;"
```

В `.env.test` укажи:

```dotenv
TEST_POSTGRES_DSN=postgresql+asyncpg://moodboard:moodboard_dev_password@127.0.0.1:5432/moodboard_test?ssl=disable
```

После настройки загрузки `.env.test` в `tests/conftest.py` запусти:

```bash
uv run pytest -v
```

## Полезные команды

```bash
uv run ruff check app tests
docker compose -f local/postgres_db/docker-compose.yml down
```

`docker compose down` останавливает контейнеры, но не удаляет данные PostgreSQL. Не используй `down -v`, если хочешь сохранить базу.
