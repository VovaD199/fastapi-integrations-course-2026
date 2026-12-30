# Крок 2. Вправи

Розв'язки: [solutions/solutions.md](solutions/solutions.md). Кожна вправа перевіряється тестом у `tests/`.

## Базовий рівень

### Вправа 1. Фільтр за джерелом

Додайте до `GET /api/v1/documents` необов'язковий параметр `source` (наприклад, `?source=vchasno`), який можна поєднувати з `status`.

**Очікуваний результат:** `?source=vchasno` повертає 1 документ, `?source=erp_1c&status=validated` повертає 0; тест на це проходить.

<details>
<summary>Підказка</summary>

Додайте параметр до ендпоінта і до `InMemoryDocumentRepository.list`. Для типу візьміть `SourceSystem` з `contracts`: тоді невідоме джерело дасть 422, а не порожній список.
</details>

### Вправа 2. Хто я?

Додайте ендпоінт `GET /api/v1/auth/me`, який повертає поточного користувача `{"username": "analyst"}`, а без токена дає 401 у єдиному форматі.

**Очікуваний результат:** два тести: з токеном і без.

<details>
<summary>Підказка</summary>

Достатньо параметра `user: CurrentUser` і `return user`.
</details>

## Просунутий рівень

### Вправа 3. Джерело недоступне

M.E.Doc поки не має конектора. Нехай `POST /api/v1/sync/medoc` повертає `503` з `{"error": {"code": "source_unavailable", "message": "...", "details": [{"source": "medoc"}]}}`.

**Очікуваний результат:** тест перевіряє статус, `code` і `details`; решта джерел, як і раніше, дає 202.

<details>
<summary>Підказка</summary>

Створіть у `core/errors.py` клас-нащадок `AppError` з власними `status_code` і `code`, експортуйте його з `core` і кидайте в `start_sync`. Обробник уже вміє з ним працювати.
</details>

### Вправа 4. Підміна залежності в тесті

Напишіть тест, у якому `GET /api/v1/documents` працює з порожнім репозиторієм і повертає `{"items": [], "total": 0, ...}`, не змінюючи код застосунку.

**Очікуваний результат:** тест проходить і не впливає на інші тести.

<details>
<summary>Підказка</summary>

`client.app.dependency_overrides[get_repository] = lambda: InMemoryDocumentRepository(documents=[])`. Підміняти треба в тому застосунку, до якого йдуть запити: фікстура `client` створює власний через `create_app()`, тому підміна в `main.app` на неї не вплине. Вам знадобиться доступ до `get_repository`, тож подумайте, з якого модуля його імпортувати.
</details>
