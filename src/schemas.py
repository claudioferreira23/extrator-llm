from typing import Literal
from pydantic import BaseModel, Field, model_validator

# E-mail simples, só ASCII (rejeita acentos antes do @)
EMAIL_REGEX = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"


class Candidato(BaseModel):
    nome: str
    email: str | None = Field(default=None, pattern=EMAIL_REGEX)
    senioridade: Literal["estagio", "junior", "pleno", "senior"]
    stack: list[str] = Field(default_factory=list)
    resumo: str = Field(max_length=300)


class Extracao(BaseModel):
    """Resposta completa do modelo: diz se o texto é um currículo e, se for, os dados."""

    eh_curriculo: bool
    candidato: Candidato | None = None

    @model_validator(mode="after")
    def _candidato_obrigatorio(self):
        if self.eh_curriculo and self.candidato is None:
            raise ValueError("candidato é obrigatório quando eh_curriculo é true")
        return self