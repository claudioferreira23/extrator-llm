from typing import Literal
from pydantic import BaseModel, Field


class Candidato(BaseModel):
    nome: str
    email: str | None = None
    senioridade: Literal["estagio", "junior", "pleno", "senior"]
    stack: list[str] = Field(default_factory=list)
    resumo: str = Field(max_length=300)