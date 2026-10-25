import argparse

from docvault.agent.runtime import run_agent_forever


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the DocVault backend and background services.")
    parser.add_argument(
        "--mode",
        choices=("both", "local", "drive"),
        default="both",
        help="Run both services (default), local-folder processing only, or Drive processing only.",
    )
    args = parser.parse_args()
    run_agent_forever(mode=args.mode)


if __name__ == "__main__":
    main()
