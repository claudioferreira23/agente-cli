"""O loop de tool calling: LLM pede função -> executamos -> devolvemos -> repete até a resposta final."""
import json
import time

from groq import Groq, RateLimitError

from . import config
from .tools import TOOLS_REGISTRY, TOOLS_SCHEMA

# Conteúdo fixo, sempre igual (favorece cache de prompt).
SYSTEM_PROMPT = (
    "Você é um assistente de terminal. Responda em português do Brasil, de forma concisa. "
    "Use as ferramentas disponíveis sempre que precisar de dados atuais. "
    "Nunca invente valores: se uma ferramenta falhar, diga isso ao usuário."
)


def _chamar_llm(client, messages):
    """Uma chamada à API, com espera e nova tentativa simples em caso de 429."""
    for tentativa in range(1, config.MAX_TENTATIVAS_429 + 1):
        try:
            return client.chat.completions.create(
                model=config.LLM_MODEL,
                messages=messages,
                tools=TOOLS_SCHEMA,
                tool_choice="auto",
                temperature=config.LLM_TEMPERATURE,
                reasoning_effort=config.LLM_REASONING_EFFORT,
            )
        except RateLimitError as e:
            if tentativa == config.MAX_TENTATIVAS_429:
                raise
            retry_after = e.response.headers.get("retry-after")
            espera = float(retry_after) if retry_after else 5 * tentativa
            print(f"  [429] limite atingido; aguardando {espera:.0f}s (tentativa {tentativa})")
            time.sleep(espera)


def _executar_tool(nome, argumentos_json):
    """Executa uma ferramenta. Qualquer erro vira JSON de erro para o modelo ler."""
    try:
        funcao = TOOLS_REGISTRY[nome]  # KeyError se o modelo inventar uma ferramenta
        args = json.loads(argumentos_json or "{}")
        resultado = funcao(**args)
    except Exception as e:
        resultado = json.dumps({"erro": f"{type(e).__name__}: {e}"}, ensure_ascii=False)

    if len(resultado) > config.MAX_CHARS_TOOL:
        resultado = resultado[: config.MAX_CHARS_TOOL] + "... [truncado]"
    return resultado


def executar(pergunta, client=None, verbose=True):
    """Roda o agente para uma pergunta e devolve (resposta_final, total_tokens)."""
    client = client or Groq(api_key=config.GROQ_API_KEY)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": pergunta},
    ]
    total_tokens = 0

    for i in range(1, config.MAX_ITERACOES + 1):
        resp = _chamar_llm(client, messages)
        msg = resp.choices[0].message
        if resp.usage:
            total_tokens += resp.usage.total_tokens
            if verbose:
                print(f"[rodada {i}] tokens: {resp.usage.total_tokens} (acumulado {total_tokens})")

        # Sem tool_calls = o modelo terminou: este é o texto final.
        if not msg.tool_calls:
            return msg.content, total_tokens

        # Registra o turno do assistente (com os pedidos de ferramenta) no histórico.
        messages.append(
            {
                "role": "assistant",
                "content": msg.content,
                "tool_calls": [
                    {
                        "id": c.id,
                        "type": "function",
                        "function": {"name": c.function.name, "arguments": c.function.arguments},
                    }
                    for c in msg.tool_calls
                ],
            }
        )

        # Executa cada ferramenta pedida e devolve um resultado por tool_call_id.
        for call in msg.tool_calls:
            if verbose:
                print(f"  -> LLM pediu: {call.function.name}({call.function.arguments})")
            resultado = _executar_tool(call.function.name, call.function.arguments)
            if verbose:
                print(f"  <- retorno: {resultado[:200]}")
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "name": call.function.name,
                    "content": resultado,
                }
            )

    return f"Limite de {config.MAX_ITERACOES} iterações atingido sem resposta final.", total_tokens