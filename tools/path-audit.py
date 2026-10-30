import argparse
import re
import sys
from pathlib import Path

AIS = Path(__file__).resolve().parents[1]
WS = AIS.parent

# ai-system 标准布局下的受审目录（相对 root）。仅当其在 root 下存在时纳入扫描。
STANDARD_SCAN_DIRS = (
    "workflows",
    "templates/runtime",
    "templates/prompts",
    "loaders",
    "cli/commands",
    "config",
    "governance",
    "rfc",
    "skills",
)

# 非标准 root（如项目工作区）走全量遍历时排除的运行时/工具态目录。
RUNTIME_STATE_DIRS = {
    ".git", "__pycache__", "node_modules", "build", "dist", ".venv",
    "archived", "worktrees", "temp", "logs", "metrics",
}

SCAN_SUFFIXES = (".md", ".yaml", ".yml")

KNOWN_PLACEHOLDER_DEBT = {
    # 记忆索引中保留的目录引用（目标 not yet created)
    "governance/memory/integration/",
    "governance/memory/python/",
    # 记忆条目内的历史引用（描述迁移前chive state)
    "governance/standards/common/code-quality.md",
}

FALSE_POSITIVES = {
    "../ai-runtime/",
    # 运行时态（logs/ metrics/）已迁至工作区层（2026-09-24），仓库内不再存在；
    # 文档中的 logs/… metrics/… 引用属合法（与 metrics/baseline- 同类，均非仓库内路径）
    "metrics/baseline-",
    "metrics/maintain-",
    "metrics/prompt-",
    "metrics/quick-check-",
    # 命令/运行时文档引用的生成产物（运行时产生）uced at run time)
    "../ai-system-pack",
    "config/environments/local.yaml",
    "ai-system/config/environments/context.yaml",
    # metrics/ 被 gitignore（运行时快照）；CI checkout 中不存在ckouts
    "ai-system/metrics",
    # 运行时诊断日志已移到工作区层 <workspace>/logs/（仓库外，2026-09-24 事故后），
    # 仓库内不再存在；文档里残留的 logs/ 引用仍属合法（与 metrics/ 同类，均非仓库内路径）
    "ai-system/logs/",
    "ai-system/logs",
    "logs/",
    "logs",
    # governance/DIRECTORY-RESPONSIBILITY.md 中的故意反例BILITY.md
    "ai-system/skills/foo/report.md",
    "config/governance/",
    "reports/foo-skill/",
    # skills/idea-build 文档引用的本机 JDK/Maven 路径（外部绝对路径的
    # 目录尾匹配，非仓库内缺失文件；环境运行时引用）
    "tools/java/jdk-17",
    "tools/java/jdk8",
    # idea-build SKILL.md 文档化的本机绝对工具路径（环境配置引用，
    # 非仓库断链；与 local.yaml 的 java_home/maven_home 同类）
    r"D:\tools\java\jdk8",
    r"D:\tools\java\jdk-17",
    r"D:\tools\apache-maven-3.6.3",
    # 机器层环境配置 ~/.config/ai-system/env.yaml（P29：首启生成，运行时环境，
    # 非仓库内路径；~ 被剥离后呈 config/... 相对形，实为 home 引用）
    "config/ai-system/env.yaml",
    ".config/ai-system/env.yaml",
    # skill-author 约定示例/代码片段的 token（resolve_environment 的
    # paths 键、反例 "C:\Program Files\Java\..."）——非真实依赖
    "config/paths",
    r"C:\Program",
    # config/maintenance.yaml scope 行的 delta 域清单（斜杠分隔的多个
    # 顶层域，非单一路径）；PATH_RE 将其整体匹配为一个 token 误报断链
    "cli/config/governance/reports/skills/templates/workflows",
}

