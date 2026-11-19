import sys
from pathlib import Path

from .extractor import ExtracaoError, extrair_candidato


def main():
    if len(sys.argv) < 2:
        print("Uso: python -m src.main samples/curriculo_1.txt", file=sys.stderr)
        sys.exit(1)

    caminho = Path(sys.argv[1])

    try:
        texto = caminho.read_text(encoding="utf-8")
    except FileNotFoundError:
        print(f"Erro: arquivo não encontrado: {caminho}", file=sys.stderr)
        sys.exit(1)

    try:
        candidato = extrair_candidato(texto)
    except ExtracaoError as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)

    print(candidato.model_dump_json(indent=2))


if __name__ == "__main__":
    main()