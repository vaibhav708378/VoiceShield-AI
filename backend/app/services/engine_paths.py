import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[3]
AI_ENGINE_DIR = ROOT_DIR / "ai-engine"
RISK_ENGINE_DIR = ROOT_DIR / "risk-engine"

for module_path in (str(ROOT_DIR), str(AI_ENGINE_DIR), str(RISK_ENGINE_DIR)):
    if module_path not in sys.path:
        sys.path.insert(0, module_path)
