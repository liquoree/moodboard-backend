# Moodboard Backend

Бэкенд приложения **Moodboard**: REST API на FastAPI с PostgreSQL, авторизацией по JWT,
карточками изображений, поиском, тегами, лайками, коллекциями и профилями пользователей.

**Для разработки фронтенда рекомендуется запуск через Docker Compose.** Он сам поднимает
PostgreSQL, применяет миграции Alembic и запускает API. Устанавливать Python, `uv` или
PostgreSQL отдельно **не требуется**.

## 1. Клонировать репозиторий

Склонируйте репозиторий и перейдите в папку `moodboard-backend`.
Все команды ниже выполняются **из корня проекта**.

## 2. Подготовить Docker

- **Windows:** установите [Docker Desktop](https://www.docker.com/products/docker-desktop/)
  с поддержкой WSL 2 и запустите его.
- **Linux:** установите Docker Engine и Docker Compose v2 (плагин `docker compose`)
  и запустите службу Docker.

Проверка на обеих системах:

```bash
docker --version
docker compose version
```

## 3. Настроить окружение (один раз)

**Windows — PowerShell:**

```powershell
Copy-Item env.deploy.example .env.deploy
notepad .env.deploy
```

**Linux — терминал:**

```bash
cp env.deploy.example .env.deploy
nano .env.deploy
```

В `.env.deploy` заполните параметры. Пример структуры:

```dotenv
POSTGRES_USER=moodboard
POSTGRES_PASSWORD=change_this_database_password_123
POSTGRES_DB=moodboard_db
POSTGRES_DSN=postgresql+asyncpg://moodboard:change_this_database_password_123@db:5432/moodboard_db

JWT_SECRET_KEY=replace_this_with_a_unique_random_secret_of_at_least_32_characters
JWT_ACCESS_TTL_MINUTES=60
STAGE=LOCAL
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
MOODBOARD_PORT=8000
```

**Обязательно замените пароли и JWT-секрет из примера на свои.** Учитывайте следующее:

- Пароль в `POSTGRES_PASSWORD` должен **совпадать** с паролем внутри `POSTGRES_DSN`.
- В `POSTGRES_DSN` хост должен быть `db` (имя Docker-сервиса), **не** `localhost`.
- Проще всего использовать пароль БД только из букв и цифр. Специальные символы в
  пароле внутри URL нужно URL-кодировать.
- `JWT_SECRET_KEY` должен содержать не менее 32 символов. Используйте длинный
  случайный секрет, не приведённый в примере.
- `STAGE=LOCAL` включает Swagger UI по адресу `/docs`.
- `CORS_ORIGINS` уже содержит стандартные адреса Vite на порту `5173`.
- `.env.deploy` содержит секреты: **не добавляйте его в Git**.

**Важно:** PostgreSQL устанавливает пароль пользователя при **первом создании тома**.
Если база уже инициализирована, простое изменение `POSTGRES_PASSWORD` в `.env.deploy`
не изменяет пароль внутри существующей базы. Настраивайте пароль до первого запуска.

## 4. Запустить бэкенд

Команды одинаковые для **Windows (PowerShell)** и **Linux**:

```bash
docker compose --env-file .env.deploy -f compose.deploy.yml config --quiet
docker compose --env-file .env.deploy -f compose.deploy.yml up --build -d
```

При первом запуске Docker скачает необходимые образы и соберёт приложение.
Compose автоматически:

1. Запустит PostgreSQL и дождётся его готовности.
2. Выполнит `alembic upgrade head` в контейнере `migrate`.
3. Запустит FastAPI в контейнере `api`.

Проверьте контейнеры:

```bash
docker compose --env-file .env.deploy -f compose.deploy.yml ps -a
```

Ожидаемое состояние:

| Контейнер | Состояние |
| --- | --- |
| `db` | `Up (healthy)` |
| `migrate` | `Exited (0)` — миграции успешно применены |
| `api` | `Up (healthy)` |

**Готово — сервер работает.** Откройте в браузере:

- **Swagger (все эндпоинты):** http://127.0.0.1:8000/docs
- **Проверка API:** http://127.0.0.1:8000/health/live
- **Проверка API и базы данных:** http://127.0.0.1:8000/health/ready

В обоих health-эндпоинтах при успешной проверке вернётся `{"status":"ok"}`.

## 5. Подключить фронтенд

**Базовый адрес API для фронтенда:**

```text
http://127.0.0.1:8000
```

Например, при использовании Vite можно указать этот адрес в `.env` фронтенда:

```dotenv
VITE_API_URL=http://127.0.0.1:8000
```

Имя `VITE_API_URL` — пример: в коде фронтенда нужно читать именно ту переменную,
которую вы выберете для API-клиента.

По умолчанию разрешены запросы с `http://localhost:5173` и
`http://127.0.0.1:5173`. Если Vite запущен на другом порту, добавьте его
**точный origin** в `CORS_ORIGINS` файла `.env.deploy` и пересоздайте контейнер API:

```bash
docker compose --env-file .env.deploy -f compose.deploy.yml up -d --force-recreate api
```

Для запросов, требующих входа, передавайте полученный JWT:

```http
Authorization: Bearer <access_token>
```

При необходимости можно проверить эндпоинты вручную через Swagger:

| Раздел | Основные маршруты |
| --- | --- |
| Авторизация | `/auth/register`, `/auth/login`, `/auth/me` |
| Карточки, поиск, лента | `/cards`, `/cards/{card_id}` |
| Теги | `/tags` |
| Лайки | `/cards/{card_id}/like` |
| Коллекции | `/collections`, `/collections/mine` |
| Профиль | `/users/me`, `/users/{username}` |
| Изображения | `/media/...` |

Все маршруты доступны по тому же базовому адресу API. Swagger показывает методы,
параметры, модели и требования к авторизации.

> Docker публикует API только на `127.0.0.1`, то есть для фронтенда и бэкенда,
> работающих **на одном компьютере**. Для демонстрации на этом же компьютере
> дополнительный сервер и облачный хостинг не нужны.

## 6. Остановить и запустить снова

**Остановить проект (данные сохранятся):**

```bash
docker compose --env-file .env.deploy -f compose.deploy.yml down
```

**Запустить снова:**

```bash
docker compose --env-file .env.deploy -f compose.deploy.yml up -d
```

**Пересобрать и запустить после изменений кода бэкенда:**

```bash
docker compose --env-file .env.deploy -f compose.deploy.yml up --build -d
```

Данные PostgreSQL и загруженные изображения сохраняются в Docker-томах
`postgres_data` и `media_data`. **Не используйте `down -v`**, если хотите
сохранить пользователей, карточки и изображения: флаг `-v` удалит тома.

## 7. Если что-то не запустилось

**Посмотреть состояние и логи:**

```bash
docker compose --env-file .env.deploy -f compose.deploy.yml ps -a
docker compose --env-file .env.deploy -f compose.deploy.yml logs --tail=100 migrate
docker compose --env-file .env.deploy -f compose.deploy.yml logs --tail=100 api
```

- **`password authentication failed`:** проверьте совпадение паролей в
  `POSTGRES_PASSWORD` и `POSTGRES_DSN`. Если база уже создавалась, её пароль
  не изменится от правки `.env.deploy`; измените пароль пользователя в PostgreSQL
  или верните исходные настройки. Не удаляйте том с нужными данными.
- **Порт `8000` занят:** измените `MOODBOARD_PORT=8001` в `.env.deploy`, затем
  запустите `up -d`. Адрес API и Swagger станет `http://127.0.0.1:8001`.
- **CORS в браузере:** проверьте адрес и порт Vite в `CORS_ORIGINS`, включая
  различие между `localhost` и `127.0.0.1`.
- **`migrate` завершился с ошибкой:** изучите его логи; API зависит от успешного
  завершения миграций.

## 8. Резервная копия (необязательно)

При запущенных контейнерах можно сохранить дамп PostgreSQL и папку изображений.
Запускайте команды **из корня репозитория**.

**Windows — PowerShell:**

```powershell
.\scripts\backup-docker.ps1
```

**Linux:**

```bash
bash scripts/backup-docker.sh
```

Резервная копия создаётся в `../moodboard-backups/`. Скрипты сохраняют файлы,
но не выполняют их восстановление автоматически.

---

**Стек:** Python 3.13 · FastAPI · SQLModel · PostgreSQL 16 · Alembic · Docker Compose · JWT.

Для локального запуска через Docker **не нужны** отдельные `.env`, установка
Python/uv, ручное выполнение Alembic или запуск `uvicorn` на компьютере.
