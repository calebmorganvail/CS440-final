r"""Export saved notebook outputs without running the notebook.

Usage: python save_notebook_output.py path\to\notebook.ipynb path\to\output.txt
"""

import argparse
import json
import sys
from pathlib import Path


def as_text(value):
    return "".join(value) if isinstance(value, list) else value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notebook", type=Path, help="Path to the saved notebook")
    parser.add_argument("output", type=Path, help="Path to the text file to write")
    args = parser.parse_args()

    if args.notebook.resolve() == args.output.resolve():
        parser.error("The output path must be different from the notebook path.")

    with args.notebook.open(encoding="utf-8") as notebook_file:
        notebook = json.load(notebook_file)

    sections = []
    for cell_number, cell in enumerate(notebook["cells"], start=1):
        for output in cell.get("outputs", []):
            output_type = output["output_type"]
            if output_type == "stream":
                text = as_text(output["text"])
            elif output_type == "error":
                text = "\n".join(output["traceback"])
            elif output_type in ("display_data", "execute_result"):
                data = output["data"]
                if "text/plain" in data:
                    text = as_text(data["text/plain"])
                elif "text/html" in data:
                    text = as_text(data["text/html"])
                else:
                    text = f"[Non-text output: {', '.join(data)}]"
            else:
                raise ValueError(f"Unsupported output type: {output_type}")

            sections.append(f"--- Cell {cell_number} ({output_type}) ---\n{text}")

    args.output.write_text("\n\n".join(sections) + ("\n" if sections else ""), encoding="utf-8")
    if not sections:
        print("Warning: the notebook has no saved outputs.", file=sys.stderr)
    print(f"Saved {len(sections)} output(s) to {args.output}")


if __name__ == "__main__":
    main()
