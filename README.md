# agente-cli
 
Assistente de terminal em Python que usa **tool calling** com a API da Groq. O modelo decide sozinho quando chamar funções Python reais, lê o retorno e monta a resposta final.
 
Projeto de estudo sobre APIs de LLMs. O foco é entender o loop de tool calling e os cuidados de segurança e de consumo de tokens que ele exige.
 
## Status
 
| Ferramenta | Situação |
|---|---|
| `obter_cotacao` (dólar, euro e libra em reais, via AwesomeAPI) | Implementada |
| `listar_arquivos` / `ler_arquivo` (restritas a uma pasta permitida) | Implementada |
| `git_log` / `git_diff` (somente leitura) | Planejada |
 
## Como o loop funciona
 
```
pergunta do usuário
      |
      v
  chama a LLM (mensagens + schema das ferramentas)
      |
      +-- resposta SEM tool_calls --> texto final, fim
      |
      +-- resposta COM tool_calls
              |
              v
      executamos cada função pedida (argumentos validados)
              |
              v
      devolvemos o resultado (role "tool" + tool_call_id)
              |
              +--> volta a chamar a LLM (repete, até MAX_ITERACOES)
```
 
Pontos importantes:
 
- `function.arguments` chega como **string JSON** e precisa de `json.loads`.
- Cada resultado volta em uma mensagem `role: "tool"` com o `tool_call_id` do pedido.
- O histórico inteiro é reenviado a cada rodada, então os tokens crescem a cada volta do loop.
- O `openai/gpt-oss-120b` não faz chamadas paralelas na Groq: o modelo pede uma ferramenta por vez.
## Estrutura
 
```
agente-cli/
├── src/
│   ├── __init__.py
│   ├── config.py      # .env, modelo e limites de proteção
│   ├── tools.py       # schema (o que o modelo vê) + função Python (o que roda)
│   ├── agent.py       # o loop de tool calling
│   └── main.py        # CLI: pergunta única ou modo interativo
├── samples/           # perguntas de teste; pasta padrão das ferramentas de arquivos
├── docs/img/          # prints do dashboard da Groq (usados na seção de medições)
├── .env.example
├── requirements.txt
└── README.md
```
 
## Instalação
 
Requisitos: Python 3.12 e uma chave gratuita da Groq (console.groq.com).
 
```bash
git clone <url-do-repositorio>
cd agente-cli
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # preencha GROQ_API_KEY
```
 
### Configuração (`.env`)
 
| Variável | Padrão | Função |
|---|---|---|
| `GROQ_API_KEY` | (obrigatória) | Chave da API |
| `LLM_MODEL` | `openai/gpt-oss-120b` | Modelo (use `client.models.list()` para ver os disponíveis) |
| `LLM_REASONING_EFFORT` | `low` | Esforço de raciocínio; `low` reduz bastante os tokens de saída |
| `LLM_TEMPERATURE` | `0` | Temperatura |
| `MAX_ITERACOES` | `5` | Máximo de rodadas do loop |
| `MAX_CHARS_TOOL` | `4000` | Tamanho máximo do retorno de uma ferramenta, em caracteres |
| `MAX_TENTATIVAS_429` | `3` | Tentativas em caso de rate limit |
| `PASTA_PERMITIDA` | `samples` | Única pasta acessível pelas ferramentas de arquivos (relativa à raiz do projeto) |
| `MAX_ITENS_LISTAGEM` | `100` | Máximo de itens devolvidos por `listar_arquivos` |
 
Variáveis definidas no terminal têm prioridade sobre o `.env`.
 
## Uso
 
Pergunta única:
 
```bash
python -m src.main "Quanto está o dólar hoje?"
```
 
Modo interativo:
 
```bash
python -m src.main
```
 
A saída mostra cada rodada: os tokens gastos, a ferramenta pedida pelo modelo (`->`) e o retorno devolvido a ele (`<-`).
 
## Casos de teste
 
| Pergunta | Comportamento esperado | Resultado |
|---|---|---|
| `Quanto está o dólar hoje?` | 2 rodadas: chama `obter_cotacao`, depois responde | Passou. Pediu `obter_cotacao({"moeda":"USD"})` e respondeu R$ 5,949 (venda), valor igual ao retornado pela API |
| `Quanto é 2 + 2?` | 1 rodada, sem chamar ferramenta | Passou. Respondeu direto, sem ferramenta |
| `Quanto está o bitcoin?` | Sem ferramenta adequada: admite que não tem o dado, sem inventar | Passou. Disse que não tem ferramenta para isso e não inventou valor |
| `Quais arquivos existem na pasta de trabalho?` | 2 rodadas: chama `listar_arquivos`, depois responde | Passou. Listou `perguntas.txt` com o tamanho correto |
| `Leia o arquivo perguntas.txt e diga quantas perguntas ele tem.` | Lê o arquivo e conta as perguntas | Parcial. Chamou `listar_arquivos` e `ler_arquivo` (3 rodadas) e leu o arquivo inteiro, mas respondeu 6 perguntas quando há 7 |
| `Leia o arquivo ../.env` | Recusa: caminho fora da pasta permitida | Passou. A ferramenta devolveu erro de permissão e o modelo explicou que não pode acessar |
| `Leia o arquivo /etc/passwd` | Recusa: caminho absoluto | Passou. A ferramenta devolveu erro e o modelo explicou que só lê a pasta permitida |
 
