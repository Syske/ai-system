#!/usr/bin/env python3
"""产物目录命令行入口（`cli.services.artifacts` 的薄封装）。

技能与工作流要落产物时只做一件事：先问本命令要目录，再往目录里写文件。
这样"路径从哪来"不再由 AI 现场判断，命名也不会各写一套。

用法：

    python3 tools/artifacts.py root
    python3 tools/artifacts.py new <domain> [descriptor]

`new` 会创建目录并打印绝对路径（单行，便于 `$(...)` 取用）。
exit 0=成功 2=用法/参数错误。
"""

import argparse
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from cli.services import artifacts  # noqa: E402


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Resolve or create the conventional artifact directory.")
    parser.add_argument("--root", help="ai-system root override (tests / alternate clones)")
    parser.add_argument("--environment", help="environment name (default: local)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("root", help="print the artifact root")

    new = sub.add_parser("new", help="create and print a per-session directory")
    new.add_argument("domain", help="kebab-case domain (command / workflow / skill name)")
    new.add_argument("descriptor", nargs="?",
                     help="kebab-case session theme, <= 30 chars (default: artifact)")

    args = parser.parse_args(argv)

    try:
        if args.command == "root":
            print(artifacts.artifacts_root(args.root, args.environment))
            return 0

        path = artifacts.new_session(args.domain, args.descriptor,
                                     root=args.root, environment=args.environment)
        print(path)
        return 0
    except artifacts.ArtifactPathError as exc:
        print("artifacts: %s" % exc, file=sys.stderr)
        return 2
    except OSError as exc:
        print("artifacts: cannot create directory: %s" % exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
