# Крок 3. Кому можна вірити: навчальний файл

На кроці 2 ми пообіцяли клієнтам чесні відповіді: ЄДРПОУ рядком, суму до копійки. Але документи в нашому сервісі були вигадані нами самими, тому й бездоганні. Тепер вони почнуть приходити ззовні: з 1С, «Вчасно», M.E.Doc та Excel. І виявиться, що зовнішній світ нам нічого не обіцяв.

У цьому файлі ми побудуємо приймальню документів. Почнемо зі словника, якому віримо на слово, а закінчимо сервісом, який розуміє мову кожного джерела, перевіряє цифри й уміє пояснити, чому відмовив. Як і минулого разу, кожен розділ починається там, де попередній зайшов у глухий кут, тож читайте по порядку.

**Після цього файлу ви зможете:**

- пояснити, чому дані перевіряють на межі системи й чому самої анотації типу для цього замало;
- створити власний тип для ЄДРПОУ, суми чи дати і використати його в будь-якій моделі;
- записати бізнес-правило, яке зв'язує кілька полів, і обґрунтувати допуск;
- відокремити формат джерела від внутрішньої моделі та підключити нове джерело, не чіпаючи решти системи;
- вирішити, що відправити в карантин, а що пропустити з попередженням.

Читання займе орієнтовно 35–45 хвилин, а разом із запуском прикладів до півтори години. У розділі 7 є [повний код прикладу](#увесь-приклад-в-одному-файлі), а наприкінці [конспект на одну сторінку](#11-конспект).

Приклади можна запускати. Створіть у корені проєкту файл `data/local/intake.py` (ця папка не потрапляє в Git), дописуйте його разом із текстом і відкривайте так:

```bash
uv run python -i data/local/intake.py
```

Прапорець `-i` лишає консоль Python відкритою після виконання файлу, тож усе, що ви написали, можна одразу випробувати. Знадобляться крок 2, анотації типів, `Enum` і винятки. Усі пакети вже є в проєкті, досить `uv sync`; окремо від проєкту потрібні Python 3.12 і `pydantic` версії 2. Команди для роботи з проєктом зібрані в [README](README.md).

## 1. Одна накладна, два діалекти

Пам'ятаєте накладну РН-000125 на 1200 гривень? Ось як її надсилає «Вчасно» (зайві поля пропущено):

```json
{"number": "РН-000125", "date_document": "24.11.2026", "owner_edrpou": "00123458", "amount": 120000}
```

А ось замовлення з 1С, якому вона має відповідати:

```json
{"Number": "ЗП-0042", "Date": "2026-11-20T00:00:00", "Контрагент": {"КодПоЄДРПОУ": "00123458"},
 "СумаВключаєПДВ": true, "СумаДокументу": 1200}
```

Людина бачить дві однакові суми. Програма бачить `120000` і `1200`, бо «Вчасно» рахує в копійках, а 1С у гривнях. Дати записано по-різному, код контрагента лежить на різній глибині, а в Excel та сама сума виглядатиме як `1 200,00`. (Формати в наших [тестових даних](../../testdata/README.md) синтетичні й спрощені, але такі відмінності цілком життєві.)

Найшвидше рішення знову напрошується: взяти словник із JSON і працювати з ним. `document["amount"] / 100` тут, `document["СумаДокументу"]` там. Перший місяць усе чудово. Потім у довіднику трапляється ЄДРПОУ `123458`: хтось відкрив файл в Excel, і той прийняв код за число та з'їв нулі. Наш код не падає, адже `123458` чудовий ключ для словника. Просто контрагент «не знаходиться», звірка показує розбіжність, а бухгалтер через три тижні з'ясовує, що накладна весь час була на місці.

Зверніть увагу, що саме тут дороге. Помилка сталася в Excel, а проявилася у звіті, через п'ять модулів після того, як могла бути помічена. Що далі хибне значення пройшло, то дорожче його шукати.

Отже, потрібне місце, де чужі дані зупиняють і перевіряють **до того**, як їм повірять. На кроці 2 таким місцем для запитів клієнтів був FastAPI: анотація `document_id: int` не пропускала `abc`. Він робив це руками бібліотеки **Pydantic**, і тепер ми візьмемо її у власні руки.

## 2. Перша перевірка: словник стає моделлю

Опишемо, що ми очікуємо від документа:

```python
from decimal import Decimal

from pydantic import BaseModel


class Document(BaseModel):
    number: str
    seller: str  # ЄДРПОУ
    total: Decimal
```

Спробуйте в консолі:

```python
Document.model_validate({"number": "РН-000125", "seller": "00123458", "total": "1200.00"})
# Document(number='РН-000125', seller='00123458', total=Decimal('1200.00'))
```

Помітьте, що `total` прийшов рядком, а став `Decimal`. Pydantic не лише перевіряє, а й **перетворює**: на вході словник, у якому може бути що завгодно, на виході об'єкт, у якому типи вже гарантовані. Код, що отримав `Document`, не мусить перевіряти їх удруге.

Тепер дамо йому зіпсований документ:

```python
Document.model_validate({"seller": 123458, "total": "1 200,00"})
```

```text
3 validation errors for Document
number
  Field required [type=missing, ...]
seller
  Input should be a valid string [type=string_type, input_value=123458, input_type=int]
total
  Input should be a valid decimal [type=decimal_parsing, input_value='1 200,00', input_type=str]
```

Pydantic назвав усі три проблеми одразу, з іменем поля і причиною. Це зручно: бухгалтер виправить документ за один раз, а не за три. Помилка, до речі, є звичайним винятком `ValidationError`, а її список можна отримати програмно через `exc.errors()`. Саме з нього FastAPI складав відповідь 422.

> **Поширена хибна думка: «я вказав тип, отже, дані перевірено».** Напишіть звичайний клас із `def __init__(self, total: Decimal)` і передайте йому `"сто гривень"`. Python не заперечуватиме: для нього анотація лише підказка. Так само поводиться й `dataclass`. Перевірку виконує хтось, хто ці анотації **читає**: у нашому випадку `BaseModel`.

Чому саме Pydantic, якщо перевірити словник можна й десятком `if`? Тому що модель є водночас перевіркою, документацією і схемою для OpenAPI, а FastAPI вже побудований на ньому, тож нової залежності ми не додаємо. Є й інші: `marshmallow` описує схему окремо від класу, `attrs` зручний для внутрішніх об'єктів, яким чужих даних не дають. Ціна Pydantic у тому, що частину правил він застосовує мовчки, і ці правила треба знати. З одним таким ми зіткнемося в розділі 6.

Чи захищені ми тепер? Перевірмо:

```python
Document.model_validate({"number": "РН-000125", "seller": "привіт", "total": "1200.00"})
# Document(number='РН-000125', seller='привіт', total=Decimal('1200.00'))
```

Рядок? Рядок. Обіцянку виконано, а користі мало: тип `str` каже, з чого значення складається, але не каже, що воно **означає**.

## 3. Рядок, який не будь-який рядок

Що ми насправді знаємо про ЄДРПОУ? Це вісім цифр, і нулі на початку належать коду. Є ще одна властивість, про яку знають не всі: остання цифра не випадкова. Вона обчислюється з перших семи і називається **контрольною**. Придумали її саме для нашого випадку, щоб описка в коді не лишалася непоміченою.

Порахуймо для `00123458`. Беремо перші сім цифр і множимо на ваги від 1 до 7:

```text
цифри      0    0    1    2    3    4    5
ваги       1    2    3    4    5    6    7
добутки    0    0    3    8   15   24   35     сума 85
```

Остача від ділення 85 на 11 дорівнює 8, і код справді закінчується на 8. А от `00123456`, який здавався цілком пристойним, перевірки не пройде.

У повному алгоритмі є дві тонкощі. Для кодів від 30 до 60 мільйонів ваги йдуть у порядку 7, 1, 2, 3, 4, 5, 6. А якщо остача вийшла 10, то однією цифрою її не записати, тож усі ваги збільшують на 2 і рахують ще раз; якщо знову 10, контрольною цифрою стає 0. Другий випадок рідкісний, і саме тому його легко забути. Запам'ятайте код `00123277`: він правильний, але перша спроба дає 10, і лише друга дає 7.

Запишемо це функцією, а поруч зберемо повну перевірку:

```python
import re
from typing import Annotated, Any

from pydantic import BeforeValidator

SPACES = re.compile(r"\s")  # \s also matches the no-break space from Excel


def check_digit(first7: str) -> int:
    digits = [int(ch) for ch in first7]
    weights = [1, 2, 3, 4, 5, 6, 7]
    if 30_000_000 <= int(first7) * 10 <= 60_000_000:
        weights = [7, 1, 2, 3, 4, 5, 6]
    for shift in (0, 2):
        rest = sum(d * (w + shift) for d, w in zip(digits, weights, strict=True)) % 11
        if rest < 10:
            return rest
    return 0


def validate_edrpou(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("EDRPOU must be a string: a number loses leading zeros")
    code = SPACES.sub("", value)
    if not re.fullmatch(r"[0-9]{8}", code):
        raise ValueError("EDRPOU must have exactly 8 digits")
    if check_digit(code[:7]) != int(code[7]):
        raise ValueError("EDRPOU check digit is wrong")
    return code


Edrpou = Annotated[str, BeforeValidator(validate_edrpou)]
```

Останній рядок найважливіший. `Annotated` ви вже бачили на кроці 2: там до типу додавали `Depends`, тобто вказівку для FastAPI. Тут до типу `str` додано вказівку для Pydantic: «спершу проведи значення через `validate_edrpou`». Вийшов новий тип, і тепер досить написати в моделі `seller: Edrpou`. Правило записане один раз, а працюватиме в контрагенті, накладній, замовленні та відповіді API.

Слово `Before` означає «до перевірки типу»: функція бачить значення таким, яким воно прийшло. Тому вона може прибрати пробіли з `" 0012 3458 "`, а число `123458` відхилити зі справжньою причиною. Її протилежність `AfterValidator` працює вже з готовим рядком; там число відкинув би сам Pydantic зі своїм загальним «Input should be a valid string».

Щоб випробувати тип окремо, без моделі, є `TypeAdapter`:

```python
from pydantic import TypeAdapter

code = TypeAdapter(Edrpou)
code.validate_python(" 0012 3458 ")  # '00123458'
code.validate_python(123458)  # ValidationError: ... a number loses leading zeros
```

Чому не дописати загублені нулі самим? `"123458".zfill(8)` дає `00123458`, і код навіть пройде перевірку. Але ми не знаємо, що ще сталося з цим значенням дорогою: може, загубилися не нулі, а останні цифри. Одного разу здогад виявиться хибним, і ми впевнено припишемо борг чужій компанії. Тому тримаймося правила: **очищати можна те, що не змінює змісту; вгадувати не можна**. Пробіл посередині коду змісту не несе. Відсутня цифра несе.

> **Поширена хибна думка: «контрольна цифра збіглася, отже, така компанія є».** Вона доводить лише те, що код, найімовірніше, набрано без описки. Чи існує компанія, чи не припинено її і чи та це компанія, що виставила накладну, знає тільки реєстр. До нього ми звернемося пізніше, і це буде перевірка іншого роду.

Так само влаштовані РНОКПП підприємця та IBAN: різні довжини й ваги, але та сама ідея. Наш код контрагента тепер надійний. Подивімося на суму.

## 4. Гроші й дати люблять точність

У розділі 2 рядок `"1 200,00"` не став `Decimal`, хоча для бухгалтера це найзвичніший запис. Перше бажання: замінити кому на крапку і викликати `float`. Подивіться, чим це закінчується:

```python
>>> 0.1 + 0.2
0.30000000000000004
>>> Decimal(0.1)
Decimal('0.1000000000000000055511151231257827021181583404541015625')
```

`float` зберігає числа у двійковій системі, а одна десята в ній нескінченна, як одна третина в десятковій. Похибка мізерна, але бухгалтерія ставить питання «дорівнює чи ні», і тут 0,30000000000000004 вже не дорівнює 0,3. Тип `Decimal` рахує так, як люди на папері, у десятковій системі. (Інший чесний спосіб полягає в тому, щоб тримати суми цілим числом копійок, як у відповіді «Вчасно». Ми обрали `Decimal`, бо так суми читаються без перерахунку. А для середніх значень чи графіків `float` цілком годиться.)

Тепер про неоднозначність. Рядок `1 234,56` зрозумілий. А `1,000`? В українському вивантаженні це одиниця з трьома знаками, в американському тисяча. Згадайте правило з попереднього розділу: вгадувати не можна. Помилитися тут означає помилитися в тисячу разів, тож тип має відмовити:

```python
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")


def parse_money(value: Any) -> Decimal:
    if not isinstance(value, str | int | Decimal) or isinstance(value, bool):
        raise ValueError("money must be a string, an integer or a Decimal")
    text = SPACES.sub("", str(value))
    if isinstance(value, str) and re.search(r"[.,]\d{3,}$", text):
        raise ValueError("ambiguous amount: is '1,000' one or a thousand?")
    try:
        amount = Decimal(text.replace(",", "."))
    except InvalidOperation:
        raise ValueError(f"not an amount: {value!r}") from None
    if not amount.is_finite() or abs(amount) >= 10**15:
        raise ValueError("amount is not finite or too large")
    if amount != round_money(amount):
        raise ValueError("amount has more than 2 decimal places")
    return round_money(amount)


def round_money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


Money = Annotated[Decimal, BeforeValidator(parse_money)]
```

Навіщо власна `round_money`, коли є вбудований `round`? Порівняйте:

```python
>>> round(Decimal("2.665"), 2)
Decimal('2.66')
>>> round_money(Decimal("2.665"))
Decimal('2.67')
```

Для `Decimal` вбудований `round` округлює половину «до парного»: у довгих сумах це врівноважує похибки. В обліку звичніше округлювати половину вгору. Жоден спосіб не є помилкою, помилкою є **різні способи в різних місцях**. Ми обрали другий і записали його в одній функції. У реальному проєкті варто спитати бухгалтерію, як округлює саме їхня 1С.

Помітьте й те, чого `parse_money` не робить: вона не округлює суму, яка прийшла. Округлювати можемо те, що порахували самі. Якщо ж джерело надіслало 583,333, це не наша копійка, і тихо її прибрати означає приховати чиюсь помилку.

З датами історія та сама. `24.11.2026` і `2026-11-20T00:00:00` зрозумілі, тож перебираємо відомі формати й відмовляємо решті:

```python
from datetime import date, datetime


def parse_date(value: Any) -> date:
    for pattern in ("%d.%m.%Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(value, pattern).date()
        except (TypeError, ValueError):
            continue
    raise ValueError(f"unknown date format: {value!r}")


UaDate = Annotated[date, BeforeValidator(parse_date)]
```

Перш ніж додавати до списку новий формат, подумайте, що ще під нього підійде. Дата `01122026` з M.E.Doc, пропущена через Excel, стає `1122026`. Спитайте Python, і він не заперечить:

```python
>>> from datetime import datetime
>>> datetime.strptime("1122026", "%d%m%Y").date()
datetime.date(2026, 2, 11)
```

Перше грудня перетворилося на одинадцяте лютого, інший податковий період, і жодної помилки. Тому в проєкті суцільний запис дозволено лише тоді, коли в ньому рівно вісім цифр.

> **Поширена хибна думка: «взяли `Decimal`, отже, все точно».** `Decimal(0.1)` старанно зберігає всю похибку, яка вже була у `float`, тому `Decimal` створюють із рядка. Ділення теж не завжди скінченне: `Decimal(100) / 3` доведеться десь обрізати. `Decimal` не скасовує округлення, він дає змогу вирішувати, де і як воно станеться.

Кожне поле документа тепер можна перевірити окремо. І саме тут ховається наступна пастка.

## 5. Кожне поле правильне, а документ бреше

Подивіться на рядок накладної: фільтр масляний, 10 штук по 85,00, сума 850,00, ПДВ 20 % дорівнює 150,00, разом 1000,00. Кількість додатна, суми мають два знаки, `Money` усе схвалить. Але 20 % від 850 становить 170, а не 150.

Жоден тип поля цього не помітить, бо він бачить одне число, а помилка живе **між** числами. Потрібна перевірка, яка запускається тоді, коли всі поля вже на місці:

```python
from typing import Self

from pydantic import ConfigDict, Field, model_validator


class Canonical(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Line(Canonical):
    name: str
    quantity: Decimal = Field(gt=0)
    price: Decimal = Field(ge=0)  # without VAT, up to 6 decimal places
    vat_percent: Decimal
    amount: Money  # without VAT
    vat: Money
    total: Money

    @model_validator(mode="after")
    def numbers_add_up(self) -> Self:
        price_error = self.quantity * Decimal("0.0000005")  # the price itself is rounded
        if abs(self.quantity * self.price - self.amount) > CENT + price_error:
            raise ValueError(f"{self.name}: quantity × price != amount")
        expected = round_money(self.amount * self.vat_percent / 100)
        if abs(expected - self.vat) > CENT:
            raise ValueError(f"{self.name}: VAT {self.vat}, expected {expected}")
        if self.amount + self.vat != self.total:
            raise ValueError(f"{self.name}: amount + VAT != total")
        return self
```

`mode="after"` означає «після перевірки всіх полів», тож у `self` лежать готові `Decimal`, і правила читаються майже так, як їх сказав би бухгалтер. Тепер наш рядок отримує відповідь: `Фільтр масляний: VAT 150.00, expected 170.00`.

Чому перші два правила допускають копійку розбіжності, а третє ні? Поставте себе на місце джерела. Візьмімо 3 штуки по 33,33: це 99,99, а 20 % від них 19,998. Одна програма округлить до 20,00, інша обріже до 19,99, і обидві по-своєму мають рацію. Відкинувши другу, ми завалимо карантин справними документами. А додавання округлення не потребує: 99,99 і 20,00 завжди дають 119,99, тож тут поблажок немає. **Допуск ставлять там, де джерело законно могло порахувати інакше**, і рівно такий, яким може бути ця різниця. Сам запис ми не «підправляємо», а зберігаємо таким, яким він прийшов.

З ціною є ще одна тонкість. Сім штук по 100 грн з ПДВ коштують без ПДВ 583,33, тобто 83,333333 за штуку. Якби ми зберегли ціну як `Money`, вийшло б 83,33 × 7 = 583,31, і справне замовлення не зійшлося б на дві копійки. Тому ціна за одиницю не є сумою в документі: це розрахункове число, і знаків їй потрібно більше. Залишок від її округлення враховує `price_error`.

З документом те саме: його підсумок має дорівнювати сумі рядків.

```python
class Document(Canonical):
    number: str = Field(min_length=1)
    doc_date: UaDate
    seller: Edrpou
    lines: tuple[Line, ...] = Field(min_length=1)
    total: Money
    order_number: str | None = None

    @model_validator(mode="after")
    def total_matches_lines(self) -> Self:
        expected = sum(line.total for line in self.lines)
        if expected != self.total:
            raise ValueError(f"document total {self.total}, lines give {expected}")
        return self
```

Лишилося пояснити базовий клас. `frozen=True` забороняє змінювати об'єкт: якби після перевірки хтось написав `document.total = 5`, гарантія «цифри сходяться» тихо зникла б. А `extra="forbid"` відхиляє незнайомі поля. Хто міг би їх надіслати, побачимо зараз.

> **Поширена хибна думка: «точне порівняння надійніше за допуск».** Воно суворіше, але не надійніше: карантин, у якому дев'ять документів із десяти справні, люди перестають читати, і десятий проходить повз. Так само шкодить і щедрий допуск «на всяк випадок». Надійна та межа, яку можна обґрунтувати, і яку перевіряє тест: 0,01 проходить, 0,02 ні.

## 6. Перекладач на вході

У нас є модель, якій можна вірити. Спробуймо віддати їй справжній документ «Вчасно» через `Document.model_validate(...)`. Він не пройде: замість `doc_date` там `date_document`, замість `seller` стоїть `owner_edrpou`, а сума в копійках. 1С не пройде тим паче.

Можна навчити `Document` розуміти всіх: додати варіанти назв, прапорець «у копійках», прапорець «з ПДВ». Через рік ця модель знатиме про кожне джерело все, і кожна зміна в 1С загрожуватиме звіту, оплатам і агенту. Це та сама історія, що з колонкою в базі на кроці 2.

Тож зробимо, як на переговорах: хай кожен говорить своєю мовою, а між ними сидить перекладач. Мову джерела описує **raw-модель**, нашу внутрішню мову описує **canonical-модель** (це і є `Document`), а перекладає звичайна функція, яку називають **мапером**.

```python
from pydantic import StrictInt


class Raw(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class VchasnoLine(Raw):
    name: str
    qty: Decimal
    price: StrictInt
    vat_rate: str
    sum: StrictInt
    vat: StrictInt


class VchasnoDocument(Raw):
    number: str
    date_document: str
    owner_edrpou: str
    amount: StrictInt
    order_ref: str | None = None
    items: list[VchasnoLine]
```

Raw-модель навмисно невибаглива. Вона не перевіряє контрольних цифр і не рахує ПДВ, а відповідає на одне питання: чи прийшло те, що це джерело зазвичай надсилає? Зайві поля вона пропускає повз (`extra="ignore"`), бо джерело має право додати нове поле, і через це зупинятися не варто. Згадайте пораду клієнтам з кроку 2: «ігноруйте невідоме». Тепер клієнтом є ми.

З canonical усе навпаки. Її заповнює лише наш мапер, тож незнайоме поле означає нашу власну описку, і мовчати про неї не можна. Звідси `extra="forbid"`.

А чому копійки мають тип `StrictInt`, а не `int`? Обіцяна зустріч із мовчазним правилом Pydantic. За замовчуванням він поблажливий і перетворює схоже на потрібне: рядок `"5"` на число 5. Для параметрів адреси це зручно. А тепер уявіть, що «Вчасно» після оновлення почало надсилати гривні рядком: `"1200.00"`. Звичайний `int` мовчки зробив би з нього 1200 копійок, і накладна на 1200 гривень стала б накладною на 12. `StrictInt` приймає лише справжнє ціле число, тож ми дізнаємося про зміну одразу.

Мапер виглядає нудно, і це його чеснота:

```python
def from_vchasno(raw: VchasnoDocument) -> Document:
    lines = [
        Line(
            name=item.name,
            quantity=item.qty,
            price=Decimal(item.price) / 100,
            vat_percent=vat_percent(item.vat_rate),
            amount=Decimal(item.sum) / 100,
            vat=Decimal(item.vat) / 100,
            total=Decimal(item.sum + item.vat) / 100,
        )
        for item in raw.items
    ]
    return Document(
        number=raw.number,
        doc_date=raw.date_document,
        seller=raw.owner_edrpou,
        lines=lines,
        total=Decimal(raw.amount) / 100,
        order_number=raw.order_ref,
    )
```

Усе, що варто знати про «Вчасно», зібрано тут: копійки ділимо на 100, продавець зветься `owner`, ставка ПДВ записана як `"20%"`. Функція `vat_percent` шукає ставку в маленькому словнику й відмовляє, якщо не знайшла.

Для 1С потрібні власна raw-модель і власний мапер. Поля в 1С названо українською, тому в raw-моделі їм дають зручні імена, а справжню назву вказують через `alias`: `total: Decimal = Field(alias="СумаДокументу")`. Відмінність у мапері одна, зате важлива: якщо `СумаВключаєПДВ` істинне, від суми рядка віднімаємо ПДВ. Обидві частини є в повному коді нижче.

І ось заради чого це було. Після перекладу накладна й замовлення говорять однією мовою, тож звірка, мета всього проєкту, стає одним порівнянням:

```python
invoice.total == order.total  # Decimal('1200.00') == Decimal('1200.00')
```

Цю межу між чужою й нашою моделлю в літературі називають **Anti-Corruption Layer**, шаром, що не дає чужим звичкам просочитися всередину. Він має ціну: на кожне джерело потрібні дві речі, raw-модель і мапер, і для програми з одним простим джерелом це може бути зайвим. У нас джерел п'ять, і зміна в будь-якому з них зачіпає один файл.

За тим самим рецептом підключають і те, що накладною не є. Вибірка з Excel по рахунку 207 «Запасні частини» має зовсім інші колонки: рахунок, операція, кількість, сума. Для неї беруть raw-модель рядка CSV, мапер і свою canonical-модель руху. Рахунок 205, залишки на складі чи інша сутність з іншої ERP додаються так само: **опиши, як приходить; опиши, як ми це розуміємо; напиши переклад**.

> **Поширена хибна думка: «дві моделі дублюють одна одну».** Поля й справді схожі, але міняються вони з різних причин: raw тоді, коли змінилося джерело, canonical тоді, коли змінилося наше розуміння документа. Зведені в одну, вони змусять вас щоразу зачіпати обидва боки.

Документ перекладено й перевірено. Залишилося вирішити, що робити з тим, який перевірки не пройшов.

## 7. Не кожна проблема є відмовою

Поки що `ValidationError` просто зупиняє програму. Якщо вночі синхронізується тисяча документів, а сьомий зіпсований, решта 993 не мають через це чекати ранку. Але й викинути сьомий не можна: це чиясь накладна.

Тому поганий документ відкладають убік разом із поясненням, що з ним не так. Це місце називають **карантином**. Людина подивиться, виправить довідник або попросить постачальника перевиставити документ, і його перевірять ще раз.

Чи всі проблеми однакові? Порівняйте чотири випадки:

| Що сталося | Чи можна вірити цифрам? | Рішення |
|---|---|---|
| Немає поля `number` | Невідомо: ми не розуміємо, що прийшло | Карантин, рівень `schema` |
| Рядки дають 1200,00, а підсумок 1100,00 | Ні: документ суперечить сам собі | Карантин, рівень `business` |
| Дата у майбутньому | Так, але це дивно | Пропустити з попередженням |
| Немає замовлення в 1С | Так, рахунок без замовлення законний | Пропустити з попередженням |

Межа проходить між другим і третім рядком. Перші два документи **неправильні**, два останні **підозрілі**. Неправильному вірити не можна, а підозрілий варто показати людині, але зупиняти його підстав немає. Так складаються три рівні перевірки: схема, бізнес-правила і якість даних.

Навіщо розрізняти перші два, якщо вирок однаковий? Бо виправляють їх різні люди. Помилка схеми зазвичай означає, що джерело змінило формат, і це робота програміста. Помилка бізнес-правила означає, що помилився той, хто створив документ, і це справа бухгалтера.

Тепер зберемо все в одну функцію. Рівні йдуть по черзі, бо кожен спирається на попередній:

```python
SOURCES = {"vchasno": (VchasnoDocument, from_vchasno), "erp": (ErpOrder, from_erp)}


def check(source: str, payload: dict, today: date) -> Result:
    raw_model, mapper = SOURCES[source]
    try:
        raw = raw_model.model_validate(payload)
    except ValidationError as exc:
        return quarantine("schema", exc)
    try:
        document = mapper(raw)
    except (ValueError, ArithmeticError) as exc:  # ValidationError is a ValueError too
        return quarantine("business", exc)
    warnings = []
    if document.doc_date > today:
        warnings.append("future_date")
    if source == "vchasno" and document.order_number is None:
        warnings.append("no_order")
    return Result(outcome="validated", document=document, warnings=warnings)
```

Функція ніколи не кидає винятку через поганий документ, а завжди повертає рішення: `validated` або `quarantined`, з причинами. Сьогоднішню дату вона отримує параметром, а не питає в годинника. Знайома думка: не створюй, а попроси. Завдяки цьому тест про «дату в майбутньому» не почне падати, коли майбутнє настане.

> **Поширена хибна думка: «що суворіша перевірка, то кращі дані».** Якщо відкидати все незвичне, бухгалтер почне обходити систему: впише вигаданий номер замовлення, аби документ пройшов. Дані стануть гіршими, ніж були, та ще й виглядатимуть правильними. Відмовляйте там, де цифрам не можна вірити, а решту показуйте.

### Увесь приклад в одному файлі

Вище ми показували лише головне. Ось уся приймальня з імпортами, мапером для 1С і невеликою перевіркою наприкінці. Замініть нею вміст `data/local/intake.py` і запускайте з кореня проєкту: приклад читає `testdata/`.

<details>
<summary><b>Показати повний код intake.py</b></summary>

```python
"""Learning example of step 3: document intake in a single file. Run from the project root."""

import json
import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated, Any, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictInt,
    ValidationError,
    model_validator,
)

CENT = Decimal("0.01")
SPACES = re.compile(r"\s")  # \s also matches the no-break space from Excel


# --- Section 3: ЄДРПОУ ---


def check_digit(first7: str) -> int:
    digits = [int(ch) for ch in first7]
    weights = [1, 2, 3, 4, 5, 6, 7]
    if 30_000_000 <= int(first7) * 10 <= 60_000_000:
        weights = [7, 1, 2, 3, 4, 5, 6]
    for shift in (0, 2):
        rest = sum(d * (w + shift) for d, w in zip(digits, weights, strict=True)) % 11
        if rest < 10:
            return rest
    return 0


def validate_edrpou(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("EDRPOU must be a string: a number loses leading zeros")
    code = SPACES.sub("", value)
    if not re.fullmatch(r"[0-9]{8}", code):
        raise ValueError("EDRPOU must have exactly 8 digits")
    if check_digit(code[:7]) != int(code[7]):
        raise ValueError("EDRPOU check digit is wrong")
    return code


Edrpou = Annotated[str, BeforeValidator(validate_edrpou)]


# --- Section 4: money and dates ---


def parse_money(value: Any) -> Decimal:
    if not isinstance(value, str | int | Decimal) or isinstance(value, bool):
        raise ValueError("money must be a string, an integer or a Decimal")
    text = SPACES.sub("", str(value))
    if isinstance(value, str) and re.search(r"[.,]\d{3,}$", text):
        raise ValueError("ambiguous amount: is '1,000' one or a thousand?")
    try:
        amount = Decimal(text.replace(",", "."))
    except InvalidOperation:
        raise ValueError(f"not an amount: {value!r}") from None
    if not amount.is_finite() or abs(amount) >= 10**15:
        raise ValueError("amount is not finite or too large")
    if amount != round_money(amount):
        raise ValueError("amount has more than 2 decimal places")
    return round_money(amount)


def round_money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_date(value: Any) -> date:
    for pattern in ("%d.%m.%Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(value, pattern).date()
        except (TypeError, ValueError):
            continue
    raise ValueError(f"unknown date format: {value!r}")


Money = Annotated[Decimal, BeforeValidator(parse_money)]
UaDate = Annotated[date, BeforeValidator(parse_date)]


# --- Section 5: canonical models, the numbers must add up ---


class Canonical(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Line(Canonical):
    name: str
    quantity: Decimal = Field(gt=0)
    price: Decimal = Field(ge=0)  # without VAT, up to 6 decimal places
    vat_percent: Decimal
    amount: Money  # without VAT
    vat: Money
    total: Money

    @model_validator(mode="after")
    def numbers_add_up(self) -> Self:
        price_error = self.quantity * Decimal("0.0000005")  # the price itself is rounded
        if abs(self.quantity * self.price - self.amount) > CENT + price_error:
            raise ValueError(f"{self.name}: quantity × price != amount")
        expected = round_money(self.amount * self.vat_percent / 100)
        if abs(expected - self.vat) > CENT:
            raise ValueError(f"{self.name}: VAT {self.vat}, expected {expected}")
        if self.amount + self.vat != self.total:
            raise ValueError(f"{self.name}: amount + VAT != total")
        return self


class Document(Canonical):
    number: str = Field(min_length=1)
    doc_date: UaDate
    seller: Edrpou
    lines: tuple[Line, ...] = Field(min_length=1)
    total: Money
    order_number: str | None = None

    @model_validator(mode="after")
    def total_matches_lines(self) -> Self:
        expected = sum(line.total for line in self.lines)
        if expected != self.total:
            raise ValueError(f"document total {self.total}, lines give {expected}")
        return self


# --- Section 6: raw models and mappers ---


class Raw(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class VchasnoLine(Raw):
    name: str
    qty: Decimal
    price: StrictInt
    vat_rate: str
    sum: StrictInt
    vat: StrictInt


class VchasnoDocument(Raw):
    number: str
    date_document: str
    owner_edrpou: str
    amount: StrictInt
    order_ref: str | None = None
    items: list[VchasnoLine]


class ErpItem(Raw):
    description: str = Field(alias="Description")


class ErpLine(Raw):
    item: ErpItem = Field(alias="Номенклатура")
    quantity: Decimal = Field(alias="Кількість", gt=0)
    vat_rate: str = Field(alias="СтавкаПДВ")
    amount: Decimal = Field(alias="Сума")
    vat: Decimal = Field(alias="СумаПДВ")


class ErpSupplier(Raw):
    edrpou: str = Field(alias="КодПоЄДРПОУ")


class ErpOrder(Raw):
    number: str = Field(alias="Number")
    date: str = Field(alias="Date")
    supplier: ErpSupplier = Field(alias="Контрагент")
    with_vat: bool = Field(alias="СумаВключаєПДВ")
    total: Decimal = Field(alias="СумаДокументу")
    lines: list[ErpLine] = Field(alias="Товари")


VAT_PERCENT = {"20%": Decimal(20), "ПДВ20": Decimal(20)}


def vat_percent(rate: str) -> Decimal:
    if rate not in VAT_PERCENT:
        raise ValueError(f"unknown VAT rate: {rate!r}")
    return VAT_PERCENT[rate]


def from_vchasno(raw: VchasnoDocument) -> Document:
    lines = [
        Line(
            name=item.name,
            quantity=item.qty,
            price=Decimal(item.price) / 100,
            vat_percent=vat_percent(item.vat_rate),
            amount=Decimal(item.sum) / 100,
            vat=Decimal(item.vat) / 100,
            total=Decimal(item.sum + item.vat) / 100,
        )
        for item in raw.items
    ]
    return Document(
        number=raw.number,
        doc_date=raw.date_document,
        seller=raw.owner_edrpou,
        lines=lines,
        total=Decimal(raw.amount) / 100,
        order_number=raw.order_ref,
    )


def from_erp(raw: ErpOrder) -> Document:
    lines = []
    for line in raw.lines:
        amount = line.amount - line.vat if raw.with_vat else line.amount
        lines.append(
            Line(
                name=line.item.description,
                quantity=line.quantity,
                price=(amount / line.quantity).quantize(Decimal("0.000001")),
                vat_percent=vat_percent(line.vat_rate),
                amount=amount,
                vat=line.vat,
                total=amount + line.vat,
            )
        )
    return Document(
        number=raw.number,
        doc_date=raw.date,
        seller=raw.supplier.edrpou,
        lines=lines,
        total=raw.total,
    )


# --- Section 7: one decision for every document ---

SOURCES = {"vchasno": (VchasnoDocument, from_vchasno), "erp": (ErpOrder, from_erp)}


class Result(BaseModel):
    outcome: str
    document: Document | None = None
    errors: list[str] = []
    warnings: list[str] = []


def quarantine(level: str, exc: Exception) -> Result:
    if not isinstance(exc, ValidationError):
        return Result(outcome="quarantined", errors=[f"{level}: {exc}"])
    errors = []
    for error in exc.errors():
        field = ".".join(str(part) for part in error["loc"]) or "document"
        errors.append(f"{level}: {field}: {error['msg']}")
    return Result(outcome="quarantined", errors=errors)


def check(source: str, payload: dict, today: date) -> Result:
    raw_model, mapper = SOURCES[source]
    try:
        raw = raw_model.model_validate(payload)
    except ValidationError as exc:
        return quarantine("schema", exc)
    try:
        document = mapper(raw)
    except (ValueError, ArithmeticError) as exc:  # ValidationError is a ValueError too
        return quarantine("business", exc)
    warnings = []
    if document.doc_date > today:
        warnings.append("future_date")
    if source == "vchasno" and document.order_number is None:
        warnings.append("no_order")
    return Result(outcome="validated", document=document, warnings=warnings)


if __name__ == "__main__":
    invoice = json.loads(Path("testdata/vchasno/documents.json").read_text("utf-8"))["documents"][0]
    order = json.loads(Path("testdata/erp_1c/purchase_orders.json").read_text("utf-8"))["value"][0]
    today = date(2026, 12, 28)

    good = check("vchasno", invoice, today)
    expected = check("erp", order, today)
    print(good.outcome, good.document.number, good.document.total)
    print(expected.outcome, expected.document.number, expected.document.total)
    print("order and invoice match:", good.document.total == expected.document.total)

    del invoice["number"]
    print(check("vchasno", invoice, today).errors)
    invoice |= {"number": "РН-000125", "amount": 110000}
    print(check("vchasno", invoice, today).errors)
    invoice |= {"amount": 120000, "date_document": "15.01.2027", "order_ref": None}
    print(check("vchasno", invoice, today).warnings)
```

</details>

Команда `uv run python data/local/intake.py` надрукує:

```text
validated РН-000125 1200.00
validated ЗП-0042 1200.00
order and invoice match: True
['schema: number: Field required']
['business: document: Value error, document total 1100.00, lines give 1200.00']
['future_date', 'no_order']
```

Тепер зробіть останній дослід: проведіть через `check` другий документ «Вчасно», рахунок РН-000131.

```python
documents = json.loads(Path("testdata/vchasno/documents.json").read_text("utf-8"))["documents"]
check("vchasno", documents[1], today).errors
# ["business: unknown VAT rate: 'без ПДВ'"]
```

Документ справний, а приймальня його не впустила. Продавцем тут є підприємець: ПДВ він не нараховує, а замість ЄДРПОУ має десятизначний РНОКПП. Наша модель про таких просто не знала. Це теж користь карантину: він показує не лише чужі помилки, а й **прогалини в нашому розумінні**. Якби ми мовчки підставили нуль, то й далі не знали б, що частина постачальників працює без ПДВ. У проєкті цю прогалину закрито: там є тип `Ipn` і ставка `VatRate.EXEMPT`.

## 8. Ще одне джерело чужих даних

Є дані, які ми зазвичай чужими не вважаємо, хоча приходять вони так само ззовні. Це налаштування. Файл `.env` пише людина, на сервері його пише інша людина, а описка в ньому нічим не краща за описку в накладній: `ACCESS_TOKEN_EXPIRE_MINUTES=thirty` проявиться аж тоді, коли хтось спробує увійти.

Інструмент для цього у нас уже є. Пакет **pydantic-settings** дає клас `BaseSettings`: це та сама модель, тільки словник вона збирає сама, зі змінних середовища й `.env`. Ось фрагмент із нашого `core/config.py`:

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", hide_input_in_errors=True, ...)

    environment: Literal["dev", "test", "prod"] = "dev"
    jwt_secret_key: SecretStr = Field(default=SecretStr(DEV_JWT_SECRET), min_length=32)
    access_token_expire_minutes: int = Field(default=30, ge=1, le=24 * 60)
```

Зіпсуймо налаштування. Збережіть це як `data/local/settings_demo.py` і запустіть `uv run python data/local/settings_demo.py`:

```python
import os

from pydantic import ValidationError

from integration_platform.core import Settings

print(repr(Settings(_env_file=None).jwt_secret_key))  # SecretStr('**********')

os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "0"
try:
    Settings(_env_file=None)
except ValidationError as exc:
    print(exc)  # ... Input should be greater than or equal to 1
```

Застосунок створює `Settings` на старті, тому з поганим значенням він просто не запуститься. Звучить суворо, але порівняйте: сервіс, який не стартував, помітять за хвилину під час розгортання, а сервіс, який стартував неправильним, помітять клієнти. Тут карантину немає, бо працювати далі нема з чим.

У моделі є й бізнес-правило, знайоме за розділом 5: `model_validator` не дає запуститися з `ENVIRONMENT=prod` і навчальним секретом, адже той лежить у публічному репозиторії.

> **Поширена хибна думка: «`SecretStr` шифрує секрет».** Він лише не дає надрукувати його випадково: у журналі замість ключа будуть зірочки. У пам'яті та в `.env` секрет лежить відкритим текстом, а `get_secret_value()` повертає його будь-кому. Тому `.env` не потрапляє в Git, а в робочих системах секрети тримають у спеціальному сховищі.

## 9. Уся картина разом

Простежмо шлях накладної від «Вчасно» до рішення:

```mermaid
flowchart TD
    S[«Вчасно» надсилає JSON] --> R{Raw-модель: чи знайома структура?}
    R -- ні --> Q1[Карантин: schema]
    R -- так --> M[Мапер перекладає: копійки в гривні, owner у seller]
    M --> C{Canonical-модель: чи правильні коди й суми, чи сходяться цифри?}
    C -- ні --> Q2[Карантин: business]
    C -- так --> K{Перевірка якості: чи немає чогось дивного?}
    K -- є --> W[validated з попередженнями]
    K -- немає --> V[validated]
```

Зліва від мапера живуть формати джерел, справа лише наша модель. База, звіти й агент ніколи не дізнаються, що десь існують копійки та поле `КодПоЄДРПОУ`.

А тепер відкрийте проєкт. Частини ті самі, тільки правил більше:

- [`contracts/types.py`](../../src/integration_platform/contracts/types.py): типи з розділів 3 і 4. Поруч із `Edrpou` і `Money` є `Ipn`, `UaIban`, `UnitPrice`, `UaDate` і `VatRate`. Відмінність: наш приклад відхиляв `float`, а проєкт приймає `120.5`, бо саме так Python читає числа з JSON 1С, і перетворює його через `str`. Порахований у `float` `0.1 + 0.2` він відкине.
- [`contracts/models.py`](../../src/integration_platform/contracts/models.py): canonical-моделі з розділу 5. Замість спільного `Document` тут окремі `Invoice` і `PurchaseOrder`, бо в накладної є продавець і покупець, а в замовлення лише постачальник. `StockMovement` описує рух по будь-якому рахунку, зокрема 207. `ExternalRef` пам'ятає, з якого джерела і під яким номером прийшов запис.
- [`ingestion/raw.py`](../../src/integration_platform/ingestion/raw.py) і [`ingestion/mapping.py`](../../src/integration_platform/ingestion/mapping.py): мови джерел і перекладачі з розділу 6.
- [`ingestion/quality.py`](../../src/integration_platform/ingestion/quality.py): попередження з розділу 7. Тут уже враховано й реєстр: чи не припинено продавця і чи справді він платник ПДВ.
- [`ingestion/validation.py`](../../src/integration_platform/ingestion/validation.py): функція `validate_document`, старша сестра нашої `check`.
- [`core/config.py`](../../src/integration_platform/core/config.py): налаштування з розділу 8.

Чому моделі лежать в окремому пакеті `contracts`, а не в `ingestion`, де їх створюють? Бо користуються ними всі: API документів, звірка, згодом агент. На кроці 12, коли модулі стануть сервісами, `contracts` буде спільною бібліотекою. Там же лежить подія `DocumentReceived`, якою модулі обмінюватимуться з кроку 8.

Ключові функції ви напишете самі у [стартовій версії](README.md#стартова-версія-напишіть-ключовий-код-самі).

## 10. Звички, які варто взяти з собою

**Перевіряйте на межі, а всередині довіряйте.** Якщо `Document` існує, його цифри сходяться, і повторювати перевірку в кожній функції не треба. Коли ж рука тягнеться написати `if total is None` глибоко всередині, спитайте, чому це пропустили на вході.

**Очищайте, але не вгадуйте.** Пробіли, регістр IBAN і кома замість крапки змісту не несуть. Втрачені нулі, `1,000` чи семизначна дата несуть, і чесна відмова з причиною дешевша за вдалий здогад.

**Хай кожне правило живе в одному місці.** Перевірка коду належить типові, зв'язок між полями належить моделі, назви полів джерела належать маперу. Тоді на питання «чому відхилили?» є одна адреса, а на зміну в 1С одна правка.

**Пояснюйте відмову.** Причина має назвати рівень, поле й суть, бо читатиме її людина, яка не бачила коду. Але будьте обережні з вхідним значенням: Pydantic друкує його в тексті помилки, а там може бути РНОКПП людини чи пароль. У журнали його бездумно не пишуть.

**Збирайте брудні приклади.** Кожне дивне значення, яке ви зустріли, заслуговує на рядок у [`testdata/dirty/cases.json`](../../testdata/dirty/cases.json). Тест прочитає його сам, тож каталог стає і документацією, і захистом від повторення. З такими тестами ми докладно працюватимемо на кроці 4.

Оригінал документа при цьому ніколи не змінюйте, навіть якщо точно знаєте, як його «виправити»: він є доказом того, що саме надіслало джерело. На кроці 7 оригінали отримають власне сховище. А закріпити вивчене допоможуть [вправи](exercises.md) і [квіз](quiz.md).

## 11. Конспект

Сторінка для швидкого повторення. Якщо якийсь рядок незрозумілий, поверніться до вказаного розділу.

**Головна думка.** Чужим даним не вірять, доки їх не перевірено на вході. Після перевірки система працює лише зі своєю моделлю.

| Термін | Означення | Розділ |
|---|---|---|
| Модель (`BaseModel`) | Клас, який за анотаціями перевіряє й перетворює вхідні дані | 2 |
| `ValidationError` | Виняток зі списком усіх знайдених проблем: поле, причина, значення | 2 |
| Контрольна цифра | Остання цифра коду, обчислена з попередніх; ловить описки | 3 |
| `Annotated` + `BeforeValidator` | Новий тип: базовий тип і функція, яка бачить сире значення | 3 |
| `TypeAdapter` | Перевіряє значення за типом без моделі | 3 |
| `Decimal` | Десяткове число без двійкової похибки `float` | 4 |
| `model_validator(mode="after")` | Правило, що зв'язує кілька вже перевірених полів | 5 |
| Допуск | Найбільша розбіжність, яку джерело могло отримати законним округленням | 5 |
| Raw-модель | Документ таким, яким його надсилає джерело | 6 |
| Canonical-модель | Єдине внутрішнє розуміння документа | 6 |
| Мапер | Функція, що перекладає raw у canonical; лише вона знає звички джерела | 6 |
| Anti-Corruption Layer | Межа, що не пускає чужі формати всередину системи | 6 |
| Карантин | Місце для відхилених документів разом із причинами | 7 |
| `BaseSettings` | Модель, яка читає змінні середовища й `.env` | 8 |

**Де писати правило**

| Правило | Місце | Приклад |
|---|---|---|
| Про одне значення | Тип | Контрольна цифра ЄДРПОУ |
| Про кілька полів | `model_validator` | Сума + ПДВ = разом |
| Про назви й одиниці джерела | Мапер | Копійки поділити на 100 |
| Про підозріле, але можливе | Перевірка якості | Дата в майбутньому |

**Рівні перевірки.** Схема (незнайома структура) і бізнес-правила (цифри не сходяться) ведуть у карантин. Якість (підозріло) дає `validated` з попередженням.

**Контрольна цифра ЄДРПОУ.** Ваги 1–7, а для кодів від 30 до 60 мільйонів 7, 1, 2, 3, 4, 5, 6. Остача від ділення суми добутків на 11. Якщо 10, ваги збільшити на 2 і повторити; якщо знову 10, цифра 0.

**Гроші.** `Decimal` із рядка, а не з `float`. Суми мають два знаки, ціна за одиницю до шести. Округлюємо лише те, що порахували самі, і однією функцією. Неоднозначне `1,000` відхиляємо.

**Зайві поля.** Raw їх ігнорує (джерело має право додати нове), canonical забороняє (це описка в мапері).

**Налаштування.** Хибне значення зупиняє застосунок на старті. `SecretStr` ховає секрет від журналів, але не шифрує.

## 12. Що читати далі

Офіційну документацію найкраще відкривати з конкретним запитанням. Ось куди йти за продовженням кожного розділу.

- **Моделі (розділ 2).** [Models](https://pydantic.dev/docs/validation/latest/concepts/models/) пояснює `model_validate` і параметр `extra`, а [Error Handling](https://pydantic.dev/docs/validation/latest/errors/errors/) показує, що лежить у `exc.errors()`.
- **Власні типи (розділ 3).** У [Types](https://pydantic.dev/docs/validation/latest/concepts/types/) читайте про `Annotated`. [Validators](https://pydantic.dev/docs/validation/latest/concepts/validators/) порівнює `Before`, `After`, `Plain` і `Wrap` та пояснює порядок, якщо валідаторів кілька. Про перевірку без моделі розповідає [Type Adapter](https://pydantic.dev/docs/validation/latest/concepts/type_adapter/).
- **Гроші (розділ 4).** На початку [модуля decimal](https://docs.python.org/3/library/decimal.html) пояснено, чим він відрізняється від `float`, а розділ «Rounding modes» перелічує способи округлення. Звідки береться похибка `float`, показує [Floating-Point Arithmetic](https://docs.python.org/3/tutorial/floatingpoint.html).
- **Правила для кількох полів (розділ 5).** Розділ «Model validators» на сторінці [Validators](https://pydantic.dev/docs/validation/latest/concepts/validators/).
- **Raw-моделі (розділ 6).** [Alias](https://pydantic.dev/docs/validation/latest/concepts/alias/) про імена полів джерела, [Strict Mode](https://pydantic.dev/docs/validation/latest/concepts/strict_mode/) про те, що Pydantic перетворює мовчки, а повна таблиця перетворень є в [Conversion Table](https://pydantic.dev/docs/validation/latest/concepts/conversion_table/). Про шар-перекладач читайте [Anti-Corruption Layer pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/anti-corruption-layer).
- **Налаштування (розділ 8).** [Settings Management](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/): зверніть увагу на порядок джерел, бо змінна середовища перемагає `.env`.
