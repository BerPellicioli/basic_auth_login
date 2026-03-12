from datetime import datetime
from sqlmodel import JSON, Column, SQLModel, Field
from typing import Optional

class ApplicationLog(SQLModel, table=True):
    __tablename__ = "application_log"

    id: Optional[int] = Field(default=None, primary_key=True)

    timestamp: datetime = Field(nullable=False)
    level: str = Field(nullable=False)
    message: str = Field(nullable=False)
    summary: str = Field(nullable=False)
    execution_time: float = Field(nullable=False)
    user_uuid: Optional[str]
    status_code: Optional[int]
    log_function: str
    file: str
    line: int
    error_type: Optional[str]
    error_message: Optional[str]
    stack_trace: Optional[str]

    extra: Optional[dict] = Field(default_factory=dict, sa_column=Column(JSON))
