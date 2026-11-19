import sys
from pathlib import Path

from .extractor import extrair_candidato


def main():
    if len(sys.argv) < 2:
        print("Uso: python -m src.main samples/curriculo_1.txt")
        sys.exit(1)

    texto = Path(sys.argv[1]).read_text(encoding="utf-8")
    candidato = extrair_candidato(texto)
    print(candidato.model_dump_json(indent=2))


if __name__ == "__main__":
    main()