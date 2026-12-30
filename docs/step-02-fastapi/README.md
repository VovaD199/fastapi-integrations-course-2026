# Крок 2. API-сервіси на FastAPI

## Мета і результат

На кроці 2·0 ми були клієнтом чужого API. Тепер пишемо власний: сервіс, через який решта платформи (аналітика, AI-агент, згодом інші сервіси) отримуватиме документи і запускатиме синхронізації джерел.

**Результат:** застосунок FastAPI з ендпоінтами `/health`, `/api/v1/documents`, `/api/v1/documents/{id}` і `/api/v1/sync/{source}` на заглушках, з **єдиним форматом відповідей і помилок** та **JWT-авторизацією**.

## Де ми в архітектурі

Це блоки «FastAPI-застосунок» і «API документів» на [карті архітектури](../architecture/index.html) (GitHub показує лише її код, тому [відкрийте файл локально в браузері](../../README.md#архітектура)). Зараз це один застосунок для всіх модулів; на кроці 12 його місце як точки входу займе шлюз, а перевірка JWT переїде туди.

## Що потрібно перед стартом

- Кроки 1 і 2·0: `uv sync`, `uv run pytest` проходять.
- Advanced Python: `async`/`await`, декоратори, анотації типів, контекстні менеджери.

## Теорія

### Роутери і версіонування

Кожен модуль оголошує свій `APIRouter`, а застосунок збирає їх під спільним префіксом `/api/v1`:

```python
api_v1 = APIRouter(prefix="/api/v1")
api_v1.include_router(documents_router)  # /api/v1/documents
api_v1.include_router(sync_router)  # /api/v1/sync/{source}
app.include_router(api_v1)
```

Версія в шляху — це обіцянка: клієнти `/api/v1` не зламаються, коли з'явиться `/api/v2`. На кроці 12 ці ендпоінти стануть контрактами між сервісами, тож звикаємо до стабільності зараз. `/health` лишається без версії: його опитують Docker і шлюз.

### Залежності: `Depends`

`Depends` каже FastAPI: «перед викликом ендпоінта створи це і передай мені». Так ендпоінт отримує налаштування, репозиторій і поточного користувача, не знаючи, звідки вони беруться:

```python
Repository = Annotated[InMemoryDocumentRepository, Depends(get_repository)]


@router.get("/{document_id}")
async def get_document(document_id: int, user: CurrentUser, repo: Repository) -> DocumentOut: ...
```

У тестах залежність можна підмінити (`app.dependency_overrides`), а на кроці 6 замість `InMemoryDocumentRepository` прийде репозиторій на PostgreSQL, і ендпоінт не зміниться.

### Lifespan

`lifespan` — це код, що виконується один раз при старті і при зупинці застосунку. Зараз він лише запам'ятовує час старту для `/health`; на наступних кроках тут відкриватимуться пул з'єднань з БД, HTTP-клієнти конекторів і з'єднання з Redis.

```python
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.started_at = datetime.now(UTC)  # startup
    yield
    # shutdown
```

### `async def`

Ендпоінти платформи асинхронні, бо майже вся їхня робота — очікування I/O: БД, HTTP-запити до 1С і «Вчасно», S3. Правило: в `async def` не можна викликати блокуючий код (`time.sleep`, `requests.get`, синхронний драйвер БД) — він зупинить усі запити сервера одночасно.

### Єдиний формат відповідей і помилок

Клієнту API (аналітиці, агенту, іншому сервісу) має бути байдуже, яка частина коду впала. Тому **будь-яка** помилка має одну форму:

```json
{"error": {"code": "not_found", "message": "Document 999 not found", "details": []}}
```

| Ситуація | HTTP | `code` |
|---|---|---|
| Невалідні параметри (`limit=0`, невідоме джерело) | 422 | `validation_error`, у `details` поле і причина |
| Немає або поганий токен | 401 | `unauthorized` |
| Документ не знайдено, неіснуючий шлях | 404 | `not_found` |
| Непередбачена помилка | 500 | `internal_error`, без подробиць назовні |

Це забезпечують обробники винятків у `core/errors.py`. У коді ендпоінта достатньо `raise NotFoundError("...")`.

Успішні відповіді описані моделями Pydantic (`response_model`). Списки мають однакову обгортку з пагінацією: `{"items": [...], "total": 3, "limit": 20, "offset": 0}`. Зверніть увагу: ЄДРПОУ — рядок (`"00123458"`, нулі не губляться), сума — `Decimal`, що передається рядком `"1200.00"`, а не float. Детально про моделі — на кроці 3.

### JWT-авторизація

JWT (JSON Web Token) — підписаний рядок з трьох частин `header.payload.signature`. У payload ми кладемо `sub` (хто) і `exp` (до коли дійсний). Сервер підписує токен секретним ключем і потім перевіряє підпис, тож підробити або продовжити токен без ключа не можна. **Payload не зашифрований**: будь-хто може його прочитати, тому паролів і персональних даних туди не кладемо.

Потік:

1. Клієнт надсилає логін і пароль на `POST /api/v1/auth/token` (форма OAuth2).
2. Сервер повертає `{"access_token": "...", "token_type": "bearer", "expires_in": 1800}`.
3. Далі кожен запит несе заголовок `Authorization: Bearer <token>`.
4. Залежність `CurrentUser` декодує токен (`jwt.decode` з явним списком алгоритмів і обов'язковими `exp`, `sub`) і повертає користувача або 401.

```python
@router.get("")
async def list_documents(user: CurrentUser, ...) -> DocumentList: ...
```

Користувач поки один, демо, з `.env`. Справжні користувачі з хешованими паролями з'являться разом із базою даних.

## Покроковий розбір

1. **Залежності.** `uv add fastapi uvicorn pyjwt python-multipart` (останній потрібен для форми логіну). Уже додано, виконайте `uv sync`.
2. **Налаштування.** Додайте до `.env` нові змінні з `.env.example` (`JWT_SECRET_KEY` та інші). Згенерувати секрет: `uv run python -c "import secrets; print(secrets.token_urlsafe(32))"`.
3. **Структура коду.**

   ```
   src/integration_platform/
     main.py              # create_app(): збирає роутери, lifespan, обробники помилок
     core/                # спільне: config, errors, security (JWT)
     documents/           # router.py, schemas.py, repository.py (заглушка в пам'яті)
     ingestion/           # router.py (/sync/{source}), schemas.py (Source)
   ```

   `core` — ще один модуль з публічним інтерфейсом, тож `documents` імпортує `from integration_platform.core import CurrentUser`, а не з `core.security`.
4. **Запуск.**

   ```bash
   uv run --env-file .env uvicorn integration_platform.main:app --reload
   ```

   `--reload` перезапускає сервер при зміні коду (лише для розробки).
5. **Документація.** Відкрийте http://127.0.0.1:8000/docs. Натисніть **Authorize**, введіть `analyst` / пароль з `.env`, і Swagger сам підставлятиме токен. Спробуйте `GET /api/v1/documents?status=validated`, `GET /api/v1/documents/999`, `POST /api/v1/sync/sap` і подивіться на формат помилок.
6. **Те саме з терміналу.**

   ```bash
   curl -s -X POST localhost:8000/api/v1/auth/token -d username=analyst -d password=analyst-dev-password
   curl -s localhost:8000/api/v1/documents -H "Authorization: Bearer <token>"
   ```

   У Windows PowerShell `curl` може бути псевдонімом іншої команди, тому там пишіть так:

   ```powershell
   $login = @{ username = "analyst"; password = "analyst-dev-password" }
   $token = (Invoke-RestMethod -Method Post http://localhost:8000/api/v1/auth/token -Body $login).access_token
   Invoke-RestMethod http://localhost:8000/api/v1/documents -Headers @{ Authorization = "Bearer $token" }
   ```

7. **Тести.** `uv run pytest tests/test_api.py -v`. `TestClient` у `with` запускає lifespan, а фікстура `auth_headers` у `tests/conftest.py` створює валідний токен без логіну.

## Стартова версія: напишіть ключовий код самі

У `main` лежить готовий код кроку. Щоб написати головні функції самостійно, створіть свою гілку і приберіть їх тіла:

```bash
git switch -c step-02-02   # назва гілки з таски 2.2
uv run python -m scripts.start_step 2
```

Сигнатури, декоратори й решта коду лишаються, а в кожній функції з'явиться `TODO` із завданням. Тести зараз падають, і це очікувано: ваша мета зробити їх зеленими.

| Порядок | Функція | Файл |
|---|---|---|
| 1 | `create_access_token` | `core/security.py` |
| 2 | `issue_token` | `core/security.py` |
| 3 | `get_current_user` | `core/security.py` |
| 4 | `register_error_handlers` | `core/errors.py` |
| 5 | `list_documents`, `get_document` | `documents/router.py` |

```bash
uv run pytest tests/test_api.py
```

Почніть із `create_access_token`: без нього частина тестів не запуститься взагалі (`ERROR`, а не `FAILED`). Вправи кроку робіть після цього.

Коли закінчите, порівняйте свій код з еталоном: `git fetch template`, потім `git diff template/main -- src/`. Підглянути один файл: `git show template/main:src/integration_platform/<шлях>`. (Якщо ви клонували сам репозиторій курсу, замість `template/main` пишіть `main`.) Почати спочатку: `git restore src/` (незбережені зміни в `src/` зникнуть). Комітьте, коли функції вже написані, щоб лінтер не заважав.

## Типові помилки

| Симптом | Причина | Як виправити |
|---|---|---|
| Сервер «завмирає» на всіх запитах | Блокуючий виклик (`time.sleep`, `requests`) в `async def` | Асинхронна бібліотека (`httpx.AsyncClient`) або звичайний `def` |
| `AttributeError: 'State' object has no attribute 'started_at'` у тестах | `TestClient` без `with`, lifespan не запустився | `with TestClient(app) as client:` |
| 401 у Swagger, хоча логін вдався | Не натиснули **Authorize** або токен прострочений | Authorize ще раз |
| Помилки у різному форматі | `return JSONResponse({"detail": ...})` прямо в ендпоінті | Кидати `AppError`/`NotFoundError`, формат зробить обробник |
| Сума `1200.0` замість `"1200.00"` | Тип `float` у моделі | `Decimal` (крок 3) |
| Підроблений токен з `"alg": "none"` пройшов перевірку | Алгоритм беруть із заголовка самого токена | У `jwt.decode` завжди явний `algorithms=["HS256"]` |
| Секрет JWT у Git | Записали ключ у код | Лише `.env`; у коді тільки dev-значення за замовчуванням |

## Перевір себе

```bash
uv run pytest            # усі тести passed
uv run --env-file .env uvicorn integration_platform.main:app --reload
# /docs відкривається, Authorize працює, /api/v1/documents/999 повертає {"error": {"code": "not_found", ...}}
```

## Що далі

Крок 3: замість простих схем з'являться справжні моделі raw і canonical на Pydantic v2 з перевірками ЄДРПОУ, IBAN і ПДВ, а налаштування переїдуть на `pydantic-settings`.

## Корисні посилання

- [FastAPI: Tutorial — User Guide](https://fastapi.tiangolo.com/tutorial/)
- [FastAPI: Bigger Applications — Multiple Files](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [FastAPI: OAuth2 with Password, Bearer with JWT tokens](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/)
- [FastAPI: Lifespan Events](https://fastapi.tiangolo.com/advanced/events/)
- [PyJWT: Usage Examples](https://pyjwt.readthedocs.io/en/stable/usage.html)
