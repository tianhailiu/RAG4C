# Thin wrapper to keep pyproject entry point working
import sys
from pathlib import Path

# Add the parent directory to Python path to enable relative imports
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir))

try:
    from .rag4c_cli import main
except ImportError:
    # Fallback: try direct import
    from rag4c.rag4c_cli import main

__all__ = ["main"]

if __name__ == "__main__":
    main(standalone_mode=False)