# 仅示例引用（T2/Batch 2）：出现在文档示例中的路径de doc examples,
# 模板或占位片段中——它们是说明性的， not real
# 非真实依赖。与 FALSE_POSITIVES 分开保持可区分性inction stays
# 可见。
EXAMPLE_ONLY = {
    # governance/standards/common/cross-project-sync.md：说明性的ive **/ wildcard
    "../AuditTypeEnum.java",
    # skills/skill-sync/SKILL.md（2026-09-23 已归档至 archived/skills/skill-sync/，
    # 该目录不在 path-audit 扫描范围内）："上传你构建的技能"示例目标
    "../skill-generator",
    # skills/open-cli/SKILL.md：~/.opencli 下的正确示例路径ncli/clis
    "cli/clis/aem/page-views.ts",
    "cli/clis/bilibili/favorites.ts",
    "cli/clis/twitter/lists.yaml",
    # skills/bugfix/feedback-loop.md："逐一切除 inputs/callers/ata" prose
    "config/data",
    "skills/my-skill",
    "skills/openeuler-docker-fault",
    # skills/index-project/SKILL.md：$HOME/.claude 工具路径（运行时环境）ime env)
    "tools/code-indexer/reindex_cli.py",
    # RFC-0001 / ADR-0002：`playbooks/` 是文档中**明示的前向引用**
    # （原文 "Status note: planned … forward reference, not a broken link"），
    # 不是布局漂移；退役布局检查据此放行，避免与文档自身的声明矛盾。
    "playbooks/maven.md",
    "playbooks/reflection-test-utils.md",
}

# 运行时数据根：workspace 级目录，保存运行时创建的内容oject/workspace
# 对这些的引用不是源码依赖，ource-code
# 审计跳过它们（除非目标也存在于o exists inside
# AI System 仓库内）。
RUNTIME_ROOTS = (
    "workspaces/",
    "projects/",
    "repositories/",
)

# 匹配必须从**记号边界**开始：不得把长路径/长单词的**中间段**当作引用。
# 实测误报（2026-09-23，一轮内 3 次）：`archived/skills/skill-sync/…` 命中 `skills/skill-sync/…`、
# `kubeconfig/连接错误时` 命中 `config/连接错误时`。与 DOT_REL_RE 的既有负向后顾同源
# （另一侧的历史误报：省略号路径 `.../x.java` 的尾部）。
# 注：本修复只治「中间段」类；「散文里的 word/word」（如 governance/infra commits）仍会被匹配，
# 那类需改措辞（不是路径引用的语义无法从形态区分）。
PATH_RE = re.compile(
    r"(?<![\w./\\-])"
    r"(?:[A-Za-z]:[\\/][^\s`'\")\]，。；;|]+"
    r"|(?:\.\./)+[\w./\-]+"
    r"|(?:ai-system|governance|workflows|templates|skills|loaders|cli|config|tools|"
    r"metrics|reports|workspaces|projects|repositories)"
    r"/[\w{}$./*\-]+)"
)

# 显式相对引用（`./x.md`）：以文件自身目录为基准解析。
# 原实现只解析 `../` 与「仓库顶层目录名开头」两种形态，技能内相对引用（如
# skills/open-cli/SKILL.md 的 `./references/CLI-ONESHOT.md`）完全是审计盲区
# （2026-09-21 外部盲检 V6 + P60 §5.3）。只收 `./` 前缀：语义无歧义。
# 负向后顾：避免命中省略号路径 `.../x.java` 的尾部（实测误报）。
DOT_REL_RE = re.compile(
    r"(?<![\w./])\./[\w{}$./*\-]+\.(?:md|yaml|yml|py|sh|json|txt|xml|java|js|template)"
)


# 已退役布局的前缀检测（2026-10-18 维护 H2）
#
# 为什么需要单独一条：PATH_RE 只匹配白名单里的顶层目录名，任何**不在白名单**
# 的相对路径（`.opencode/skills/…`、`.ai/rfc/…`）在结构上不可能被审计 ——
# 2026-10-18 实测：36 处指向不存在布局的引用，path-audit 仍输出 0 broken。
# 名单只收「本仓曾经/曾经声称拥有、现已不存在」的目录；目录若真实存在则跳过
# （自愈，不误伤未来重建）。
RETIRED_LAYOUT_DIRS = (
    ".opencode",
    ".ai",
    "methodologies",
    "playbooks",
    "checklists",
    "knowledge",
)

RETIRED_LAYOUT_RE = re.compile(
    r"(?<![\w./\\-])("
    + "|".join(re.escape(d) for d in RETIRED_LAYOUT_DIRS)
    + r")/[\w{}$./*\-]+"
)


def is_runtime_reference(tok):
    """True if tok points into a runtime data root outside the repo.

    Runtime roots (workspaces/projects/repositories) hold
    content created at run time under the workspace root. They are not
    source-code dependencies, so references into them are not audited.
    """

    return tok.startswith(RUNTIME_ROOTS)