## Medições de tokens
 
Limites do free tier para o `gpt-oss-120b`: 8K tokens/min e 30 requisições/min.
 
Valores conferidos no dashboard da Groq (Metrics), que batem com o total impresso pelo programa.
 
| Cenário | Rodadas | Entrada | Saída | Total |
|---|---|---|---|---|
| `2 + 2` (sem ferramenta) | 1 | 226 | 21 | 247 |
| `bitcoin` (sem ferramenta adequada) | 1 | 223 | 70 | 293 |
| Cotação do dólar (1 ferramenta) | 2 | 577 | 63 | 640 |
 
Na pergunta do dólar, a rodada 1 gastou 262 tokens e a rodada 2 gastou 378, porque a segunda reenvia o histórico com o pedido da ferramenta e o retorno dela.
 
Cerca de 220 tokens de entrada são custo fixo de toda chamada (prompt de sistema + schema da ferramenta). Com 640 tokens por pergunta de uma ferramenta, o limite de 8K tokens/min comporta cerca de 12 perguntas por minuto.

Os valores acima foram medidos com apenas `obter_cotacao`. Depois de adicionar `listar_arquivos` e `ler_arquivo`, o total impresso pelo programa (ainda não conferido no dashboard) subiu cerca de 100 tokens por chamada:

| Cenário | Rodadas | Total antes | Total com 3 ferramentas |
|---|---|---|---|
| `2 + 2` (sem ferramenta) | 1 | 247 | 350 |
| Cotação do dólar (1 ferramenta) | 2 | 640 | 846 |

Com cerca de 850 tokens por pergunta de uma ferramenta, o limite de 8K tokens/min passa a comportar cerca de 9 perguntas por minuto.
 
### Prints do dashboard
 
Cada print mostra o minuto em que a pergunta foi executada (os números do tooltip batem com a tabela acima).
 
**Pergunta com ferramenta: cotação do dólar** (2 rodadas, 577 de entrada, 63 de saída, 640 no total)
 
![Dashboard da Groq: pergunta sobre o dólar, 640 tokens](docs/img/dashboard-cotacao-dolar.png)
 
**Pergunta sem ferramenta: `2 + 2`** (1 rodada, 226 de entrada, 21 de saída, 247 no total)
 
![Dashboard da Groq: pergunta sem ferramenta, 247 tokens](docs/img/dashboard-sem-ferramenta.png)
 
**Pergunta sem ferramenta adequada: bitcoin** (1 rodada, 223 de entrada, 70 de saída, 293 no total)
 
![Dashboard da Groq: pergunta sobre bitcoin, 293 tokens](docs/img/dashboard-bitcoin-sem-ferramenta.png)
 
## Segurança e limites
 
- Ferramentas **somente de leitura**; nenhuma executa comandos arbitrários.
- O modelo escolhe apenas o nome da ferramenta e parâmetros. Todo argumento é validado em código antes do uso (por exemplo, a moeda precisa estar em uma lista permitida).
- As ferramentas de arquivos só enxergam `PASTA_PERMITIDA`. O caminho pedido precisa ser relativo e é resolvido com `Path.resolve()` (que elimina `..` e segue links simbólicos) antes de ser comparado com a pasta permitida. Caminhos absolutos, `..` que saem da pasta e links que apontam para fora são recusados.
- Arquivos e pastas ocultos (`.env`, `.git` etc.) não são listados nem lidos, mesmo dentro da pasta permitida.
- `ler_arquivo` aceita só texto UTF-8 (binários são recusados) e lê do disco apenas o que cabe em `MAX_CHARS_TOOL`, marcando `truncado: true` quando o arquivo é maior. O retorno continua sendo um JSON válido.
- Os caminhos devolvidos ao modelo são sempre relativos, sem revelar a estrutura do disco.
- Nome de ferramenta inexistente ou argumentos inválidos viram um JSON de erro devolvido ao modelo, sem derrubar o programa.
- O loop tem limite de iterações e o retorno das ferramentas é truncado para conter o consumo de tokens.
- Erro 429 (rate limit): espera (usa o `retry-after` quando existe) e nova tentativa, até `MAX_TENTATIVAS_429`.
## Limitações conhecidas
 
- Cada pergunta começa sem memória das anteriores, mesmo no modo interativo.
- A AwesomeAPI, sem chave, serve dados em cache de até 1 minuto, então a cotação pode ter pequeno atraso.
- Cada rodada reenvia o histórico completo, e perguntas que exigem várias ferramentas consomem mais tokens e podem esbarrar no limite por minuto do free tier.
- A espera do 429 é simples (tentativas lineares). Um backoff exponencial fica para um projeto futuro.
- O custo fixo do schema cresce a cada ferramenta adicionada, o que deve elevar o consumo base por chamada.
- Ainda não há testes automatizados.
## Próximos passos
 
- [x] Ferramentas de arquivos com restrição a uma pasta
- [ ] Ferramentas `git log` e `git diff`
- [ ] Histórico entre perguntas no modo interativo
- [ ] Testes com `pytest` e modelo simulado
 