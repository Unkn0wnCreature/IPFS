import sys
from pathlib import Path

# чтобы тесты видели код ноды
sys.path.insert(0, str(Path(__file__).parent.parent / 'node'))