def collect_files(root: Path):
    """Collect auditable files under `root`.

    Two modes:
    - ai-system layout (root contains the standard dirs): scan exactly those,
      preserving the historical scope.
    - any other root (e.g. a project workspace): walk the whole tree for
      .md/.yaml, excluding runtime/tool state dirs.
    """

    scan = []

    for d in (root / rel for rel in STANDARD_SCAN_DIRS):

        if not d.is_dir():
            continue

        scan += [p for p in d.rglob("*") if p.is_file() and p.suffix in SCAN_SUFFIXES]

    if (root / "workflows").is_dir():

        scan += [p for p in [root / "OPERATIONS.md"] if p.is_file()]

    else:

        # 非 ai-system 布局：全量遍历（排除运行时态目录）。
        scan += [
            p
            for p in root.rglob("*")
            if p.is_file()
            and p.suffix in SCAN_SUFFIXES
            and not (RUNTIME_STATE_DIRS & set(p.relative_to(root).parts))
        ]

    return [
        p for p in scan
        if p.exists() and "archived" not in p.parts
    ]


# reports/ 内的 Markdown 链接以源文档为基准；P74 S2 将其纳入路径审计。
REPORT_LINK_RE = re.compile(
    r"(?<!!)\[[^\]]*\]\(\s*(<[^>]+>|[^)\s]+)(?:\s+[^)]*)?\)"
)


def reports_markdown_link_errors(root: Path):
    """Return (target, source) pairs for broken local Markdown links in reports/."""
    reports = root / "reports"
    if not reports.is_dir():
        return []

    errors = []
    for source in sorted(reports.rglob("*.md")):
        text = source.read_text(encoding="utf-8", errors="replace")
        fence = None
        for line_no, line in enumerate(text.splitlines(), 1):
            stripped = line.lstrip()
            if stripped.startswith(("```", "~~~")):
                marker = stripped[:3]
                fence = None if fence == marker else marker
                continue
            if fence:
                continue

            for match in REPORT_LINK_RE.finditer(line):
                target = match.group(1).strip("<>")
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                path_part = target.split("#", 1)[0].split("?", 1)[0]
                if not path_part or any(ch in path_part for ch in "{}*$"):
                    continue
                if path_part.startswith("/"):
                    resolved = root / path_part.lstrip("/")
                elif path_part.startswith("reports/"):
                    resolved = root / path_part
                else:
                    resolved = source.parent / path_part
                if not resolved.exists():
                    rel = source.relative_to(root).as_posix()
                    errors.append((f"{rel}:{line_no} -> {target}", rel))
    return errors

def resolve_root(arg: str):
    """Resolve the audit root. Fails loudly on a bad path (never silently
    fall back to the ai-system default — a silent fallback produces a
    confident 'OK' for a directory that was never scanned)."""

    root = Path(arg).resolve()

    if not root.exists():
        print(f"Error: --repo-root {root} does not exist", file=sys.stderr)
        sys.exit(2)

    if not root.is_dir():
        print(f"Error: --repo-root {root} is not a directory", file=sys.stderr)
        sys.exit(2)

    return root, root.parent


