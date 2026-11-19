import json
from groq import Groq
from pydantic import ValidationError

from .config import GROQ_API_KEY, MODEL, REASONING_EFFORT
from .schemas import Candidato

client = Groq(api_key=GROQ_API_KEY)

SYSTEM_PROMPT = """Você extrai dados de currículos.
Responda SOMENTE com um objeto JSON que siga exatamente este schema:
{schema}

Regras:
- Use null para campos que não aparecem no texto.
- Não invente informações.
- 'senioridade' deve ser: estagio, junior, pleno ou senior.
- 'resumo' deve ter no máximo 300 caracteres, em português."""


class ExtracaoError(Exception):
    """A resposta do modelo não pôde ser convertida em Candidato."""


def extrair_candidato(texto: str) -> Candidato:
    schema = json.dumps(Candidato.model_json_schema(), ensure_ascii=False)

    resposta = client.chat.completions.create(
        model=MODEL,
        temperature=0,                            # respostas consistentes
        reasoning_effort=REASONING_EFFORT,        # configurável via .env
        response_format={"type": "json_object"},  # força JSON válido
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT.format(schema=schema)},
            {"role": "user", "content": texto},
        ],
    )

    conteudo = resposta.choices[0].message.content

    try:
        return Candidato.model_validate_json(conteudo)  # valida tipos e campos
    except ValidationError as e:
        raise ExtracaoError(
            f"Resposta fora do schema ({e.error_count()} erro(s)). "
            f"Resposta do modelo: {conteudo}"
        ) from e