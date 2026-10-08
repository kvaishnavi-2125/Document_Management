from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from docvault.agent.runtime import run_agent_forever


def main() -> None:
    run_agent_forever()


if __name__ == "__main__":
    main()
