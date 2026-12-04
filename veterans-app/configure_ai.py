"""Configure the local owner's AI key without printing or committing it.

uv run python configure_ai.py --from-env "path/to/coursework/.env"
"""

import argparse
import re
from pathlib import Path

from ai_guide import env_settings


def configure(source, folder, replace=False):
    source, folder = Path(source).resolve(), Path(folder).resolve()
    ignored = folder / ".gitignore"
    if not ignored.is_file() or ".env" not in ignored.read_text(encoding="utf-8").splitlines():
        raise ValueError("The app's .gitignore must list .env before configuring AI.")
    settings = env_settings(source)
    key = settings.get("OPENROUTER_API_KEY", "")
    if not key:
        raise ValueError("The selected file has no configured OPENROUTER_API_KEY.")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
        raise ValueError("The key line has unexpected characters. Check the local source file.")
    target = folder / ".env"
    if target == source:
        return "The key is already in the app's environment file."
    if env_settings(target).get("OPENROUTER_API_KEY") and not replace:
        return "The app already has a configured key; it was left in place."
    lines = target.read_text(encoding="utf-8").splitlines() if target.is_file() else []
    lines = [line for line in lines if not line.strip().removeprefix("export ").startswith("OPENROUTER_API_KEY=")]
    lines.append("OPENROUTER_API_KEY=" + key)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return "AI configured in the app's ignored .env. No key was printed or added to Git."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Reuse a local key without exposing it.")
    parser.add_argument("--from-env", required=True, help="Existing local environment file containing the key.")
    parser.add_argument("--replace", action="store_true", help="Replace an existing app key when rotating it.")
    args = parser.parse_args()
    try:
        print(configure(args.from_env, Path(__file__).parent, args.replace))
    except (OSError, ValueError) as error:
        parser.exit(1, str(error) + "\n")
