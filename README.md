# agente-cli
 
Assistente de terminal em Python que usa **tool calling** com a API da Groq. O modelo decide sozinho quando chamar funções Python reais, lê o retorno e monta a resposta final.
 
Projeto de estudo sobre APIs de LLMs. O foco é entender o loop de tool calling e os cuidados de segurança e de consumo de tokens que ele exige.
 
## Status
 
| Ferramenta | Situação |
|---|---|
| `obter_cotacao` (dólar, euro e libra em reais, via AwesomeAPI) | Implementada |
| `listar_arquivos` / `ler_arquivo` (restritas a uma pasta permitida) | Planejada |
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
├── samples/           # perguntas de teste
├── docs/img/          # prints (dashboard da Groq, execuções)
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
 
## Medições de tokens
 
Limites do free tier para o `gpt-oss-120b`: 8K tokens/min e 30 requisições/min.
 
| Cenário | Rodadas | Tokens totais |
|---|---|---|
| Pergunta sem ferramenta | (a preencher) | (a preencher) |
| Cotação do dólar | (a preencher) | (a preencher) |
 
## Segurança e limites
 
- Ferramentas **somente de leitura**; nenhuma executa comandos arbitrários.
- O modelo escolhe apenas o nome da ferramenta e parâmetros. Todo argumento é validado em código antes do uso (por exemplo, a moeda precisa estar em uma lista permitida).
- Nome de ferramenta inexistente ou argumentos inválidos viram um JSON de erro devolvido ao modelo, sem derrubar o programa.
- O loop tem limite de iterações e o retorno das ferramentas é truncado para conter o consumo de tokens.
- Erro 429 (rate limit): espera (usa o `retry-after` quando existe) e nova tentativa, até `MAX_TENTATIVAS_429`.
## Limitações conhecidas
 
- Cada pergunta começa sem memória das anteriores, mesmo no modo interativo.
- A AwesomeAPI, sem chave, serve dados em cache de até 1 minuto, então a cotação pode ter pequeno atraso.
- Cada rodada reenvia o histórico completo, e perguntas que exigem várias ferramentas consomem mais tokens e podem esbarrar no limite por minuto do free tier.
- A espera do 429 é simples (tentativas lineares). Um backoff exponencial fica para um projeto futuro.
- Ainda não há testes automatizados.
## Próximos passos
 
- [ ] Ferramentas de arquivos com restrição a uma pasta
- [ ] Ferramentas `git log` e `git diff`
- [ ] Histórico entre perguntas no modo interativo
- [ ] Testes com `pytest` e modelo simulado
 