from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Optional


class RecordStatus(Enum):
    VALID_SALE = "VALID_SALE"
    RETURN_OR_CANCEL = "RETURN_OR_CANCEL"
    INVALID = "INVALID"


@dataclass
class Transaction:
    row_number: int
    invoice_no: str
    stock_code: str
    description: str
    quantity: int
    invoice_date: Optional[datetime]
    unit_price: float
    customer_id: Optional[str]
    country: str
    status: RecordStatus
    invalid_reason: Optional[str] = None

    @property
    def revenue(self) -> float:
        """Calculate revenue only for valid sales transactions."""
        if self.status == RecordStatus.VALID_SALE:
            return self.quantity * self.unit_price
        return 0.0
