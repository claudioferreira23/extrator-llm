# extrator-llm

Extrai dados estruturados de currículos em texto livre usando um LLM (via [Groq](https://groq.com)).
O texto vai para o modelo, que responde em JSON. A resposta é validada com Pydantic e vira um
objeto `Candidato`.

## Stack

- Python 3.12
- [Groq SDK](https://github.com/groq/groq-python): cliente da API de LLM
- [Pydantic 2](https://docs.pydantic.dev): schema e validação da saída
- python-dotenv: carrega as variáveis do `.env`

Modelo padrão: `openai/gpt-oss-20b`.

## Estrutura

```
extrator-llm/
├── src/
│   ├── config.py      # carrega GROQ_API_KEY e LLM_MODEL do .env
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

Preencha o `.env`:

| Variável       | Obrigatória | Descrição                                          |
|----------------|-------------|----------------------------------------------------|
| `GROQ_API_KEY` | sim         | Chave da API do Groq                               |
| `LLM_MODEL`    | não         | Modelo a usar (padrão: `openai/gpt-oss-20b`)       |

Para ver os modelos disponíveis para a sua chave, rode `python listar_modelos.py` na raiz do projeto.

## Uso

```bash
python -m src.main samples/curriculo_1.txt
```

Exemplo de saída:

```json
{
  "nome": "João Silva",
  "email": "joão.silva@email.com",
  "senioridade": "estagio",
  "stack": ["Python", "FastAPI", "PostgreSQL", "Docker", "Git"],
  "resumo": "Estudante de Engenharia de Software com estágio em backend Python/FastAPI, buscando vaga de estágio."
}
```

## Como funciona

1. `main.py` lê o arquivo passado como argumento.
2. `extrair_candidato()` monta o *system prompt* com o JSON Schema de `Candidato`
   (`Candidato.model_json_schema()`).
3. Chama o modelo com `temperature=0`, para respostas consistentes, e
   `response_format={"type": "json_object"}`, para garantir um JSON válido.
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

## Limitações conhecidas

- Se a resposta do modelo violar o schema (por exemplo, `resumo` acima de 300 caracteres ou
  `senioridade` inválida), a validação lança `ValidationError` e a execução termina. Ainda não há
  nova tentativa automática.
- `nome` e `senioridade` são obrigatórios, mesmo que o currículo não os informe.
- Ainda não há testes automatizados.
