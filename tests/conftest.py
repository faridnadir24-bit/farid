import json, os, sys
from pathlib import Path
import numpy as np, pytest, scipy
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
FIX = Path(__file__).resolve().parent.parent / "fixtures" / "original"
PINNED = np.__version__ == "2.3.5" and scipy.__version__ == "1.17.0"

@pytest.fixture(scope="session")
def fx():
    return {k: json.loads((FIX / k / "results.json").read_text()) for k in ["r14_mechanism", "r14_independent", "r14_synthesis", "r14_redteam"]}

@pytest.fixture
def ledger(tmp_path):
    from reval_npk.ledger import Ledger
    L = Ledger(tmp_path / "t.db"); L.ensure_demo(); return L
