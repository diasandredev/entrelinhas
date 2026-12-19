#!/usr/bin/env python3
"""
Entrelinhas - Direct CLI entrypoint with transparent virtual environment (.venv) auto-activation.
Usage:
    python entrelinhas.py           (Interactive Wizard Mode)
    python entrelinhas.py book.epub (Direct CLI Mode)
"""

import os
import sys

# Auto re-execute using the project virtual environment (.venv) if available
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_PYTHON = os.path.join(CURRENT_DIR, ".venv", "bin", "python")

if os.path.isfile(VENV_PYTHON) and sys.executable != VENV_PYTHON and not os.environ.get("_ENTRELINHAS_VENV"):
    os.environ["_ENTRELINHAS_VENV"] = "1"
    os.execv(VENV_PYTHON, [VENV_PYTHON] + sys.argv)

from entrelinhas.cli import main

if __name__ == "__main__":
    main()
