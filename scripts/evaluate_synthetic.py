from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docvault.agent.pipeline.evaluation import run_synthetic_evaluation


if __name__ == "__main__":
    print(json.dumps(run_synthetic_evaluation(), indent=2))
