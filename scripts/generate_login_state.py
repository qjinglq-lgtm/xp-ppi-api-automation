from __future__ import annotations

import argparse
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from core.client import ApiClient  # noqa: E402
from core.config import load_env_config, load_users_config  # noqa: E402
from core.context import RuntimeContext  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Playwright login storage state.")
    parser.add_argument("--env", default="test", help="Target environment name.")
    parser.add_argument("--role", default="default", help="User role in configs/users.yaml.")
    args = parser.parse_args()

    config = load_env_config(args.env)
    users = load_users_config()
    context = RuntimeContext(env=args.env, config=config, users=users)
    ApiClient(context).auth.login(args.role, force_refresh=True)
    state_file = config.get("auth", {}).get("playwright", {}).get("state_file")
    print(f"Login state generated: {state_file}")


if __name__ == "__main__":
    main()
