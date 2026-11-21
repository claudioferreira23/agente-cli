"""Ferramentas do agente: schema (o que o modelo vê) + função Python (o que roda de verdade)."""
import json

import requests

MOEDAS_PERMITIDAS = ["USD", "EUR", "GBP"]


def obter_cotacao(moeda: str = "USD") -> str:
    """Cotação de uma moeda em reais, via AwesomeAPI. Retorna uma string JSON."""
    moeda = moeda.upper()
    # Nunca confie no argumento vindo do modelo: valide antes de usar.
    if moeda not in MOEDAS_PERMITIDAS:
        raise ValueError(f"Moeda '{moeda}' não suportada. Use uma de {MOEDAS_PERMITIDAS}.")

    resp = requests.get(
        f"https://economia.awesomeapi.com.br/json/last/{moeda}-BRL",
        timeout=10,
    )
    resp.raise_for_status()
    dados = resp.json()[f"{moeda}BRL"]

    return json.dumps(
        {
            "par": f"{moeda}-BRL",
            "nome": dados["name"],
            "compra": dados["bid"],
            "venda": dados["ask"],
            "maxima_dia": dados["high"],
            "minima_dia": dados["low"],
            "variacao_percentual": dados["pctChange"],
            "atualizado_em": dados["create_date"],
        },
        ensure_ascii=False,
    )


# O que o modelo enxerga. A descrição é o que ele usa para decidir QUANDO chamar.
TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "obter_cotacao",
            "description": (
                "Obtém a cotação atual de uma moeda estrangeira em reais (BRL). "
                "Use sempre que a pergunta envolver o valor atual do dólar, euro ou libra."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "moeda": {
                        "type": "string",
                        "enum": MOEDAS_PERMITIDAS,
                        "description": "Código da moeda. Para dólar use USD.",
                    }
                },
                "required": ["moeda"],
            },
        },
    }
]

# Nome que o modelo usa -> função Python que executa.
TOOLS_REGISTRY = {"obter_cotacao": obter_cotacao}