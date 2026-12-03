from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

TransactionType = Literal["sale", "expense", "purchase", "credit", "repayment"]
CreditDirection = Literal["given", "repayment"]


def _clean_phone(value: str) -> str:
    compact = value.strip().replace(" ", "").replace("-", "")
    if compact.startswith("+"):
        digits = compact[1:]
        if not digits.isdigit() or not 10 <= len(digits) <= 15:
            raise ValueError("Enter a valid phone number.")
        return compact
    if not compact.isdigit() or not 10 <= len(compact) <= 15:
        raise ValueError("Enter a valid phone number.")
    return compact


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    shop_name: str = Field(min_length=2, max_length=160)
    owner_name: str = Field(min_length=2, max_length=160)
    phone: str
    category: str = Field(min_length=2, max_length=80)
    currency: str = "PKR"

    @field_validator("phone")
    @classmethod
    def phone_ok(cls, value: str) -> str:
        return _clean_phone(value)

    @field_validator("currency")
    @classmethod
    def currency_ok(cls, value: str) -> str:
        code = value.strip().upper()
        if code != "PKR":
            raise ValueError("Only PKR is supported.")
        return code


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ShopOut(BaseModel):
    id: int
    name: str
    owner_name: str
    phone: str
    category: str
    currency: str


class UserOut(BaseModel):
    id: int
    email: EmailStr
    created_at: datetime


class AuthOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    shop: ShopOut


class ShopUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    owner_name: str = Field(min_length=2, max_length=160)
    phone: str
    category: str = Field(min_length=2, max_length=80)

    @field_validator("phone")
    @classmethod
    def phone_ok(cls, value: str) -> str:
        return _clean_phone(value)


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(default="General", min_length=1, max_length=80)
    unit: str = Field(default="piece", min_length=1, max_length=20)
    stock_millis: int = Field(ge=0)
    purchase_price_paisa: int = Field(ge=0)
    selling_price_paisa: int = Field(ge=0)
    low_stock_millis: int = Field(ge=0)


class ProductPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    category: str | None = Field(default=None, min_length=1, max_length=80)
    unit: str | None = Field(default=None, min_length=1, max_length=20)
    stock_millis: int | None = Field(default=None, ge=0)
    purchase_price_paisa: int | None = Field(default=None, ge=0)
    selling_price_paisa: int | None = Field(default=None, ge=0)
    low_stock_millis: int | None = Field(default=None, ge=0)


class ProductOut(BaseModel):
    id: int
    name: str
    category: str
    unit: str
    stock_millis: int
    purchase_price_paisa: int
    selling_price_paisa: int
    low_stock_millis: int
    low_stock: bool
    created_at: datetime


class MovementOut(BaseModel):
    id: int
    delta_millis: int
    reason: str
    effective: bool
    transaction_id: int | None
    created_at: datetime


class CustomerIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    phone: str = ""
    notes: str = Field(default="", max_length=400)
    confirm_duplicate: bool = False

    @field_validator("phone")
    @classmethod
    def phone_ok(cls, value: str) -> str:
        if not value.strip():
            return ""
        return _clean_phone(value)


class CustomerOut(BaseModel):
    id: int
    name: str
    phone: str
    notes: str
    outstanding_paisa: int
    created_at: datetime


class ItemIn(BaseModel):
    product_id: int | None = None
    product_name: str = Field(default="", max_length=120)
    unit: str = Field(default="piece", max_length=20)
    quantity_millis: int = Field(gt=0)
    line_total_paisa: int = Field(gt=0)


class RefundLineIn(BaseModel):
    item_id: int
    quantity_millis: int = Field(gt=0)
    line_total_paisa: int = Field(gt=0)
    restore_stock: bool = True


class RefundIn(BaseModel):
    occurred_on: date
    description: str = Field(default="", max_length=500)
    lines: list[RefundLineIn] = Field(min_length=1)


class TransactionIn(BaseModel):
    type: TransactionType
    customer_id: int | None = None
    occurred_on: date
    description: str = Field(default="", max_length=500)
    items: list[ItemIn] = Field(default_factory=list)
    amount_paisa: int | None = Field(default=None, gt=0)
    suggestion_id: int | None = None


class ItemOut(BaseModel):
    id: int
    product_id: int | None
    product_name: str
    unit: str
    quantity_millis: int
    unit_price_paisa: int
    line_total_paisa: int
    cost_paisa: int


class TransactionOut(BaseModel):
    id: int
    type: str
    status: str
    customer_id: int | None
    customer_name: str | None
    occurred_on: date
    description: str
    total_paisa: int
    items: list[ItemOut]
    created_at: datetime


class PageOut(BaseModel):
    items: list
    total: int
    page: int
    page_size: int


class CreditIn(BaseModel):
    customer_id: int
    direction: CreditDirection
    amount_paisa: int = Field(gt=0)
    occurred_on: date
    note: str = Field(default="", max_length=300)


class CreditOut(BaseModel):
    id: int
    customer_id: int
    customer_name: str
    transaction_id: int
    direction: str
    amount_paisa: int
    note: str
    occurred_on: date
    voided: bool


class LedgerEntryOut(BaseModel):
    id: int
    direction: str
    amount_paisa: int
    note: str
    occurred_on: date
    transaction_id: int
    voided: bool


class ParseIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    conversation_id: int | None = None


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    conversation_id: int | None = None


class FactOut(BaseModel):
    label: str
    paisa: int | None = None
    text: str | None = None


class RowOut(BaseModel):
    name: str
    detail: str = ""
    paisa: int | None = None
