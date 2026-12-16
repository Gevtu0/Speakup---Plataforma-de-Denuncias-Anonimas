from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator
import re

Category = Literal["harassment", "discrimination", "fraud", "safety", "ethics", "other"]
Status = Literal["received", "reviewing", "resolved", "closed"]
CATEGORIES = {
    "harassment": "Assédio ou abuso",
    "discrimination": "Discriminação",
    "fraud": "Fraude ou irregularidade",
    "safety": "Segurança e condições de trabalho",
    "ethics": "Conduta ética",
    "other": "Outro assunto",
}
STATUSES = {"received": "Recebida", "reviewing": "Em análise", "resolved": "Concluída", "closed": "Encerrada"}
TRANSITIONS = {"received": {"reviewing", "closed"}, "reviewing": {"resolved", "closed"}, "resolved": {"reviewing"}, "closed": {"reviewing"}}


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


class AccountInput(StrictModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def user_name(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9_.-]{3,32}", value):
            raise ValueError("Nome de usuário inválido")
        return value


class RegisterInput(AccountInput):
    password: str = Field(min_length=12, max_length=128)


class ReportInput(StrictModel):
    category: Category
    description: str = Field(min_length=20, max_length=5000)
    linked: bool = False

    @field_validator("description")
    @classmethod
    def nonempty(cls, value):
        value = value.strip()
        if len(value) < 20:
            raise ValueError("Descrição muito curta")
        return value


class TrackingInput(StrictModel):
    code: str = Field(min_length=36, max_length=60)

    @field_validator("code")
    @classmethod
    def valid_code(cls, value):
        value = value.strip()
        if not re.fullmatch(r"SPK-[A-Za-z0-9_-]{32}", value):
            raise ValueError("Código inválido")
        return value


class UpdateInput(StrictModel):
    status: Status
    public_note: str = Field(min_length=4, max_length=800)
    internal_note: str = Field(default="", max_length=1500)
    version: int = Field(ge=1)

    @field_validator("public_note")
    @classmethod
    def note_nonempty(cls, value):
        value = value.strip()
        if len(value) < 4:
            raise ValueError("Informe um resumo público")
        return value

    @field_validator("internal_note")
    @classmethod
    def trim_internal(cls, value):
        return value.strip()
