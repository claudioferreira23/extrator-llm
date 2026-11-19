# extrator-llm

Extrai dados estruturados de currículos em texto livre usando um LLM (via [Groq](https://groq.com)).
O texto vai para o modelo, que responde em JSON. A resposta é validada com Pydantic, confrontada
com o texto original (no caso do e-mail) e vira um objeto `Candidato`. Se a resposta tiver
problemas, o modelo recebe os erros e tenta de novo, até 3 vezes.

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
│   ├── schemas.py     # modelos Pydantic `Candidato` e `Extracao`, e `normalizar_nome()`
│   ├── extractor.py   # prompt, chamada ao Groq, validação e retry
│   └── main.py        # CLI: lê um arquivo .txt e imprime o JSON
├── samples/           # textos de teste (casos normais e difíceis)
│   ├── curriculo_1.txt
│   ├── curriculo_2.txt
│   ├── curriculo_3.txt
│   ├── curriculo_4.txt
│   ├── curriculo_5.txt
│   └── curriculo_6.txt
├── docs/
│   └── img/           # capturas do dashboard usadas neste README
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

O JSON vai para `stdout`. Avisos de nova tentativa e mensagens de erro vão para `stderr`, e em caso
de erro o programa termina com código 1:

```
Erro: arquivo não encontrado: samples/nao_existe.txt
Erro: O texto não parece ser um currículo.
Erro: Resposta com problemas após 3 tentativas. Último problema: ...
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
2. `extrair_candidato()` monta o *system prompt* com o JSON Schema de `Extracao`
   (`Extracao.model_json_schema()`).
3. Chama o modelo com:
   - `temperature=0`, para respostas consistentes;
   - `reasoning_effort` (padrão `low`, configurável por `LLM_REASONING_EFFORT`), para reduzir os
     tokens gastos com raciocínio;
   - `response_format={"type": "json_object"}`, para garantir um JSON válido.
4. A resposta é validada com `Extracao.model_validate_json()`:
   - se `eh_curriculo` for `false`, levanta `NaoEhCurriculoError` (sem nova tentativa);
   - se o schema for violado, ou se o e-mail extraído não aparecer exatamente no texto original,
     os problemas são devolvidos ao modelo, que tem até 3 tentativas para corrigir;
   - esgotadas as tentativas, levanta `ExtracaoError`.
5. Na validação de `Candidato`, o nome passa por `normalizar_nome()`, que corrige a capitalização
   quando ela é claramente irregular (ver abaixo).
6. O `main.py` captura `ExtracaoError` (e `NaoEhCurriculoError`, que herda dela) e mostra uma
   mensagem curta.

A mensagem de nova tentativa pede para corrigir apenas os campos com problema e para usar `null`
em campos opcionais cujo valor original seja inválido, em vez de "consertar" o valor.

### Schemas

`Candidato`:

| Campo         | Tipo                                            | Observação                                            |
|---------------|-------------------------------------------------|-------------------------------------------------------|
| `nome`        | `str`                                           | obrigatório; capitalização corrigida se vier toda em maiúsculas ou minúsculas |
| `email`       | `str \| None`                                   | `null` se não aparecer; precisa casar com um padrão ASCII de e-mail |
| `senioridade` | `"estagio" \| "junior" \| "pleno" \| "senior"`  | obrigatório                                           |
| `stack`       | `list[str]`                                     | padrão: lista vazia                                   |
| `resumo`      | `str`                                           | até 300 caracteres                                    |

`Extracao` (o que o modelo realmente devolve):

| Campo          | Tipo                  | Observação                                                       |
|----------------|-----------------------|------------------------------------------------------------------|
| `eh_curriculo` | `bool`                | `false` quando o texto não é um currículo                        |
| `candidato`    | `Candidato \| None`   | obrigatório quando `eh_curriculo` é `true`; `null` caso contrário |

`normalizar_nome()` só age quando alguma palavra (com mais de uma letra) está toda em maiúsculas
ou quando o nome inteiro está em minúsculas. Nesse caso aplica capitalização de nome próprio e
mantém partículas como `da`, `de`, `dos` e `van` em minúsculas. Nomes já corretos não são alterados.
Exemplos: `RODRIGO ALMEIDA lima` vira `Rodrigo Almeida Lima`, `ANA DA SILVA` vira `Ana da Silva`,
e `van der Berg` permanece igual.

### Regras do prompt

- Se o texto não for um currículo, responder com `eh_curriculo=false` e `candidato=null`.
- Usar `null` apenas para campos opcionais ausentes (como `email`).
- Copiar o e-mail exatamente como está no texto, sem corrigir nem alterar.
- Em `stack`, usar os nomes usuais das tecnologias (por exemplo: JavaScript, HTML, Power BI).
- Não inventar informações nem atribuir ao candidato cargos ou experiências que não aparecem no texto.
- `senioridade` deve ser `estagio`, `junior`, `pleno` ou `senior`.
- `resumo` deve ter no máximo 300 caracteres, em português.

## Casos de teste

Os textos em `samples/` são fictícios e cobrem situações diferentes. Resultado observado com o
modelo padrão:

| Arquivo            | Situação                          | Resultado                                                                 |
|--------------------|-----------------------------------|---------------------------------------------------------------------------|
| `curriculo_1.txt`  | Caso normal (estágio)             | Extração correta                                                          |
| `curriculo_2.txt`  | Sem e-mail                        | `email: null` (não confundiu o telefone com e-mail), `pleno`              |
| `curriculo_3.txt`  | Texto em inglês                   | `senior`, com o resumo em português, como o prompt pede                   |
| `curriculo_4.txt`  | Texto bagunçado e ambíguo         | Ver abaixo                                                                |
| `curriculo_5.txt`  | Não é currículo (uma receita)     | `eh_curriculo=false`; o programa mostra "O texto não parece ser um currículo." |
| `curriculo_6.txt`  | E-mail com acento (`joão@...`)    | Ver abaixo                                                                |

**Caso 4.** O texto é bagunçado (nome com capitalização irregular, abreviações, "jr ou estagio").
O modelo escolheu `junior`, preservou o e-mail e devolveu a stack padronizada (`HTML`, `CSS`,
`JavaScript`, `Git`, `SQL`, `Excel`, `Power BI`, `Python`), incluindo Python (bootcamp inacabado) e
Git ("mais ou menos"). Pontos observados:

- Quando o prompt mandava copiar "nome e e-mail exatamente", o modelo passou a copiar também a
  grafia crua da stack (`html`, `js`, `power bi`). Restringir a regra ao e-mail e pedir "nomes
  usuais das tecnologias" corrigiu isso.
- O modelo devolve o nome como está no texto (`RODRIGO ALMEIDA lima`), e `normalizar_nome()`
  corrige a capitalização em código, resultando em `Rodrigo Almeida Lima`.
- Com `low`, o `resumo` descreve a pessoa como "Desenvolvedor", embora o texto fale de 5 anos como
  analista financeiro. Com `LLM_REASONING_EFFORT=medium`, o resumo saiu fiel ("Profissional com 5 anos 
  de experiência em análise financeira..."), a um custo maior de tokens (ver abaixo).

**Caso 5.** Na primeira versão (sem o campo `eh_curriculo`), o modelo devolvia `null` em todos os
campos obrigatórios e a validação falhava com uma mensagem confusa, sem inventar dados. Com
`eh_curriculo`, "não é currículo" passou a ser uma resposta válida, e esse caso não gera nova
tentativa.

**Caso 6.** O padrão de e-mail rejeita o acento, então a tentativa 1 falha na validação e o
modelo recebe o erro. Na primeira versão do retry (pedindo só "corrija"), o modelo removeu o
acento (`joao.prado@email.com`): passou na validação, mas devolveu um e-mail que não existe no
currículo. Com a regra "copie exatamente", a checagem do e-mail contra o texto original e a
mensagem de retry restrita (corrigir só o campo com problema e usar `null` se o valor do texto for
inválido), o resultado passou a ser `email: null`, com o restante dos dados intactos. A validação
garante o formato, não a fidelidade ao texto, por isso a checagem contra o original existe.

## Escolha do modelo e do esforço de raciocínio

Os modelos `gpt-oss` gastam tokens "raciocinando" antes de responder, e esses tokens contam no
limite do plano gratuito (8K tokens/min e 30 requisições/min no `gpt-oss-120b`). Medições com o
mesmo currículo de exemplo (`samples/curriculo_1.txt`), lidas no dashboard do Groq, com a primeira
versão do prompt. Os limites são os exibidos no plano gratuito na data dos testes e podem mudar:

| Modelo         | `reasoning_effort` | Entrada | Saída  | Total  | % do limite/min |
|----------------|--------------------|---------|--------|--------|-----------------|
| gpt-oss-120b   | padrão             | 400     | ~1.000 | ~1,4K  | 18%             |
| gpt-oss-20b    | padrão             | 400     | 877    | ~1,3K  | 16%             |
| gpt-oss-20b    | `low`              | 400     | 141    | 541    | 7%              |
| gpt-oss-120b   | `low`              | 400     | 145    | 545    | 7%              |

Conclusões (a partir de uma única amostra simples, sem medir latência):

- O `reasoning_effort="low"` reduz a saída em cerca de 85% e manteve a extração correta.
- Com `low`, o consumo do 120b e do 20b é praticamente o mesmo, por isso o padrão é o modelo maior.

Rodando os 5 primeiros currículos em sequência (com `sleep 3` entre eles), o dashboard marcou
2,9K tokens contabilizados no minuto (36% do limite). Além disso, apareceram 256 tokens de entrada
em cache, que o próprio dashboard indica que não contam para o limite. O cache acontece quando o
início da requisição (o *system prompt*) se repete, por isso o conteúdo fixo vem primeiro e o
currículo, que varia, vem por último. Ele não é garantido: em outras medições, sem chamadas
seguidas, o cache ficou em zero.

![Dashboard do Groq após rodar os 5 primeiros currículos (versão inicial do prompt): 2,9K tokens processados no minuto (36% do limite de 8K) e 256 tokens de entrada em cache](docs/img/consumo-5-curriculos.png)

**Efeito do schema novo e do retry.** Com o `Extracao` (schema aninhado) e as regras extras, a
entrada subiu de ~400 para ~600 a 700 tokens por chamada, e o total ficou entre ~750 e ~890 por
chamada quando não há cache. Isso reduz o teto prático para cerca de 9 a 11 chamadas por minuto
(estimativa a partir do dashboard). Um currículo que precisa de uma nova tentativa gastou cerca de
1,5K a 1,6K tokens (19% a 20% do limite do minuto), ou seja, um retry custa aproximadamente uma
chamada extra.

**Esforço `medium`.** Rodando o caso 4 com `LLM_REASONING_EFFORT=medium`, a chamada consumiu 983
tokens de saída e 704 de entrada (1,7K no total, 21% do limite do minuto), cerca do dobro do total
com `low`. Com esse consumo, rodar os 6 exemplos em sequência pode passar do limite de 8K tokens
por minuto, e por isso o padrão continua `low`. Foi uma única execução, então o resultado indica
melhora nesse caso, não uma garantia.

## Limitações conhecidas

- Se a resposta violar o schema ou o e-mail não bater com o texto, há até 3 tentativas. Esgotadas,
  a extração falha com `ExtracaoError` e o programa termina com código 1. Cada nova tentativa
  consome tokens extras do limite por minuto.
- A fidelidade ao texto só é verificada para o e-mail. Nome, stack e resumo são validados apenas
  pelo tipo (e pelo tamanho, no caso do resumo).
- O `resumo` é texto livre: com `low`, pode atribuir um cargo impreciso ou conter falhas de
  espaçamento (caso 4), e nada na validação detecta isso. O `medium` melhorou esse caso, a um custo
  maior de tokens.
- A normalização do nome é uma heurística: só age em palavras todas em maiúsculas ou em nomes
  inteiros em minúsculas, e pode errar em casos como `MCDONALD` (vira `Mcdonald`).
- O padrão de e-mail é simples e só aceita caracteres ASCII, então rejeita e-mails válidos com
  caracteres internacionais no endereço.
- Textos que não são currículos retornam `NaoEhCurriculoError`; a decisão vem do próprio modelo e
  pode errar em textos ambíguos.
- `nome` e `senioridade` são obrigatórios quando o texto é um currículo, mesmo que ele não os informe.
- A stack pode incluir tecnologias que a pessoa conhece só superficialmente (caso 4).
- Ainda não há tratamento de erros de rate limit (HTTP 429).
- `reasoning_effort` é sempre enviado na chamada. Modelos sem raciocínio (por exemplo, os Llama) podem
  rejeitar esse parâmetro se forem configurados em `LLM_MODEL`.
- Ainda não há testes automatizados.