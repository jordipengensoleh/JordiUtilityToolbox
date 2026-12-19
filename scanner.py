#!/usr/bin/env python3
"""
Entry launcher for JORDI All-in-One Diagnostic & Utility Toolbox.
Created By: Jordi Si Kasep Soleh

Running either `python scanner.py` or `python toolbox.py` requests Windows
Administrator privileges (UAC) by default and launches the full toolbox menu.
"""

import os
import sys

PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from toolbox import main

if __name__ == "__main__":
    main()
