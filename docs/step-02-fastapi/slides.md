---
marp: true
paginate: true
---

# Крок 2. API-сервіси на FastAPI
Власний API для документів і статусів

---

## Мета і результат

- `/health` і роутери модулів під `/api/v1`
- Один формат помилок для всіх ендпоінтів
- Ендпоінти захищені JWT-токеном
- Тести через `TestClient`

---

## Де ми в архітектурі

Джерела → конектори → **API (FastAPI)** → валідація → БД → аналітика / AI-агент

На 2·0 ми були клієнтом чужого API. Тепер наш API стане клієнтом для агента й інших сервісів.

---

## Роутери і версія API

```python
api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(documents.router)
app.include_router(api_v1)
```

`/health` поза версією: його питають Docker і шлюз

---

## Залежності: `Depends`

```python
async def list_documents(repo: Repository, user: CurrentUser): ...
```

У тестах: `app.dependency_overrides[get_repository] = ...`

---

## Lifespan

```python
@asynccontextmanager
async def lifespan(app):
    app.state.started_at = datetime.now(UTC)
    yield
```

У тестах `with TestClient(app)`, інакше lifespan не запуститься

---

## Єдиний формат помилок

```json
{"error": {"code": "not_found", "message": "...", "details": []}}
```

| Що сталося | Код |
|---|---|
| Свій виняток (`AppError`) | власний `code` |
| 401, 404, 405 | `unauthorized`, `not_found`… |
| Невалідний запит | 422 `validation_error` |
| Непередбачене | 500 `internal_error` |

---

## JWT: будова

`header.payload.signature`

- payload (`sub`, `exp`) **не зашифрований**, лише підписаний
- секрет лише в `.env`

---

## JWT: потік

`POST /api/v1/auth/token` → токен → `Authorization: Bearer <token>`

```python
jwt.decode(token, key, algorithms=["HS256"], options={"require": ["exp", "sub"]})
```

---

## Типові помилки

- `time.sleep` чи `requests` в `async def`
- 404 у форматі `{"detail": ...}` → обробник для Starlette-винятку
- Роль чи пароль у payload токена
- `TestClient` без `with`

---

## Що далі

**Крок 3**: Pydantic-моделі і валідація даних з 1С та ЕДО на вході
