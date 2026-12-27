from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

Milliseconds = Annotated[float, Field(ge=0, le=86_400_000, strict=True)]
Label = Literal["human", "bot"]


class TypingSample(BaseModel):
    ht: list[Milliseconds] = Field(
        min_length=2, max_length=10000,
        description="Длительности нажатий, мс", examples=[[85, 120, 95, 102, 74]]
    )
    ft: list[Milliseconds] = Field(
        min_length=1, max_length=9999,
        description="Интервалы между нажатиями, мс", examples=[[170, 210, 135, 310]]
    )

    @model_validator(mode="after")
    def check_length(self):
        if len(self.ft) != len(self.ht) - 1:
            raise ValueError("Для N нажатий нужен N - 1 интервал")
        return self


class Prediction(BaseModel):
    id: int
    created_at: datetime
    probability: float
    label: Label


class Info(BaseModel):
    description: str
    model: str
    threshold: float


class Health(BaseModel):
    status: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
