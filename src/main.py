import sys

from .agent import executar


def main():
    # Uso: python -m src.main "pergunta"   (ou sem argumento para modo interativo)
    if len(sys.argv) > 1:
        resposta, tokens = executar(" ".join(sys.argv[1:]))
        print(f"\n{resposta}\n\n(total: {tokens} tokens)")
        return

    print("Agente CLI. Digite sua pergunta ('sair' para encerrar).")
    while True:
        try:
            pergunta = input("\nvocê> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if pergunta.lower() in {"sair", "exit", "quit"}:
            break
        if not pergunta:
            continue
        resposta, tokens = executar(pergunta)
        print(f"\nagente> {resposta}\n(total: {tokens} tokens)")


if __name__ == "__main__":
    main()