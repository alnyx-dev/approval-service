# План разработки approval-service

## Этап 0. Подготовка
- Инициализация репозитория, структура проекта (app/, tests/, migrations/, docs/)
- Выбор стека: Python + FastAPI, PostgreSQL (+ SQLite для локального запуска через переключение через ENV), SQLAlchemy + Alembic
- Настройка Dockerfile и docker-compose.yml (app + db)
- Базовый линтер/форматтер (ruff/black), pre-commit (по желанию)

## Этап 1. Модель данных и миграции
- Спроектировать таблицы:
  - `approval_requests` (id, workspace_id, source_type, source_id, title, description, status, created_by, created_at, updated_at, decided_at, decided_by, idempotency_key)
  - `approval_reviewers` (request_id, reviewer_user_id) — список ревьюеров
  - `approval_decisions` / `audit_log` (request_id, actor_user_id, action, payload, created_at) — след изменений
  - `outbox_events` (id, event_type, payload, created_at, published_at) — для будущей интеграции через события
- Написать первую Alembic-миграцию
- Продумать индексы: (workspace_id, id), unique(workspace_id, idempotency_key)

## Этап 2. Auth-заглушка
- Формат передачи контекста запроса (например, заголовки `X-Workspace-Id`, `X-User-Id`, `X-User-Actions`)
- Middleware/dependency в FastAPI, извлекающий workspace/user/actions
- Проверка прав на каждый эндпоинт (`approval:read/create/decide/cancel`)
- Описание формата в README

## Этап 3. Базовый CRUD API
- `GET /health`, `GET /ready`
- `POST /api/v1/workspaces/{workspace_id}/approval-requests` — создание заявки
  - валидация sourceType (publication/scenario/edit/external)
  - обработка Idempotency-Key (заголовок или поле в теле)
- `GET /api/v1/workspaces/{workspace_id}/approval-requests` — список с фильтрами/пагинацией
- `GET /api/v1/workspaces/{workspace_id}/approval-requests/{request_id}` — одна заявка
- Изоляция по workspace_id на уровне запросов к БД (проверка на всех эндпоинтах)

## Этап 4. Решения по заявке
- `POST .../approve` — { comment }
- `POST .../reject` — { reason }
- `POST .../cancel` — { reason }
- State machine: pending → approved/rejected/cancelled (терминальные состояния неизменяемы)
- Запись каждого решения в audit_log (кто, что, когда)
- Идемпотентность повторных вызовов решений

## Этап 5. Аудит и события
- Реализовать единый audit-трейл для всех изменяющих операций
- Реализовать outbox-паттерн: при каждом успешном изменении писать событие в `outbox_events`
  (например, `approval_request.created`, `approval_request.approved`, `.rejected`, `.cancelled`)
- Гарантировать отсутствие утечек секретов/PII в payload событий и логов

## Этап 6. Безопасность и приватность данных
- Ревью всех ответов API, логов и событий на предмет секретов, токенов, email, storage keys, signed URLs, provider payload
- Маскирование/исключение чувствительных полей на уровне сериализаторов и логгера

## Этап 7. Тесты
- Unit-тесты: state machine, валидация, права доступа
- Интеграционные тесты API (создание, список, получение, approve/reject/cancel)
- Тесты изоляции между workspace
- Тесты идемпотентности (повтор запроса не создаёт дубликат)
- Тесты неизменяемости финального состояния

## Этап 8. Документация
- README.md: команды запуска (docker-compose), запуск тестов, описание auth-формата, примеры запросов
- DESIGN.md: модель данных, границы сервиса, обработка повторов (идемпотентность), события/интеграции, известные компромиссы и ограничения

## Этап 9. Финализация
- Прогон полного тестового набора
- Проверка docker-compose up "с нуля" (миграции применяются автоматически или через отдельную команду)
- Финальное ревью на соответствие ограничениям задания
- Публикация в Git-репозиторий, подготовка ссылки для отправки
