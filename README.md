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
│   ├── extractor.py   # prompt + chamada ao Groq + validação (`ExtracaoError`)
│   └── main.py        # CLI: lê um arquivo .txt e imprime o JSON
├── samples/           # textos de teste (casos normais e difíceis)
│   ├── curriculo_1.txt
│   ├── curriculo_2.txt
│   ├── curriculo_3.txt
│   ├── curriculo_4.txt
│   └── curriculo_5.txt
├── listar_modelos.py  # lista os modelos disponíveis no Groq
├── .env.example
├── .gitignore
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

Em caso de erro, a mensagem vai para `stderr` e o programa termina com código 1. Isso acontece
quando o arquivo não existe ou quando a resposta do modelo não segue o schema:

```
Erro: arquivo não encontrado: samples/nao_existe.txt
Erro: Resposta fora do schema (4 erro(s)). Resposta do modelo: {"nome": null, ...}
```

Para rodar todos os exemplos em sequência (o `sleep` evita estourar o limite por minuto):

```bash
for f in samples/curriculo_*.txt; do
  echo "=== $f ==="
  python -m src.main "$f"
  sleep 3
done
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
4. A resposta é validada com `Candidato.model_validate_json()`. Se a validação falhar, o
   `ValidationError` é convertido em `ExtracaoError`, que o `main.py` captura e mostra como
   mensagem curta.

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

## Casos de teste

Os textos em `samples/` são fictícios e cobrem situações diferentes. Resultado observado com o
modelo padrão:

| Arquivo            | Situação                       | Resultado                                                                 |
|--------------------|--------------------------------|---------------------------------------------------------------------------|
| `curriculo_1.txt`  | Caso normal (estágio)          | Extração correta                                                          |
| `curriculo_2.txt`  | Sem e-mail                     | `email: null` (não confundiu o telefone com e-mail), `pleno`              |
| `curriculo_3.txt`  | Texto em inglês                | `senior`, com o resumo em português, como o prompt pede                   |
| `curriculo_4.txt`  | Texto bagunçado e ambíguo      | `junior`, nome normalizado; incluiu Python (bootcamp inacabado) e Git ("mais ou menos") na stack |
| `curriculo_5.txt`  | Não é currículo (uma receita)  | Modelo devolveu `null` em todos os campos; a validação falhou e o programa mostrou `ExtracaoError` |

No caso 5 o modelo não inventou dados, seguindo a regra "use `null` para campos ausentes". O erro
vem do conflito entre o prompt (permite `null`) e o schema (`nome`, `senioridade`, `stack` e
`resumo` não aceitam `null`).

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

Rodando os 5 currículos de `samples/` em sequência (com `sleep 3` entre eles), o dashboard marcou
2,9K tokens contabilizados no minuto (36% do limite), o que confirma a estimativa acima. Além
disso, apareceram 256 tokens de entrada em cache, que o próprio dashboard indica que não contam
para o limite. O cache acontece porque o início da requisição (o *system prompt*) é igual em todas
as chamadas, por isso o conteúdo fixo vem primeiro e o currículo, que varia, vem por último.

![Dashboard do Groq após rodar os 5 currículos: 2,9K tokens processados no minuto (36% do limite de 8K) e 256 tokens de entrada em cache](docs/img/consumo-5-curriculos.png)

## Limitações conhecidas

- Se a resposta do modelo violar o schema (por exemplo, `resumo` acima de 300 caracteres,
  `senioridade` inválida ou campos obrigatórios `null`), a extração falha com `ExtracaoError`
  e o programa termina com código 1. Ainda não há nova tentativa automática.
- Textos que não são currículos fazem o modelo devolver `null`, e a extração falha com
  `ExtracaoError`. O programa não distingue "texto que não é currículo" de "erro de formato".
- O campo `email` é apenas `str`: um e-mail malformado (por exemplo, com acento) é aceito.
- Nos testes feitos, o modelo copiou os dados como estavam no texto, sem corrigir erros do currículo
  (por exemplo, um e-mail com acento).
- `nome` e `senioridade` são obrigatórios, mesmo que o currículo não os informe.
- A stack pode incluir tecnologias que a pessoa conhece só superficialmente (caso 4).
- Ainda não há tratamento de erros de rate limit (HTTP 429).
- `reasoning_effort` é sempre enviado na chamada. Modelos sem raciocínio (por exemplo, os Llama) podem
  rejeitar esse parâmetro se forem configurados em `LLM_MODEL`.
- Ainda não há testes automatizados.