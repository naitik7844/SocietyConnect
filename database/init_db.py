"""
SocietyConnect Database Init Runner (Compatibility Shim).
Delegates to scripts/init_db.py.
"""
import os
import sys

# Add parent directory to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from scripts.init_db import init_db

if __name__ == '__main__':
    init_db()
