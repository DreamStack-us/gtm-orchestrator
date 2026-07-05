#!/usr/bin/env python3
"""Merge KEY=VALUE pairs into the "env" block of a Claude Code settings.json.

Usage:
    settings-env.py <settings.json> KEY=VALUE...

Why this exists: Claude Code runs hook commands as non-interactive bash, which
never sources ~/.zshrc / ~/.bashrc — so exporting CLAUDE_GTM_DIR in a shell
profile does NOT reach hooks. The "env" block in settings.json is injected
into every hook invocation regardless of how the app was launched.

Preserves all other settings keys; creates the file if missing.
"""

from __future__ import annotations

import json
import os
import sys


def load_json(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def main(settings_path: str, pairs: list[str]) -> int:
    settings = load_json(settings_path)
    env = settings.get("env")
    if not isinstance(env, dict):
        env = {}
        settings["env"] = env

    for pair in pairs:
        if "=" not in pair:
            print(f"settings-env: expected KEY=VALUE, got {pair!r}", file=sys.stderr)
            return 2
        key, _, value = pair.partition("=")
        env[key] = value

    os.makedirs(os.path.dirname(settings_path) or ".", exist_ok=True)
    with open(settings_path, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)
        f.write("\n")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2:]))
