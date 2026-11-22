"""Ferramentas do agente: schema (o que o modelo vê) + função Python (o que roda de verdade)."""
import json
from pathlib import Path

import requests

from . import config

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


def _resolver_caminho(caminho: str) -> Path:
    """Converte o caminho pedido pelo modelo em um Path seguro dentro da pasta permitida."""
    if not isinstance(caminho, str):
        raise ValueError("O caminho precisa ser texto.")
    base = config.PASTA_PERMITIDA
    relativo = Path(caminho.strip() or ".")
    if relativo.is_absolute():
        raise ValueError("Use um caminho relativo à pasta permitida, não um caminho absoluto.")
    # Arquivos e pastas ocultos (.env, .git...) ficam fora de alcance mesmo dentro da pasta.
    if any(parte.startswith(".") and parte not in {".", ".."} for parte in relativo.parts):
        raise PermissionError("Arquivos e pastas ocultos não podem ser acessados.")
    # resolve() elimina "..", "." e links simbólicos; só então comparamos com a base.
    alvo = (base / relativo).resolve()
    if not alvo.is_relative_to(base):
        raise PermissionError("Acesso negado: o caminho está fora da pasta permitida.")
    if not alvo.exists():
        raise FileNotFoundError(f"'{caminho}' não existe na pasta permitida.")
    return alvo


def _relativo(alvo: Path) -> str:
    """Caminho mostrado ao modelo: sempre relativo, nunca revela a estrutura do disco."""
    return alvo.relative_to(config.PASTA_PERMITIDA).as_posix() or "."


def listar_arquivos(caminho: str = ".") -> str:
    """Lista o conteúdo de uma pasta dentro da pasta permitida. Retorna uma string JSON."""
    alvo = _resolver_caminho(caminho)
    if not alvo.is_dir():
        raise NotADirectoryError(f"'{caminho}' não é uma pasta.")

    # Ocultos e links que apontam para fora da pasta permitida nem aparecem.
    visiveis = sorted(
        (
            item
            for item in alvo.iterdir()
            if not item.name.startswith(".")
            and item.resolve().is_relative_to(config.PASTA_PERMITIDA)
        ),
        key=lambda item: (not item.is_dir(), item.name.lower()),
    )
    itens = []
    for item in visiveis[: config.MAX_ITENS_LISTAGEM]:
        if item.is_dir():
            itens.append({"nome": item.name, "tipo": "pasta"})
        else:
            itens.append({"nome": item.name, "tipo": "arquivo", "bytes": item.stat().st_size})

    return json.dumps(
        {
            "pasta": _relativo(alvo),
            "itens": itens,
            "total": len(visiveis),
            "truncado": len(visiveis) > config.MAX_ITENS_LISTAGEM,
        },
        ensure_ascii=False,
    )


def ler_arquivo(caminho: str) -> str:
    """Lê um arquivo de texto (UTF-8) dentro da pasta permitida. Retorna uma string JSON."""
    alvo = _resolver_caminho(caminho)
    if not alvo.is_file():
        raise IsADirectoryError(f"'{caminho}' não é um arquivo.")

    # Lê só o necessário: o retorno inteiro precisa caber em MAX_CHARS_TOOL,
    # e sobra uma margem para as outras chaves do JSON.
    limite = max(config.MAX_CHARS_TOOL - 200, 0)
    with alvo.open("rb") as f:
        bruto = f.read(limite * 4 + 4)  # até 4 bytes por caractere em UTF-8
    if b"\x00" in bruto:
        raise ValueError(f"'{caminho}' parece ser um arquivo binário.")
    tamanho = alvo.stat().st_size
    try:
        texto = bruto.decode("utf-8")
    except UnicodeDecodeError as e:
        # Tolerado apenas quando o corte da leitura partiu um caractere nos últimos bytes.
        if len(bruto) == tamanho or e.start < len(bruto) - 4:
            raise ValueError(f"'{caminho}' não é um arquivo de texto UTF-8.") from None
        texto = bruto[: e.start].decode("utf-8")

    truncado = len(texto) > limite or len(bruto) < tamanho
    return json.dumps(
        {
            "arquivo": _relativo(alvo),
            "bytes": tamanho,
            "truncado": truncado,
            "conteudo": texto[:limite],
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
    },
    {
        "type": "function",
        "function": {
            "name": "listar_arquivos",
            "description": (
                "Lista arquivos e subpastas da pasta de trabalho do usuário. "
                "Use para descobrir quais arquivos existem antes de lê-los."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "caminho": {
                        "type": "string",
                        "description": "Subpasta relativa à pasta de trabalho. Use \".\" para a raiz.",
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "ler_arquivo",
            "description": "Lê o conteúdo de um arquivo de texto da pasta de trabalho do usuário.",
            "parameters": {
                "type": "object",
                "properties": {
                    "caminho": {
                        "type": "string",
                        "description": "Caminho do arquivo, relativo à pasta de trabalho.",
                    }
                },
                "required": ["caminho"],
            },
        },
    },
]

# Nome que o modelo usa -> função Python que executa.
TOOLS_REGISTRY = {
    "obter_cotacao": obter_cotacao,
    "listar_arquivos": listar_arquivos,
    "ler_arquivo": ler_arquivo,
}
