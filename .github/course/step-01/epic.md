title: Епік. Крок 1: Середовище розробки
labels: epic, step-01
---
## Навчальний файл

📘 **[Крок 1. «У мене працює»]({{repo}}/blob/main/docs/step-01-environment/study_guide.md)**. Почніть із нього.

## Мета

Зробити так, щоб результат програми залежав від репозиторію, а не від комп'ютера. Головне на цьому кроці не команди, а звичка: усе, від чого залежить програма, записано поруч із кодом, а перевірки запускаються самі.

## Результат

Ваш репозиторій відтворюється командою `uv sync`, кожен коміт перевіряють хуки, а PostgreSQL, Redis і MinIO піднімає `docker compose up -d --wait`. Налаштування вже є в шаблоні: ви перевірите кожне дослідом, поясните його й доповните власними.

## Передумови

- Python на рівні модулів, пакетів та імпортів.
- Встановлені Git, [uv](https://docs.astral.sh/uv/getting-started/installation/) і Docker Desktop (або Docker Engine з Compose).
- Акаунт на GitHub.

## Підготовка (один раз на весь курс)

Ви працюєте у **власному репозиторії**, створеному з шаблону курсу. Якщо ви бачите цей епік у себе, то репозиторій і таски вже є. Лишилося зв'язати його з шаблоном:

```bash
git clone {{repo}}.git
cd {{repo_name}}
git remote add template https://github.com/VovaD199/fastapi-integrations-course-2026.git
git fetch template
git merge --allow-unrelated-histories -X theirs -m "Connect course template" template/main
git push
```

Виконайте це **до початку роботи і лише один раз**: на конфліктах команда бере версію шаблону. Навіщо це потрібно:

- `template/main` є **еталоном**: з ним ви порівнюватимете свій код;
- коли в курсі з'являться нові кроки, їх можна буде отримати командами `git fetch template` і `git merge template/main`.

## Як здавати роботу

Кожна таска завершується **pull request** у `main` вашого репозиторію, тож видно, що і як зроблено. Для кожної таски, наприклад третьої:

```bash
git switch main
git pull
git switch -c step-01-03
# виконуєте таску
git add <змінені файли>
git commit -m "Step 1.3: fix shared list"
git push -u origin step-01-03
```

1. Відкрийте PR у `main` **свого** репозиторію.
2. В описі напишіть `Closes {{task:3}}` і коротко що зроблено. Після злиття GitHub сам закриє таску.
3. Якщо у вас є викладач, додайте його до репозиторію (**Settings → Collaborators**) і попросіть рев'ю. Якщо навчаєтеся самостійно, перегляньте зміни на вкладці **Files changed** і злийте самі.

> README кроку описує роботу без шаблону і клонує репозиторій курсу. Ви клонуєте **свій** репозиторій, решта команд README та сама.

## Таски

Виконуйте по порядку: наступна спирається на злитий PR попередньої. Разом: **15 сторіпоінтів** (приблизна відносна складність, не години).

| № | Таска | SP |
|---|---|---|
| 1 | {{task:1}} | 3 |
| 2 | {{task:2}} | 2 |
| 3 | {{task:3}} | 2 |
| 4 | {{task:4}} | 3 |
| 5 | {{task:5}} | 2 |
| 6 | {{task:6}} | 2 |
| 7 | {{task:7}} | 1 |

## Критерії приймання епіка

- [ ] Усі 7 PR злито в `main` вашого репозиторію, усі таски закрито.
- [ ] У `main` проходять `uv run pytest` і `uv run pre-commit run --all-files`.
- [ ] У `notes/step-01/` є `environment.md`, `dependencies.md`, `ruff.md`, `hooks.md`, `infrastructure.md` і `summary.md`.
- [ ] Файла `.env` немає в репозиторії.

## Матеріали

[README кроку]({{repo}}/blob/main/docs/step-01-environment/README.md) · [Вправи]({{repo}}/blob/main/docs/step-01-environment/exercises.md) · [Квіз]({{repo}}/blob/main/docs/step-01-environment/quiz.md) · [Презентація]({{repo}}/blob/main/docs/step-01-environment/slides.md)
