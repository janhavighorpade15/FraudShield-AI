from typing import Literal
import re
from pydantic import BaseModel, Field, ConfigDict, field_validator

TYPES = ("PAYMENT", "TRANSFER", "CASH_OUT", "CASH_IN", "DEBIT")

class Transaction(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    transaction_id: str = Field(min_length=1, max_length=100)
    sender: str = Field(min_length=1, max_length=100)
    recipient: str = Field(min_length=1, max_length=100)
    amount: float = Field(gt=0, le=1e12)
    time: float = Field(ge=0, le=1e12, description="Hours from simulation start")
    type: Literal["PAYMENT", "TRANSFER", "CASH_OUT", "CASH_IN", "DEBIT"]
    old_balance: float = Field(ge=0, le=1e15)
    @field_validator("sender", "recipient", "transaction_id")
    @classmethod
    def clean(cls, v):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,99}",v.strip()):
            raise ValueError("Identifiers must start with an alphanumeric character and contain only letters, digits, period, underscore, hyphen or colon")
        return v.strip()

class Batch(BaseModel):
    transactions: list[Transaction] = Field(min_length=1, max_length=500)

class CaseCreate(BaseModel):
    transaction_id: str
    notes: str = Field(default="", max_length=2000)

class CaseUpdate(BaseModel):
    status: Literal["pending", "reviewed", "dismissed", "confirmed"]
    notes: str = Field(default="", max_length=2000)

class SimulateRequest(BaseModel):
    scenario: Literal["normal","subscription","large","micro","depletion","shift","network","unknown"] = "normal"
    count: int = Field(default=12, ge=1, le=100)
    seed: int = Field(default=42, ge=0, le=2**32-1)
