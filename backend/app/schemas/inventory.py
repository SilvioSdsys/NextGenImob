"""Schemas Pydantic v2 para inventário (developments, units, unit_price_history)."""
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, field_validator


class DevelopmentCreate(BaseModel):
    name: str
    description: Optional[str] = None
    address: str
    city: str
    state: str
    status: str = "planning"
    launch_date: Optional[date] = None
    delivery_date: Optional[date] = None
    floor_plan_image_url: Optional[str] = None
    cover_image_url: Optional[str] = None
    min_entry_percent: Decimal = Decimal("20.00")
    max_discount_percent: Decimal = Decimal("5.00")
    layout_type: str = "vertical"

    @field_validator("state")
    @classmethod
    def state_two_chars(cls, v: str) -> str:
        if len(v) != 2:
            raise ValueError("state deve ter 2 caracteres")
        return v.upper()


class DevelopmentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    address: Optional[str] = None
    status: Optional[str] = None
    floor_plan_image_url: Optional[str] = None
    cover_image_url: Optional[str] = None
    min_entry_percent: Optional[Decimal] = None
    max_discount_percent: Optional[Decimal] = None
    layout_type: Optional[str] = None


class DevelopmentResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    address: str
    city: str
    state: str
    status: str
    layout_type: str = "vertical"
    launch_date: Optional[date] = None
    delivery_date: Optional[date] = None
    total_units: int
    floor_plan_image_url: Optional[str] = None
    cover_image_url: Optional[str] = None
    min_entry_percent: Decimal
    max_discount_percent: Decimal
    created_at: datetime

    model_config = {"from_attributes": True}


class UnitResponse(BaseModel):
    id: int
    development_id: int
    floor: int
    unit_number: str
    block: Optional[str] = None
    section: Optional[str] = None
    category: str = "apartment"
    type: str
    area_m2: Decimal
    base_price: Decimal
    current_price: Decimal
    status: str
    reserved_until: Optional[datetime] = None
    reserved_by: Optional[int] = None
    floor_plan_x: Optional[float] = None
    floor_plan_y: Optional[float] = None
    floor_plan_width: Optional[float] = None
    floor_plan_height: Optional[float] = None

    model_config = {"from_attributes": True}


class UnitPriceUpdate(BaseModel):
    new_price: Decimal
    change_reason: str


class UnitPriceHistoryResponse(BaseModel):
    id: int
    old_price: Decimal
    new_price: Decimal
    change_reason: str
    changed_by: int
    changed_at: datetime

    model_config = {"from_attributes": True}


class WSInventoryEvent(BaseModel):
    """Payload de evento WebSocket de inventário."""
    type: str  # "unit_updated" | "unit_reserved" | "unit_released" | "pong"
    unit_id: Optional[int] = None
    development_id: Optional[int] = None
    new_status: Optional[str] = None
    reserved_until: Optional[datetime] = None
    reserved_by_name: Optional[str] = None
    current_price: Optional[str] = None