def main():

    parser = argparse.ArgumentParser(description="Path dependency audit")
    parser.add_argument(
        "--repo-root",
        default=str(AIS),
        help="Root to audit (default: the ai-system checkout). Any directory; "
             "non-ai-system roots are walked fully for .md/.yaml.",
    )
    # P112：按可复现性切分审计范围。
    #   repo       = 仅仓库内引用（Repository scope；跨根引用不属本层判定）
    #   cross-root = 仅跨根引用（Environment scope；依赖 <workspace> 下的运行时根）
    #   all        = 现状行为（默认，保持既有调用兼容）
    parser.add_argument(
        "--scope",
        choices=("repo", "cross-root", "all"),
        default="all",
        help="Reference scope to audit (default: all).",
    )
    args = parser.parse_args()

    root, ws_root = resolve_root(args.repo_root)

    missing = {}
    absolute = {}
    checked = 0
    placeholders = 0

    files = collect_files(root)

    for f in files:

        text = f.read_text(encoding="utf-8", errors="replace")
        rel = str(f.relative_to(ws_root))

        # 显式相对引用（./x）以文件目录为基准解析（P60 §5.3）
        for m in (DOT_REL_RE.finditer(text)
                  if args.scope != "cross-root" else ()):

            tok = m.group(0).rstrip(".,;:)`'\"*")

            if "{" in tok or "*" in tok or "$" in tok or "<" in tok:
                placeholders += 1
                continue

            if tok in FALSE_POSITIVES or tok in EXAMPLE_ONLY:
                continue

            checked += 1

            if not (f.parent / tok).resolve().exists():
                missing.setdefault(tok, set()).add(rel)

        for m in PATH_RE.finditer(text):

            raw_tok = m.group(0)
            tok = raw_tok.rstrip(".,;:)`'\"*")

            after = text[m.end():m.end() + 1]

            if "<" in after or after == "{":
                placeholders += 1
                continue

            # 被 rstrip 剥掉的尾部 '*' 仍是通配符占位符older
            # （如 `rfc\RFC-*`）。检查剥离前的原始 token。
            if (
                "{" in tok or "*" in raw_tok or "$" in tok or "<" in tok
            ):
                placeholders += 1
                continue

            if tok in FALSE_POSITIVES:
                continue

            if tok in EXAMPLE_ONLY:
                continue

            if re.match(r"[A-Za-z]:", tok):

                if "://" in tok:
                    continue

                # 自引用绝对路径：描述 ai-system 自身结构的文档
                # （如统计 D:/workspace/ai-workspace/ai-system/rfc 下的
                # RFC 数量）。这些指向仓库根自身，不是外部环境——
                # 按前缀匹配跳过，不用 target.exists()：Windows 风格
                # 绝对路径在 Linux CI checkout 上永不存在，但前缀本身
                # 已证明它引用仓库自身树（非外部环境）。
                root_norm = str(root).replace("\\", "/").rstrip("/")
                tok_norm = tok.replace("\\", "/").rstrip("/")
                if tok_norm == root_norm or tok_norm.startswith(root_norm + "/"):
                    continue

                if "config/environments" not in rel.replace("\\", "/"):
                    absolute.setdefault(tok, set()).add(rel)

                continue

            if tok.startswith("../"):

                if args.scope == "cross-root":
                    continue

                checked += 1

                if not (f.parent / tok).resolve().exists():
                    missing.setdefault(tok, set()).add(rel)

                continue

            checked += 1

            candidates = [root / tok, ws_root / tok]

            if tok.startswith("ai-system/"):
                # `ai-system/X` 双形态解析：workspace 部署（WS/ai-system/X）与
                # CI checkout（仓库根即 ai-system → AIS/X）都可达；
                # 裸 `ai-system/`（目录引用）→ AIS 自身。
                candidates = [
                    root / tok[len("ai-system/"):],
                    ws_root / tok,
                ]

            if not any(c.exists() for c in candidates):
                if is_runtime_reference(tok):
                    continue
                # P112：顶层目录不在仓库内 = 跨根引用（运行时根），按 scope 归属
                cross_root = not (root / tok.split("/", 1)[0]).exists()
                if args.scope == "repo" and cross_root:
                    continue
                if args.scope == "cross-root" and not cross_root:
                    continue
                missing.setdefault(tok, set()).add(rel)

        for m in (RETIRED_LAYOUT_RE.finditer(text)
                  if args.scope != "cross-root" else ()):

            tok = m.group(0).rstrip(".,;:)`'\"*")

            if "{" in tok or "*" in tok or "$" in tok or "<" in tok:
                placeholders += 1
                continue

            if tok in FALSE_POSITIVES or tok in EXAMPLE_ONLY:
                continue

            top = tok.split("/", 1)[0]

            if (root / top).exists():
                # 目录真实存在 → 不是退役布局，交给 PATH_RE 正常审计。
                continue

            checked += 1
            missing.setdefault(tok, set()).add(rel)

    for target, source in (reports_markdown_link_errors(root)
                           if args.scope != "cross-root" else ()):
        checked += 1
        missing.setdefault(target, set()).add(source)

    debt = {t: s for t, s in missing.items() if t in KNOWN_PLACEHOLDER_DEBT}
    broken = {t: s for t, s in missing.items() if t not in KNOWN_PLACEHOLDER_DEBT}

    print(
        f"files={len(files)} refs_checked={checked} "
        f"placeholders={placeholders} known_debt={len(debt)} "
        f"scope={args.scope}"
    )

    print()
    print(f"BROKEN ({len(broken)}):")

    for tok in sorted(broken):

        print(f"  {tok}")

        for src in sorted(broken[tok]):
            print(f"      <- {src}")

    print()
    print(f"ABSOLUTE OUTSIDE environments ({len(absolute)}):")

    for tok in sorted(absolute):

        print(f"  {tok}")

        for src in sorted(absolute[tok]):
            print(f"      <- {src}")

    if broken or absolute:
        sys.exit(1)

    print()
    print("OK: no broken path dependencies")


if __name__ == "__main__":
    main()
