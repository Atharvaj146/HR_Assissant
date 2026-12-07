"""Ask the assistant from the command line.

    python -m assistant "How many earned leaves do I get?"
    python -m assistant          # keeps asking until you press Enter on an empty line
"""
import sys

from .qa import answer


def show(question: str) -> None:
    result = answer(question)
    print(result["answer"])
    print(f"  -> section: {result['section']}\n")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # so the Windows console can print ₹
    if len(sys.argv) > 1:
        show(" ".join(sys.argv[1:]))
        return
    print("Ask a question about the handbook (empty line to quit).")
    while True:
        try:
            question = input("> ").strip()
        except EOFError:
            break
        if not question:
            break
        show(question)


if __name__ == "__main__":
    main()
