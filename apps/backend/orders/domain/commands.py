from dataclasses import dataclass
from decimal import Decimal
from typing import Optional


@dataclass(frozen=True)
class Command:
    pass


@dataclass(frozen=True)
class CreateOrderFromQuoteCommand(Command):
    quote_id: int
    supplier_name: str
    product_name: str
    unit_cost: Optional[Decimal] = None
    shipping_cost: Optional[Decimal] = None
    sample_cost: Optional[Decimal] = None
    minimum_order_quantity: Optional[int] = None
    production_time: Optional[int] = None
    units: Optional[int] = None
