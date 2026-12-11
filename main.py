#!/usr/bin/env python3
"""Titik masuk Image Converter.

Tanpa argumen  -> buka antarmuka GUI.
Dengan argumen -> jalankan mode command line.

Contoh:
    python main.py
    python main.py convert foto.png --format webp
"""

from __future__ import annotations

import sys
from typing import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    if not args:
        try:
            from gui.window import run
        except Exception as exc:  # pragma: no cover - bergantung lingkungan
            print(f"Tidak dapat membuka GUI: {exc}", file=sys.stderr)
            print(
                "Pastikan Tkinter tersedia (biasanya sudah termasuk dalam instalasi Python).\n"
                "Anda tetap bisa memakai mode command line, contoh:\n"
                "  python main.py convert foto.png --format webp",
                file=sys.stderr,
            )
            return 1
        run()
        return 0

    from converter.cli import main as cli_main

    return cli_main(args)


if __name__ == "__main__":
    raise SystemExit(main())
