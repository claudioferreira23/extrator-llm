import json
import logging

from groq import Groq
from pydantic import ValidationError

from .config import GROQ_API_KEY, MODEL, REASONING_EFFORT
from .schemas import Candidato, Extracao

logger = logging.getLogger(__name__)

client = Groq(api_key=GROQ_API_KEY)

MAX_TENTATIVAS = 3

SYSTEM_PROMPT = """Você extrai dados de currículos.
Responda SOMENTE com um objeto JSON que siga exatamente este schema:
{schema}

Regras:
- Se o texto NÃO for um currículo, responda com eh_curriculo=false e candidato=null.
- Se for um currículo, use eh_curriculo=true e preencha candidato.
- Em candidato, use null apenas para campos opcionais que não aparecem no texto (como email).
- Copie o e-mail exatamente como está no texto, sem corrigir nem alterar.
- Em stack, use os nomes usuais das tecnologias (por exemplo: JavaScript, HTML, Power BI).
- Não invente informações nem atribua ao candidato cargos ou experiências que não aparecem no texto.
- 'senioridade' deve ser: estagio, junior, pleno ou senior.
- 'resumo' deve ter no máximo 300 caracteres, em português."""


class ExtracaoError(Exception):
    """A resposta do modelo não pôde ser convertida em Candidato."""


class NaoEhCurriculoError(ExtracaoError):
    """O texto enviado não é um currículo."""


def _descrever_erros(erro: ValidationError) -> str:
    linhas = []
    for e in erro.errors(include_url=False, include_context=False, include_input=False):
        campo = ".".join(str(p) for p in e["loc"]) or "(resposta)"
        linhas.append(f"- {campo}: {e['msg']}")
    return "\n".join(linhas)


def _normalizar(s: str) -> str:
    return " ".join(s.lower().split())


def _checar_ancoragem(candidato: Candidato, texto: str) -> str:
    """Confere se o e-mail extraído realmente aparece no texto original."""
    t = _normalizar(texto)
    if candidato.email and candidato.email.lower() not in t:
        return (
            "- email: não aparece exatamente no texto; "
            "se o e-mail do texto for inválido, use null"
        )
    return ""


def extrair_candidato(texto: str) -> Candidato:
    schema = json.dumps(Extracao.model_json_schema(), ensure_ascii=False)

    mensagens = [
        {"role": "system", "content": SYSTEM_PROMPT.format(schema=schema)},
        {"role": "user", "content": texto},
    ]
    problemas = ""

    for tentativa in range(1, MAX_TENTATIVAS + 1):
        resposta = client.chat.completions.create(
            model=MODEL,
            temperature=0,                            # respostas consistentes
            reasoning_effort=REASONING_EFFORT,        # configurável via .env
            response_format={"type": "json_object"},  # força JSON válido
            messages=mensagens,
        )
        conteudo = resposta.choices[0].message.content

        try:
            extracao = Extracao.model_validate_json(conteudo)
        except ValidationError as e:
            problemas = _descrever_erros(e)
        else:
            if not extracao.eh_curriculo:
                raise NaoEhCurriculoError("O texto não parece ser um currículo.")
            problemas = _checar_ancoragem(extracao.candidato, texto)
            if not problemas:
                return extracao.candidato

        logger.warning(
            "Tentativa %d/%d: resposta com problemas:\n%s",
            tentativa, MAX_TENTATIVAS, problemas,
        )
        # Devolve a resposta e os problemas para o modelo se corrigir
        mensagens.append({"role": "assistant", "content": conteudo})
        mensagens.append({
            "role": "user",
            "content": (
                f"Sua resposta tem problemas:\n{problemas}\n"
                "Corrija SOMENTE os campos listados, sem alterar nenhum outro campo. "
                "Se o valor original do texto for inválido para um campo opcional, "
                "use null nesse campo em vez de tentar consertar o valor. "
                "Responda SOMENTE com o JSON."
            ),
        })

    raise ExtracaoError(
        f"Resposta com problemas após {MAX_TENTATIVAS} tentativas. Último problema:\n{problemas}"
    )