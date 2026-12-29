title: Епік. Крок 2: API-сервіси на FastAPI
labels: epic, step-02
---
## Навчальний файл

📘 **[Крок 2. Як народжується API]({{repo}}/blob/main/docs/step-02-fastapi/study_guide.md)**. Почніть із нього.

## Мета

Дати аналітику, AI-агенту й іншим сервісам одну точку, де вони отримують документи й запускають синхронізацію. Головне на цьому кроці не самі ендпоінти, а **контракт**: стабільні адреси, передбачувані відповіді та єдиний формат помилок.

## Результат

Сервіс FastAPI з `/health`, `/api/v1/documents`, `/api/v1/documents/{id}` і `/api/v1/sync/{source}` на заглушках, з єдиним форматом помилок і JWT-авторизацією. Ключові функції ви напишете самі.

## Передумови

- Крок 1: проєкт запускається, `uv run pytest` проходить.
- [Практика 2·0]({{repo}}/blob/main/docs/step-02-0-http-client/README.md): ви вже були клієнтом чужого API.

## Підготовка (один раз)

Ви працюєте у **власному репозиторії**, створеному з шаблону курсу. Якщо ви бачите цей епік у себе, то репозиторій і таски вже є. Лишилося зв'язати його з шаблоном:

```bash
git clone {{repo}}.git
cd {{repo_name}}
git remote add template https://github.com/VovaD199/fastapi-integrations-course-2026.git
git fetch template
git merge --allow-unrelated-histories -X theirs -m "Connect course template" template/main
git push
```

Виконайте це **до початку роботи**: на конфліктах команда бере версію шаблону. Навіщо це потрібно:

- `template/main` є **еталоном**: з ним ви порівнюватимете свій код;
- коли в курсі з'являться нові кроки, їх можна буде отримати командами `git fetch template` і `git merge template/main`.

## Як здавати роботу

Кожна таска завершується **pull request** у `main` вашого репозиторію, тож видно, що і як зроблено. Для кожної таски, наприклад третьої:

```bash
git switch main
git pull
git switch -c step-02-03
# виконуєте таску
git add <змінені файли>
git commit -m "Step 2.3: issue access token"
git push -u origin step-02-03
```

1. Відкрийте PR у `main` **свого** репозиторію.
2. В описі напишіть `Closes {{task:3}}`, коротко що зроблено, і підсумковий рядок тестів. Після злиття GitHub сам закриє таску.
3. Якщо у вас є викладач, додайте його до репозиторію (**Settings → Collaborators**) і попросіть рев'ю. Якщо навчаєтеся самостійно, перегляньте зміни на вкладці **Files changed** і злийте самі.

> README кроку описує роботу без шаблону: одна гілка `step-02-my` і порівняння з `main`. У вашому репозиторії гілка своя для кожної таски, а замість `main` у командах порівняння пишіть `template/main`.

## Таски

Виконуйте по порядку: наступна спирається на злитий PR попередньої. Разом: **24 сторіпоінти** (приблизна відносна складність, не години).

| № | Таска | SP |
|---|---|---|
| 1 | {{task:1}} | 3 |
| 2 | {{task:2}} | 2 |
| 3 | {{task:3}} | 3 |
| 4 | {{task:4}} | 3 |
| 5 | {{task:5}} | 3 |
| 6 | {{task:6}} | 2 |
| 7 | {{task:7}} | 2 |
| 8 | {{task:8}} | 1 |
| 9 | {{task:9}} | 2 |
| 10 | {{task:10}} | 2 |
| 11 | {{task:11}} | 1 |

## Критерії приймання епіка

- [ ] Усі 11 PR злито в `main` вашого репозиторію, усі таски закрито.
- [ ] У `main` проходять `uv run pytest` і `uv run ruff check .`.
- [ ] У `notes/step-02/` є `async.md`, `contract.md` і `summary.md`.

## Матеріали

[README кроку]({{repo}}/blob/main/docs/step-02-fastapi/README.md) · [Вправи]({{repo}}/blob/main/docs/step-02-fastapi/exercises.md) · [Квіз]({{repo}}/blob/main/docs/step-02-fastapi/quiz.md) · [Презентація]({{repo}}/blob/main/docs/step-02-fastapi/slides.md)
