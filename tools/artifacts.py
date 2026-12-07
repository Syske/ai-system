#!/usr/bin/env python3
"""产物目录命令行入口（`cli.services.artifacts` 的薄封装）。

技能与工作流要落产物时只做一件事：先问本命令要目录，再往目录里写文件。
这样"路径从哪来"不再由 AI 现场判断，命名也不会各写一套。

用法：

    python3 tools/artifacts.py root
    python3 tools/artifacts.py new <domain> [descriptor]
    python3 tools/artifacts.py verify <skill> [--path DIR_OR_FILE] [--workdir DIR]

`new` 会创建目录并打印绝对路径（单行，便于 `$(...)` 取用）。
`verify` 回答「这次运行到底有没有产物」：exit 0=有（或无产物声明）1=没有 2=输入错误。
exit 0=成功 2=用法/参数错误。
"""

import argparse
import json
import sys
from pathlib import Path

AI_ROOT = Path(__file__).resolve().parents[1]
if str(AI_ROOT) not in sys.path:
    sys.path.insert(0, str(AI_ROOT))

from cli.services import artifacts  # noqa: E402

# 「有没有产物」→ 退出码。与 aic-invoke 的 status 映射同源（completed/not-satisfied/rejected）。
_EXIT_BY_CLASSIFICATION = {
    "artifact-found": 0,
    "artifact-not-applicable": 0,
    "no-artifact-produced": 1,
    "no-change-produced": 1,
    "skill-unknown": 2,
    "missing-artifact-path": 2,
    "missing-workdir": 2,
}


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

    verify = sub.add_parser("verify", help="check whether a skill run produced its artifact")
    verify.add_argument("skill", help="skill name (directory name under skills/)")
    verify.add_argument("--path", help="artifact path (dir or file) for produces=report")
    verify.add_argument("--workdir", help="git working tree for produces=code")
    verify.add_argument("--json", action="store_true", help="print the classification JSON")

    args = parser.parse_args(argv)

    try:
        if args.command == "root":
            print(artifacts.artifacts_root(args.root, args.environment))
            return 0

        if args.command == "verify":
            outcome = artifacts.verify_skill_artifact(
                args.skill, path=args.path, workdir=args.workdir, root=args.root)
            classification = outcome["classification"]
            if args.json:
                print(json.dumps(outcome, ensure_ascii=False))
            else:
                print("artifacts: %s — %s" % (classification, outcome["diagnostics"]))
            return _EXIT_BY_CLASSIFICATION.get(classification, 2)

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
