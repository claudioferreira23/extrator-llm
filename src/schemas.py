from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator

# E-mail simples, só ASCII (rejeita acentos antes do @)
EMAIL_REGEX = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"

# Partículas que ficam em minúsculas no meio do nome
PARTICULAS = {"da", "de", "do", "das", "dos", "e", "di", "du", "van", "von", "der", "den"}


def normalizar_nome(nome: str) -> str:
    """Corrige a capitalização só quando ela é irregular (palavra toda em
    maiúsculas ou nome todo em minúsculas). Nomes já corretos não são alterados."""
    palavras = nome.split()
    irregular = nome.islower() or any(len(p) > 1 and p.isupper() for p in palavras)
    if not irregular:
        return nome
    return " ".join(
        p.lower() if i > 0 and p.lower() in PARTICULAS else p.title()
        for i, p in enumerate(palavras)
    )


class Candidato(BaseModel):
    nome: str
    email: str | None = Field(default=None, pattern=EMAIL_REGEX)
    senioridade: Literal["estagio", "junior", "pleno", "senior"]
    stack: list[str] = Field(default_factory=list)
    resumo: str = Field(max_length=300)

    @field_validator("nome")
    @classmethod
    def _padronizar_nome(cls, v: str) -> str:
        return normalizar_nome(v)


class Extracao(BaseModel):
    """Resposta completa do modelo: diz se o texto é um currículo e, se for, os dados."""

    eh_curriculo: bool
    candidato: Candidato | None = None

    @model_validator(mode="after")
    def _candidato_obrigatorio(self):
        if self.eh_curriculo and self.candidato is None:
            raise ValueError("candidato é obrigatório quando eh_curriculo é true")
        return self