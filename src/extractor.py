import json
from groq import Groq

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
    return Candidato.model_validate_json(conteudo)  # valida tipos e campos