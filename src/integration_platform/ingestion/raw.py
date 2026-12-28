"""Raw models: documents exactly as sources send them (level 1 of validation, the schema).

Raw models check structure and types only. They keep the source's field names as aliases, so a
renamed field in 1С fails here, before any business logic. Unknown fields are ignored: sources
add fields all the time, and that must not break the platform.
"""

from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, StrictInt

RawNumber = Decimal | int | float | str
Kopecks = StrictInt  # strict: a string "1200.00" is hryvnias and must not become 12.00


class RawModel(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True, frozen=True)


# --- 1С/BAS OData ------------------------------------------------------------------------


class ErpCounterpartyRaw(RawModel):
    ref_key: str | None = Field(default=None, alias="Ref_Key")
    description: str = Field(alias="Description")
    edrpou: str = Field(default="", alias="КодПоЄДРПОУ")
    tax_number: str = Field(default="", alias="ІПН")  # 12-digit VAT number or 10-digit РНОКПП
    vat_payer: bool | None = Field(default=None, alias="ПлатникПДВ")
    iban: str | None = Field(default=None, alias="ОсновнийБанківськийРахунок")


class ErpNomenclatureRaw(RawModel):
    code: str = Field(alias="Code")
    description: str = Field(alias="Description")


class ErpOrderLineRaw(RawModel):
    line_number: str = Field(alias="LineNumber")
    nomenclature: ErpNomenclatureRaw = Field(alias="Номенклатура")
    unit: str = Field(default="шт", alias="ОдиницяВиміру")
    quantity: RawNumber = Field(alias="Кількість")
    price: RawNumber = Field(alias="Ціна")
    amount: RawNumber = Field(alias="Сума")
    vat_rate: str = Field(alias="СтавкаПДВ")
    vat: RawNumber = Field(alias="СумаПДВ")


class ErpPurchaseOrderRaw(RawModel):
    ref_key: str = Field(alias="Ref_Key")
    number: str = Field(alias="Number")
    date: str = Field(alias="Date")
    posted: bool = Field(alias="Posted")
    deletion_mark: bool = Field(default=False, alias="DeletionMark")
    counterparty_key: str = Field(alias="Контрагент_Key")
    counterparty: ErpCounterpartyRaw = Field(alias="Контрагент")
    currency: str = Field(default="UAH", alias="ВалютаДокументу")
    prices_include_vat: bool = Field(alias="СумаВключаєПДВ")
    total: RawNumber = Field(alias="СумаДокументу")
    lines: list[ErpOrderLineRaw] = Field(alias="Товари")


# --- «Вчасно» ------------------------------------------------------------------------------


class VchasnoItemRaw(RawModel):
    name: str
    unit: str = "шт"
    qty: RawNumber
    price: Kopecks
    vat_rate: str
    sum: Kopecks  # without VAT
    vat: Kopecks


class VchasnoDocumentRaw(RawModel):
    id: str
    number: str
    date_document: str
    category: str
    status: str
    owner_edrpou: str
    owner_title: str
    recipient_edrpou: str
    recipient_title: str
    amount: Kopecks  # with VAT
    currency: str = "UAH"
    order_ref: str | None = None
    items: list[VchasnoItemRaw]


# --- Excel / CSV ---------------------------------------------------------------------------


class StockCsvRowRaw(RawModel):
    account: str = Field(alias="Рахунок")
    date: str = Field(alias="Дата")
    operation: str = Field(alias="Операція")
    item_code: str = Field(alias="Код")
    item_name: str = Field(alias="Номенклатура")
    quantity: str = Field(alias="Кількість")
    unit: str = Field(alias="Од.")
    amount: str = Field(alias="Сума")
    document: str = Field(default="", alias="Документ")
