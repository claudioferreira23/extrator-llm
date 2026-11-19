# extrator-llm

Extrai dados estruturados de currículos em texto livre usando um LLM (via [Groq](https://groq.com)).
O texto vai para o modelo, que responde em JSON. A resposta é validada com Pydantic e vira um
objeto `Candidato`.

## Stack

- Python 3.12
- [Groq SDK](https://github.com/groq/groq-python): cliente da API de LLM
- [Pydantic 2](https://docs.pydantic.dev): schema e validação da saída
- python-dotenv: carrega as variáveis do `.env`

Modelo padrão: `openai/gpt-oss-120b`, com `reasoning_effort="low"`.

## Estrutura

```
extrator-llm/
├── src/
│   ├── config.py      # carrega GROQ_API_KEY, LLM_MODEL e LLM_REASONING_EFFORT do .env
│   ├── schemas.py     # modelo Pydantic `Candidato`
│   ├── extractor.py   # prompt + chamada ao Groq + validação
│   └── main.py        # CLI: lê um arquivo .txt e imprime o JSON
├── samples/
│   └── curriculo_1.txt
├── listar_modelos.py  # lista os modelos disponíveis no Groq
├── .env.example
└── requirements.txt
```

## Instalação

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edite o `.env` e preencha apenas `GROQ_API_KEY` (crie uma chave gratuita em
[console.groq.com](https://console.groq.com), em *API Keys*). As demais variáveis já vêm com
valores padrão e são opcionais:

| Variável               | Obrigatória | Descrição                                                        |
|------------------------|-------------|------------------------------------------------------------------|
| `GROQ_API_KEY`         | sim         | Chave da API do Groq                                             |
| `LLM_MODEL`            | não         | Modelo a usar (padrão: `openai/gpt-oss-120b`)                    |
| `LLM_REASONING_EFFORT` | não         | Esforço de raciocínio: `low`, `medium` ou `high` (padrão: `low`) |

Variáveis definidas no terminal têm prioridade sobre o `.env`. Por exemplo,
`LLM_MODEL=openai/gpt-oss-20b python -m src.main samples/curriculo_1.txt` usa o 20b só nessa execução.

A lista de modelos do Groq muda com o tempo. Para ver os disponíveis para a sua chave, rode
`python listar_modelos.py` na raiz do projeto.

## Uso

```bash
python -m src.main samples/curriculo_1.txt
```

Exemplo de saída:

```json
{
  "nome": "João Silva",
  "email": "joao.silva@email.com",
  "senioridade": "estagio",
  "stack": ["Python", "FastAPI", "PostgreSQL", "Docker", "Git"],
  "resumo": "Estudante de Engenharia de Software, 6º período, com 6 meses de estágio em backend usando Python e FastAPI. Conhece PostgreSQL, Docker e Git. Busca vaga de estágio em desenvolvimento."
}
```

## Como funciona

1. `main.py` lê o arquivo passado como argumento.
2. `extrair_candidato()` monta o *system prompt* com o JSON Schema de `Candidato`
   (`Candidato.model_json_schema()`).
3. Chama o modelo com:
   - `temperature=0`, para respostas consistentes;
   - `reasoning_effort` (padrão `low`, configurável por `LLM_REASONING_EFFORT`), para reduzir os
     tokens gastos com raciocínio;
   - `response_format={"type": "json_object"}`, para garantir um JSON válido.
4. A resposta é validada com `Candidato.model_validate_json()`.

### Schema `Candidato`

| Campo         | Tipo                                            | Observação             |
|---------------|-------------------------------------------------|------------------------|
| `nome`        | `str`                                           | obrigatório            |
| `email`       | `str \| None`                                   | `null` se não aparecer |
| `senioridade` | `"estagio" \| "junior" \| "pleno" \| "senior"`  | obrigatório            |
| `stack`       | `list[str]`                                     | padrão: lista vazia    |
| `resumo`      | `str`                                           | até 300 caracteres     |

### Regras do prompt

- Responder somente com JSON que siga o schema.
- Usar `null` para campos ausentes e não inventar informações.
- `senioridade` deve ser `estagio`, `junior`, `pleno` ou `senior`.
- `resumo` deve ter no máximo 300 caracteres, em português.

## Escolha do modelo e do esforço de raciocínio

Os modelos `gpt-oss` gastam tokens "raciocinando" antes de responder, e esses tokens contam no
limite do plano gratuito (8K tokens/min e 30 requisições/min no `gpt-oss-120b`). Medições com o
mesmo currículo de exemplo (`samples/curriculo_1.txt`), lidas no dashboard do Groq. Os limites são
os exibidos no plano gratuito na data dos testes e podem mudar:

| Modelo         | `reasoning_effort` | Entrada | Saída  | Total  | % do limite/min |
|----------------|--------------------|---------|--------|--------|-----------------|
| gpt-oss-120b   | padrão             | 400     | ~1.000 | ~1,4K  | 18%             |
| gpt-oss-20b    | padrão             | 400     | 877    | ~1,3K  | 16%             |
| gpt-oss-20b    | `low`              | 400     | 141    | 541    | 7%              |
| gpt-oss-120b   | `low`              | 400     | 145    | 545    | 7%              |

Conclusões (a partir de uma única amostra simples, sem medir latência):

- O `reasoning_effort="low"` reduz a saída em cerca de 85% e manteve a extração correta.
- Com `low`, o consumo do 120b e do 20b é praticamente o mesmo, por isso o padrão é o modelo maior.
- Com esse consumo, o limite de tokens permite cerca de 14 chamadas por minuto.

## Limitações conhecidas

- Se a resposta do modelo violar o schema (por exemplo, `resumo` acima de 300 caracteres ou
  `senioridade` inválida), a validação lança `ValidationError` e a execução termina. Ainda não há
  nova tentativa automática.
- O campo `email` é apenas `str`: um e-mail malformado (por exemplo, com acento) é aceito.
- Nos testes feitos, o modelo copiou os dados como estavam no texto, sem corrigir erros do currículo
  (por exemplo, um e-mail com acento).
- `nome` e `senioridade` são obrigatórios, mesmo que o currículo não os informe.
- Ainda não há tratamento de erros de rate limit (HTTP 429).
- `reasoning_effort` é sempre enviado na chamada. Modelos sem raciocínio (por exemplo, os Llama) podem
  rejeitar esse parâmetro se forem configurados em `LLM_MODEL`.
- Ainda não há testes automatizados.