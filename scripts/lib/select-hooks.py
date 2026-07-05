#!/usr/bin/env python3
"""Select which hook.json files install.sh should merge, gated by .env readiness.

Usage:
    select-hooks.py --root <repo-root> [--env-file <path>] [--all] [--names a,b,c]

Each hook.json may declare, alongside its "hooks" key:

    "requires": ["SLACK_WEBHOOK_URL"],   # env keys the handler hard-fails without
    "default":  true                     # safe to enable whenever keys are present

Selection rules:
  default mode   "default": true hooks whose required keys are all set.
                 Everything else is skipped with a reason on stderr —
                 opt-in hooks stay dark even when their keys are configured,
                 because they mutate external systems or fire on every tool call.
  --all          every hook whose required keys are set (ignores "default").
  --names a,b    exactly the named hooks, regardless of "default"; missing
                 env keys produce a warning, unknown names are an error.

A key counts as "set" if it has a non-empty value in the env file or in the
current process environment. Env-file parsing mimics bash `source`: an
unquoted value ends at the first whitespace, so trailing `# comments` are
ignored.

Prints selected hook.json paths (one per line) to stdout; commentary and skip
reasons go to stderr. Exits 2 on unknown --names entries.
"""

from __future__ import annotations

import glob
import json
import os
import sys


def parse_env_file(path: str) -> dict[str, str]:
    values: dict[str, str] = {}
    if not os.path.isfile(path):
        return values
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, rest = line.partition("=")
            key = key.strip()
            if key.startswith("export "):
                key = key[len("export "):].strip()
            rest = rest.strip()
            if rest[:1] in ("'", '"'):
                quote = rest[0]
                end = rest.find(quote, 1)
                value = rest[1:end] if end > 0 else rest[1:]
            else:
                parts = rest.split()
                value = parts[0] if parts else ""
                if value.startswith("#"):
                    value = ""
            values[key] = value
    return values


def is_set(key: str, env_file: dict[str, str]) -> bool:
    return bool(env_file.get(key) or os.environ.get(key))


def main(argv: list[str]) -> int:
    root = ""
    env_path = ""
    select_all = False
    names: list[str] = []

    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--root":
            i += 1
            root = argv[i]
        elif arg == "--env-file":
            i += 1
            env_path = argv[i]
        elif arg == "--all":
            select_all = True
        elif arg == "--names":
            i += 1
            names = [n.strip() for n in argv[i].split(",") if n.strip()]
        else:
            print(f"select-hooks: unknown arg {arg}", file=sys.stderr)
            return 2
        i += 1

    if not root:
        print(__doc__, file=sys.stderr)
        return 2
    if not env_path:
        env_path = os.path.join(root, ".env")

    env_file = parse_env_file(env_path)
    hooks = {}
    for path in sorted(glob.glob(os.path.join(root, "hooks", "*", "*", "hook.json"))):
        name = os.path.basename(os.path.dirname(path))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        hooks[name] = (path, data.get("requires", []), bool(data.get("default", False)))

    if names:
        unknown = [n for n in names if n not in hooks]
        if unknown:
            print(f"select-hooks: unknown hook name(s): {', '.join(unknown)}", file=sys.stderr)
            return 2
        for n in names:
            path, requires, _ = hooks[n]
            missing = [k for k in requires if not is_set(k, env_file)]
            if missing:
                print(f"  warn:   {n} installed but missing {', '.join(missing)}", file=sys.stderr)
            print(path)
        return 0

    for name, (path, requires, default_on) in hooks.items():
        missing = [k for k in requires if not is_set(k, env_file)]
        if missing:
            print(f"  skip:   {name} (missing {', '.join(missing)})", file=sys.stderr)
            continue
        if not default_on and not select_all:
            print(f"  opt-in: {name} (keys ready; enable with --hooks={name})", file=sys.stderr)
            continue
        print(f"  select: {name}", file=sys.stderr)
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
