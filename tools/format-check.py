#!/usr/bin/env python3
r"""develop 代码格式与规范泄漏自检（A 层，2026-09-02）。

env 决策（卸载 google-java-format / 停用 pi-lens Java formatter）后，
人工自检升级为脚本辅助自检。纯 python3、无 JDK/Maven 依赖（绕开编译
环境阻断），检查 ai-system 已立规范的可机械判定项。

检查项（FAIL=必须修复，WARN=建议人工核验）：
1. 单行 Javadoc（`/** xxx */`）→ FAIL（documentation.md → Javadoc Format）
2. 中文/Unicode 方法名 → FAIL（testing.md → Naming / documentation.md → Identifiers）
3. 注释内任务编号泄漏（`（T-001）` / T-00x 出现在注释行）→ FAIL（Comment Content）
4. `Map<String, Object>` + `.put("` 手工组装（疑似消息体 payload）→ WARN
   （rocketmq-conventions §4.1，启发式：方法内 Map 后连续 put）
5. 4 空格缩进比例偏低（启发式，阈值宽容）→ WARN
6. `--check-commit`：最近提交 subject 含任务编号时必须为 `<type>(<scope>): T-\d{3}`
   格式，否则 FAIL（Commit Content → governance/standards/common/commit-content.md）
23. 结构相似重复实现（L1，参考 dupehound 方法论——规范化骨架 + 相似度；仅 --changed 增量模式）：
   改动文件函数做规范化骨架（标识符→$ID、字面量→$LIT），与全树函数集对比，
   相似度 ≥ DUP_SIM_THRESHOLD 且 token ≥ DUP_MIN_TOKENS → WARN（疑似重复实现，建议复用）。
   检查项契约（扩展性）：新增检查 = 独立函数（入参/出参见 check_duplicates）+ docstring 一行
   + 单测；跨文件/全树类检查与 per-file 检查（check_file）分离，均在 main() 统一接线。
   quality-gates 容器扩展：gates.develop 注册表（config/main-chain-capabilities.yaml）
   加条目即可挂新工具门禁（dupehound 类），统一 --changed 增量语义与 exit 0/1/2（+3 ENV）。

用法：
    python3 tools/format-check.py <src-dir> [--check-commit]
    python3 tools/format-check.py . --check-commit   # 含最近提交 subject 检查
exit code: 0=PASS  1=WARN  2=FAIL
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

CJK = re.compile(r"[\u4e00-\u9fff]")
# 说明（t98）：此处 CJK 仅作「布尔存在性」用于方法名/日志串规则（CJK.search），
# 不是 CJK 占比度量，与 tools/text_metrics.cjk_ratio 不可互换（替换会改变规则语义），故保留。
ONE_LINE_JAVADOC = re.compile(r"/\*\*[^*]*\*/")          # 同行闭合的单行 Javadoc 块
METHOD_SIG = re.compile(
    r"(?:public|protected|private)\s+[\w<>\[\],\s]+\s+([^\s(]+)\s*\("  # 方法名 token
)
TASK_REF = re.compile(r"T-\d{3}")                              # T-001 等
BRACELESS_CTRL = re.compile(
    r"^\s*(?:(?:if|for|while)\s*\([^)]*\)|else)\s*(?!\{|if\b|$)[^{;]*;"
)
VALUE_ANNOT = re.compile(r'@Value\("\$\{([^"{}:]+)(?::([^"}]*))?\}"\)')
VALUE_FIELD_INIT = re.compile(r'(?:private|public|protected)\s+[^;=]+\s*=\s*[^;]+;')
VALUE_FIELD_DECL = re.compile(r'(?:private|public|protected)\s+[^;]+;')
MAP_DECL = re.compile(r"Map<String,\s*Object>\s+\w+\s*=\s*new\s+HashMap<>\(\)")
PUT_REF = re.compile(r'\.put\("')
COMMIT_TASK_PREFIX = re.compile(r"^(feat|fix|docs|style|refactor|perf|test|chore|ci|revert)\([^)]*\):\s*T-\d{3}")

# P62（2026-09-23）：任务分支上的提交必须带任务级 T-<id>。
# 分支名是**已被治理冻结**的机器判据 —— 原实现只能从消息本身猜"是否属任务"，
# 因此"缺 T-"这一类永远拦不住（标准↔实践↔门禁三方不一致）。
TASK_BRANCH_RE = re.compile(r"^(?:cc\d{8}_|task/|bugfix/)")
COMMIT_TASK_ENFORCED_TYPES = {"feat", "fix", "refactor", "perf", "test"}
COMMIT_TYPE_RE = re.compile(r"^([a-z]+)")
# 第 7 项：方法显式访问修饰符检查的辅助正则
#   1) 顶层类型声明（见 check_file：仅在 depth==0 时识别，支持 public/abstract/final 前缀；
#      不要求同行 `{`——兼容跨行声明（`public class X\n implements Y {`）
TYPE_DECL_RE = re.compile(
    r"^(?:(?:public|protected|private)\s+)?(?:(?:abstract|final)\s+)?(class|interface|enum|@interface)\b(?:\s.*)?$"
)
#   2) 无访问修饰词的方法声明行：行首非修饰词/注解/控制流/`(`/`=` 等，
#      且形如「<返回类型> <方法名>(…​…) {」——类型段不含 `=`（排除赋值行/字段），
#      名字后紧跟 `(`（排除构造器/单 token 调用/`x.y(`）。
METHOD_NO_MOD_RE = re.compile(
    r"^(?!(?:public|protected|private|static|final|abstract|synchronized|native|default)\s+"
    r"|@|return\b|if\b|for\b|while\b|switch\b|catch\b|throw\b|new\b|break\b|continue\b|else\b|try\b"
    r"|[({})=;?:,])"
    r"(?P<ret>\S[\w<>\[\], .]*?)\s+(?P<name>\w+)\s*\([^;{]*\)[^{;]*(?:\{\s*)?(?://.*)?$"
)
# 生产日志消息：error/warn 必须英文（documentation.md → Log Content）；info 提示
# log.error( "中文" ) / log.warn( "中文" )
LOG_CJK_ERROR = re.compile(r"log\.(error|warn)\(\s*\"[^\"]*[\u4e00-\u9fff]")
LOG_CJK_INFO = re.compile(r"log\.(info|debug)\(\s*\"[^\"]*[\u4e00-\u9fff]")

# 第 10-12 项（java-alibaba.md §String / §Log / §Exception）
STR_EQ_LITERAL = re.compile(r'["\'][\w\s.?!:;+=/\\-]+["\']\s*(?:==|!=)\s*["\']|(?:==|!=)\s*["\'][^"\'\n]*["\']')
LOG_FORBIDDEN = re.compile(r'\.printStackTrace\(\)|System\.out\.println\(')
THROWS_EXCEPTION = re.compile(r'\bthrows\s+Exception\b')

# 第 13-15 项（java-alibaba.md §Optional / §Date / §Thread）
OPTIONAL_FIELD = re.compile(r'(?:private|public|protected|static|final|\s)+Optional<[^>]+>\s+\w+\s*[;=]')
OPTIONAL_PARAM = re.compile(r'\([^)]*\bOptional<[^>]+>\s+\w+')
LEGACY_DATE = re.compile(r'java\.util\.Date|java\.util\.Calendar|(?<![A-Za-z])Calendar\b|new\s+Date\s*\(|SimpleDateFormat|(?<![A-Za-z])Date\b')
NEW_THREAD = re.compile(r'new\s+Thread\s*\(')

# 第 16-17 项（java-alibaba.md §Config / §Collection）
HARDCODE_URL = re.compile(r'(?:=\s*|return\s+|\bput\s*\(|\bset[A-Z]\w*\s*\(\s*"[^"]*"?\s*,\s*)"https?://[^"]*"')
HARDCODE_SECRET = re.compile(r'(?:=\s*|return\s+|\bput\s*\(|\bset[A-Z]\w*\s*\(\s*"[^"]*"?\s*,\s*)"(?=[^"]*?(?:token|secret|password|api[_-]?key|access[_-]?key))[^"$<]{4,}"')
COLL_METHOD_RE = re.compile(r'^\s*(?:public|protected|private|static|final|default|synchronized|\s)+'
                            r'(?:(?:List|Map|Set|Collection|Queue|Deque|Iterable|Stream)\b[^;(]*)\([^)]*\)\s*\{')

# 第 18-19 项（魔法值：裸字符串比较/switch、大数字字面量）
MAGIC_STR_RE = re.compile(r'\.equals\s*\(\s*"[A-Za-z_][A-Za-z0-9_]{2,}"'
                          r'|\bswitch\s*\(\s*[^)]*\s*\)\s*\{\s*case\s*"[A-Za-z_][A-Za-z0-9_]{2,}"')
MAGIC_NUM_RE = re.compile(r'(?<![\w.])([1-9][0-9]{3,})(?![\w.])')

# 第 20-21 项（java-alibaba.md §Lombok / §MQ）
LOMBOK_ANNOT_RE = re.compile(r'^\s*@(Data|Getter|Setter|Builder|Value|NoArgsConstructor|RequiredArgsConstructor)\b')
MANUAL_GETTER_RE = re.compile(r'^\s*public\s+[\w<>\[\],. ]+\s+(get[A-Z]\w*)\s*\(\s*\)\s*\{\s*return\s+\w+\s*;')
MANUAL_SETTER_RE = re.compile(r'^\s*public\s+void\s+(set[A-Z]\w*)\s*\(([^)]*)\)\s*\{\s*this\.\w+\s*=\s*\w+\s*;')
JSONOBJECT_NEW_RE = re.compile(r'\bnew\s+JSONObject\s*\(')
NESTED_STREAM_RE = re.compile(r'\.stream\(\)')

# ---- 第 23 项：结构相似重复实现（L1）----
# 参考 dupehound 方法论：规范化（blinding）→ 相似度。纯 python3 无外部依赖。
# 阈值/开关为模块常量（可调，校准基准：dupehound 在 resource-manager 的 24 clusters）。
DUP_SIM_THRESHOLD = 0.85     # 规范化骨架相似度阈值（WARN 触发）
DUP_MIN_TOKENS = 15          # 低于该 token 数的方法不参与（getter/setter 单语句样板 ~8-13 token 天然滤除）
DUP_JAVA_TOK = re.compile(r"[A-Za-z_$][\w$]*|\d+(?:\.\d+)?|\"[^\"]*\"|'[^']*'|\S")
DUP_KEEP = frozenset((
    "public", "private", "protected", "static", "final", "return", "if", "else",
    "for", "while", "switch", "case", "break", "continue", "new", "try", "catch",
    "finally", "throw", "throws", "class", "interface", "enum", "void", "int",
    "long", "double", "float", "boolean", "char", "byte", "short", "this", "null",
    "true", "false", "extends", "implements", "package", "import", "synchronized",
    "instanceof", "abstract", "default", "assert", "do", "super", "return"))
DUP_METHOD_DECL = re.compile(
    r"^(?:(?:public|protected|private|static|final|abstract|synchronized|default|native)\s+)"
    r"(?:[\w<>\[\],.\s]+)\s+([A-Za-z_$][\w$]*)\s*\([^;{}]*\)\s*(?:throws\s+[\w.,\s]+)?\s*\{")
# 平凡 getter/setter 单语句体（`{ return x; }` / `{ this.x = y; }`）——样板噪音，不参与重复检测
# （Lombok 场景由第 20 项另检；dupehound 靠 min-tokens 天然滤除，此处显式排除）
DUP_ACCESSOR_BODY = re.compile(
    r"\{\s*(?:this\.\w+\s*=\s*[^;]+;|return\s+(?:this\.)?\w+\s*;)\s*\}")


def _norm_tokens(src):
    """规范化 token 流：标识符→$ID、字面量→$LIT、保留关键字/运算符/结构符号。"""
    out = []
    for t in DUP_JAVA_TOK.findall(src):
        if t[0].isalpha() or t[0] in "_$":
            out.append(t if t in DUP_KEEP else "$ID")
        elif t[0].isdigit() or t[0] in "\"'":
            out.append("$LIT")
        else:
            out.append(t)
    return out


def _extract_functions(src):
    """轻量方法提取：行级识别声明 + 括号配对取体。返回 [(name, start_line, norm_tokens)]。
    大写开头方法名（构造器）跳过——构造器跨类同名，骨架对比会误报。"""
    lines = src.splitlines()
    funcs = []
    in_method = False
    depth = 0
    buf = []
    name = ""
    start = 0
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if not in_method:
            m = DUP_METHOD_DECL.match(s)
            if m and not m.group(1)[0].isupper():
                in_method = True
                name = m.group(1)
                start = i
                buf = [ln]
                depth = s.count("{") - s.count("}")
                if depth <= 0:  # 单行方法 `{ ... }`
                    funcs.append((name, start, _norm_tokens("\n".join(buf))))
                    in_method = False
            continue
        buf.append(ln)
        depth += s.count("{") - s.count("}")
        if depth <= 0:
            body = "\n".join(buf)
            # 平凡 getter/setter 排除：去掉注释后，体部仅 `{ return x; }` / `{ this.x = y; }`
            if not DUP_ACCESSOR_BODY.search(re.sub(r"//[^\n]*|/\*.*?\*/", "", body, flags=re.S)):
                funcs.append((name, start, _norm_tokens(body)))
            in_method = False
    return funcs


def check_duplicates(root, changed_files, findings):
    """第 23 项：结构相似重复实现（L1，仅 --changed 增量模式，存量豁免）。

    契约（扩展性）：入参 (root, changed_files, findings)——root=扫描根，
    changed_files=本 change 的 .java 绝对路径列表（None 时跳过=全量模式不做重复检查，
    避免存量债噪音）；出参：WARN 追加进 findings。阈值常量 DUP_SIM_THRESHOLD /
    DUP_MIN_TOKENS 模块级可调。

    改动文件函数 vs 全树函数集：规范化骨架相似度 ≥ 阈值 → WARN（疑似重复实现，建议复用）。
    """
    if not changed_files:
        return
    import difflib
    root_res = Path(root).resolve()
    index = {}
    for p in root_res.rglob("*.java"):
        if "/target/" in str(p).replace("\\", "/") or "/.git/" in str(p).replace("\\", "/"):
            continue
        try:
            index[p.resolve()] = _extract_functions(p.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            continue
    reported = set()
    for cp in sorted(changed_files):
        cpath = Path(cp).resolve()
        for name, start, toks in index.get(cpath, []):
            if len(toks) < DUP_MIN_TOKENS:
                continue
            best, best_sim = None, 0.0
            for op, ofuncs in index.items():
                for oname, ostart, otoks in ofuncs:
                    # 排除「同一函数自身」；允许同文件其他方法（RedisUtil execute 样板为文件内重复）
                    if op == cpath and oname == name and ostart == start:
                        continue
                    if len(otoks) < DUP_MIN_TOKENS:
                        continue
                    sim = difflib.SequenceMatcher(None, toks, otoks).ratio()
                    if sim > best_sim:
                        best_sim, best = sim, (op, oname, ostart)
            if best and best_sim >= DUP_SIM_THRESHOLD:
                key = (str(cp), start, name)
                if key in reported:
                    continue
                reported.add(key)
                bpath, bname, bline = best
                rel = str(cpath).replace(str(root_res), "").lstrip("\\/")
                brel = str(bpath).replace(str(root_res), "").lstrip("\\/")
                findings.append(
                    ("WARN",
                     f"结构近似既有函数（疑似重复实现，建议复用，P49/karpathy）: "
                     f"{rel}:{start} {name} ≈ {brel}:{bline} {bname}（相似度 {best_sim:.2f}）"))


def _is_comment_line(line: str) -> bool:
    s = line.strip()
    return s.startswith(("//", "/*", "*", "/**", "*/"))


def check_file(path: Path, findings):
    """对单个 .java 文件执行可机械判定的检查，结果并入 findings。"""
    src = path.read_text(encoding="utf-8", errors="replace")
    lines = src.splitlines()

    # 1. 单行 Javadoc
    for i, ln in enumerate(lines, 1):
        if ONE_LINE_JAVADOC.search(ln):
            findings.append(("FAIL", f"单行 Javadoc（应多行块，documentation.md）: {path}:{i}"))

    # 2. 中文/Unicode 方法名
    for i, ln in enumerate(lines, 1):
        m = METHOD_SIG.search(ln)
        if m and CJK.search(m.group(1)):
            findings.append(("FAIL", f"中文方法名「{m.group(1)}」（testing.md Naming）: {path}:{i}"))

    # 3. 注释内任务编号泄漏
    for i, ln in enumerate(lines, 1):
        if TASK_REF.search(ln) and (_is_comment_line(ln) or "（T-" in ln):
            findings.append(("FAIL", f"注释内任务编号泄漏（Comment Content）: {path}:{i}"))

    # 4. Map 手工组装 payload（启发式 WARN：仅 main 代码——test 中 Map 常为参数构造合法；
    #    Map<String,Object> 声明后 20 行内 ≥2 次 put 提示消息体场景）
    _is_main = "/test/" not in str(path).replace("\\", "/")
    if _is_main:
        for m in MAP_DECL.finditer(src):
            tail = src[m.end():m.end() + 1200]
            if len(PUT_REF.findall(tail)) >= 2:
                line_no = src[:m.start()].count("\n") + 1
                findings.append(("WARN", f"Map 手工组装 payload（§4.1 建议强类型对象）: {path}:{line_no}"))

    # 5. 4 空格缩进比例（启发式：忽略空行/注释行/制表符行）
    non_meet = total = 0
    for ln in lines:
        if not ln.strip() or _is_comment_line(ln) or ln.startswith("\t"):
            continue
        lead = len(ln) - len(ln.lstrip(" "))
        if lead % 4 != 0:
            non_meet += 1
        total += 1
    if total and non_meet / total > 0.15:
        findings.append(("WARN", f"缩进非 4 空格比例 {non_meet}/{total}（启发式，建议人工核验）: {path}"))

    # 6. 生产日志消息语言（error/warn 英文强制；info 提示）
    for i, ln in enumerate(lines, 1):
        if LOG_CJK_ERROR.search(ln):
            findings.append(("FAIL", f"日志消息含中文（error/warn 须英文，Log Content）: {path}:{i}"))
        elif LOG_CJK_INFO.search(ln):
            findings.append(("WARN", f"日志消息含中文（新写代码 info 建议英文）: {path}:{i}"))

    # 7. 方法显式访问修饰符（java-alibaba.md §Visibility；启发式 WARN，仅 main 代码——
    #    JUnit 测试方法有 package-private 存量习惯，另行规范）
    #    类/枚举体内方法声明必须带 public/protected/private；接口体（隐式 public）与
    #    构造器/字段/表达式不检查。误报宁可漏：行级启发 + 注释/含=行排除。
    if _is_main:
        depth = 0
        type_stack = []  # 顶层类型声明栈（'class'/'interface'/'enum'）
        pushed_now = False
        for i, ln in enumerate(lines, 1):
            s = ln.strip()
            if not s or _is_comment_line(s):
                continue
            if depth == 0:
                dt = TYPE_DECL_RE.match(s)
                if dt:
                    type_stack.append(dt.group(1))
                    pushed_now = True  # 跨行声明（本行无 `{`）不得在本行被 depth 归零弹栈
            if type_stack and type_stack[-1] not in ("interface", "@interface"):
                mm = METHOD_NO_MOD_RE.match(s)
                if mm:
                    # §Visibility 例外：同包测试直接调用的 helper 在 Javadoc 首行注明
                    # 「供同包测试直接调用」→ 豁免（合规通道，与规范一致）
                    # 索引注意：i 为 1-based 行号，lines 为 0-based；窗口 26 行覆盖
                    # 多行 Javadoc（含 @param）与上方注释块
                    exempted = any(
                        "供同包测试直接调用" in lines[j]
                        for j in range(max(0, i - 26), i - 1)
                    )
                    if not exempted:
                        findings.append(
                            ("WARN",
                             f"方法「{mm.group(2)}」缺少显式访问修饰符（§Visibility：默认 private，"
                             f"接口实现 public；同包测试直调须 Javadoc 注明）: {path}:{i}"))
            depth += s.count("{") - s.count("}")
            if depth <= 0 and not pushed_now:
                depth = 0
                if type_stack:
                    type_stack.pop()
            pushed_now = False

    # 8. @Value 配置字段（spring.md §Configuration Injection，启发式 WARN）：
    #    a) 双默认——占位符已带默认值仍给字段初始化（漂移源）
    #    b) 缺注释——@Value 字段无行尾注释（用途/默认/单位）
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        m = VALUE_ANNOT.search(s)
        if not m:
            continue
        field_j = None
        for j in range(i, min(i + 3, len(lines) + 1)):
            fl = lines[j - 1].strip() if j - 1 < len(lines) else ""
            if not fl:
                continue
            if VALUE_FIELD_DECL.search(fl):
                field_j = (j, fl)
                break
            if not fl.startswith(("@", "private", "public", "protected")):
                break
        if field_j is None:
            continue
        j, fl = field_j
        ctx = " ".join(lines[max(0, i - 4):j])
        dual_exempt = ("测试直构" in ctx) or ("兜底" in ctx)
        if VALUE_FIELD_INIT.search(fl) and not dual_exempt:
            findings.append(
                ("WARN",
                 f"@Value 已带默认值仍字段初始化（spring.md：占位符为唯一默认源，"
                 f"测试直构默认移测试侧）: {path}:{j}"))
        if ("//" not in lines[j - 1]) and ("/**" not in ctx) and ("/*" not in ctx):
            findings.append(
                ("WARN",
                 f"@Value 配置字段缺少注释说明（spring.md：用途/默认/单位）: {path}:{j}"))

    # 9. 单行无大括号控制语句（java-alibaba.md §Braces，启发式 WARN）：
    #    if/else/for/while 单语句必须带大括号（含 lambda 内）
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if BRACELESS_CTRL.search(s) and not s.rstrip().endswith("{") and not _is_comment_line(s):
            findings.append(
                ("WARN",
                 f"单行控制语句无大括号（§Braces：if/else/for/while 必须带 {{}}，含 lambda 内）: {path}:{i}"))

    # 10. 字符串字面量 == / != 比较（java-alibaba.md §String：Forbidden ==，须 Objects.equals）
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if STR_EQ_LITERAL.search(s) and not _is_comment_line(s):
            findings.append(
                ("WARN",
                 f"字符串 == / != 字面量比较（§String：用 Objects.equals/StringUtils.equals）: {path}:{i}"))

    # 11. 生产日志禁用写法（java-alibaba.md §Log：SLF4J，禁止 printStackTrace/System.out.println，仅 main）
    if _is_main:
        for i, ln in enumerate(lines, 1):
            if LOG_FORBIDDEN.search(ln) and not _is_comment_line(ln):
                findings.append(
                    ("WARN",
                     f"生产日志禁用（§Log：SLF4J；禁 printStackTrace/System.out.println）: {path}:{i}"))

    # 12. throws Exception（java-alibaba.md §Exception：生产须业务异常；test 类豁免）
    if _is_main:
        for i, ln in enumerate(lines, 1):
            if THROWS_EXCEPTION.search(ln) and not _is_comment_line(ln):
                findings.append(
                    ("WARN",
                     f"throws Exception（§Exception：须使用业务异常）: {path}:{i}"))

    # 13. Optional 字段/参数（java-alibaba.md §Optional：禁字段/参数，仅返回值）
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if _is_comment_line(s):
            continue
        if OPTIONAL_FIELD.search(s):
            findings.append(("WARN", f"Optional 作为字段（§Optional：仅用于返回值）: {path}:{i}"))
        if OPTIONAL_PARAM.search(s):
            findings.append(("WARN", f"Optional 作为方法参数（§Optional：仅用于返回值）: {path}:{i}"))

    # 14. 遗留日期 API（java-alibaba.md §Date：统一 java.time，禁 Date/Calendar/SimpleDateFormat）
    for i, ln in enumerate(lines, 1):
        if LEGACY_DATE.search(ln) and not _is_comment_line(ln):
            findings.append(("WARN", f"遗留日期 API（§Date：统一 java.time；禁 Date/Calendar/SimpleDateFormat）: {path}:{i}"))

    # 15. new Thread()（java-alibaba.md §Thread：须用线程池）
    for i, ln in enumerate(lines, 1):
        if NEW_THREAD.search(ln) and not _is_comment_line(ln):
            findings.append(("WARN", f"new Thread()（§Thread：须使用线程池）: {path}:{i}"))

    # 16. 硬编码 URL/Secret（java-alibaba.md §Config：禁硬编码，须外部化）
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if _is_comment_line(s):
            continue
        if HARDCODE_URL.search(s):
            findings.append(("WARN", f"硬编码 URL（§Config：须外部化到配置）: {path}:{i}"))
        elif HARDCODE_SECRET.search(s):
            findings.append(("WARN", f"硬编码密钥（§Config：Token/Secret 须外部化）: {path}:{i}"))

    # 17. 集合方法返回 null（java-alibaba.md §Collection：返回空集合，禁 null）
    depth = 0
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if _is_comment_line(s):
            continue
        if depth == 0 and COLL_METHOD_RE.match(s):
            depth = 1
            continue
        if depth > 0:
            if re.search(r'\breturn\s+null\s*;', s):
                findings.append(("WARN", f"集合方法返回 null（§Collection：返回空集合）: {path}:{i}"))
            if depth <= 0:
                depth = 0

    # 18. 魔法字符串（java-alibaba.md §String 延伸：裸字符串 equals/switch-case，须提命名常量）
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if _is_comment_line(s):
            continue
        if MAGIC_STR_RE.search(s):
            findings.append(("WARN", f"魔法字符串（裸字符串 equals/switch-case，建议提命名常量）: {path}:{i}"))

    # 19. 魔法数字（4+ 位裸数字字面量；常量声明/@Value/注解行排除）
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if _is_comment_line(s) or re.match(r'(?:private|public|protected|static|final|@Value|@[A-Za-z]+)', s):
            continue
        m = MAGIC_NUM_RE.search(s)
        if m:
            findings.append(("WARN", f"魔法数字 {m.group(1)}（建议提命名常量）: {path}:{i}"))

    # 20. Lombok 无意义 getter/setter（java-alibaba.md §Lombok：Prefer @Data；禁无意义手动 getter/setter）
    # R2 修复：原实现「行首 `}` 即重置」—— 类内**任意**内部块收尾（if/for/匿名类）
    # 都会提前关闭 Lombok 判定，使注解之后的 getter/setter 仍被误报。
    # 现按**花括号深度**判定：仅在深度回到 0（类结束）时重置。
    lombok_on = False
    depth = 0
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if _is_comment_line(s):
            continue
        if LOMBOK_ANNOT_RE.match(s):
            lombok_on = True
        elif not lombok_on:
            m = MANUAL_GETTER_RE.match(s)
            if m:
                findings.append(("WARN", f"无意义 getter {m.group(1)}（§Lombok：用 @Data/@Getter 或省略）: {path}:{i}"))
            m2 = MANUAL_SETTER_RE.match(s)
            if m2:
                findings.append(("WARN", f"无意义 setter {m2.group(1)}（§Lombok：用 @Data/@Setter 或省略）: {path}:{i}"))

        # 仅在**深度由 >0 回到 0**（类/块收尾）时重置：注解与 `class X {` 分处两行
        # 是主流写法，此处不得提前清零；而类内任意内部块收尾也不应关闭判定。
        new_depth = depth + s.count('{') - s.count('}')
        if depth > 0 and new_depth <= 0:
            lombok_on = False
        depth = new_depth

    # 21. JSONObject 组装（java-alibaba.md §MQ：Typed VOs；禁 JSONObject 组装消息）
    for i, ln in enumerate(lines, 1):
        if JSONOBJECT_NEW_RE.search(ln) and not _is_comment_line(ln):
            findings.append(("WARN", f"JSONObject 组装（§MQ：组装消息须 Typed VO；HTTP 组装可忽略）: {path}:{i}"))

    # 22. 复杂嵌套 Stream（java-alibaba.md §Stream：Use judiciously；禁复杂嵌套流）
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if _is_comment_line(s):
            continue
        if len(NESTED_STREAM_RE.findall(s)) >= 2:
            findings.append(("WARN", f"嵌套 Stream（§Stream：禁复杂嵌套流，拆步骤/中间集合）: {path}:{i}"))


def _changed_java_files(src_dir):
    """git status 驱动的本 change 改动 .java 文件（develop 完成时语义）。

    非 git 仓 / git 不可用 → None（调用方回退全量）。
    """
    try:
        top = subprocess.check_output(
            ["git", "-C", str(src_dir), "rev-parse", "--show-toplevel"],
            text=True,
        ).strip()
        # -uall：--porcelain 默认把**未跟踪目录**折叠成单条目录条目
        # （`?? newmod/`），随后按 .java 后缀过滤会把它整条丢弃 ——
        # 导致全新目录中的 .java 完全逃过 --changed 门禁。展开为逐文件条目。
        #
        # -z（B2-03）：`-z` 输出**原始字节**，无 C-style 引号/转义。
        # 非 `-z` 时 git 会把含空格 / 双引号 / 反斜杠 / 制表符的路径整体加引号
        # 并转义（`"src/含\\反斜杠.java"`），`line[3:]` 得到的不是路径 ——
        # 那些 .java 会被**静默丢弃**，完全逃过门禁。`.strip('"')` 只能还原
        # 「含空格」一类，反斜杠/引号/制表符仍带转义。故不用打补丁，直接用 -z。
        out = subprocess.check_output(
            ["git", "-C", top, "status", "--porcelain", "-uall", "-z"]
        )
        base = Path(src_dir).resolve()
        top = Path(top).resolve()
        res = []
        fields = out.split(b"\0")
        i = 0
        while i < len(fields):
            fld = fields[i]
            i += 1
            if len(fld) < 4:
                continue
            xy = fld[:2].decode("ascii", "replace")
            entry = os.fsdecode(fld[3:])         # 原始字节，fsdecode 兼容任意字节
            if "R" in xy or "C" in xy:
                # -z 下 rename/copy 为**两个字段**：本字段是**新路径**，
                # 紧随其后的字段是**旧路径**。旧路径必须被消费掉，否则会被
                # 当成状态行切片（[3:]）当成另一个条目。
                i += 1
            p = (top / entry).resolve()
            # p.exists() 同时排除 deleted —— 文件已不存在，不进入检查对象
            if p.suffix == ".java" and p.exists() and base in p.parents:
                res.append(p)
        return res
    except Exception:
        return None


def _current_branch(root):
    """当前分支名（判定“是否任务提交”的唯一机器判据，P62）。失败返回空串。"""

    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"], text=True, cwd=str(root)
        ).strip()
    except Exception:
        return ""


def _missing_task_id(subject, branch):
    """任务分支上的强制型提交是否缺 T-<id>（merge 与治理类豁免）。"""

    if not branch or not TASK_BRANCH_RE.match(branch):
        return False
    if subject.startswith("Merge "):
        return False
    m = COMMIT_TYPE_RE.match(subject)
    if not m or m.group(1) not in COMMIT_TASK_ENFORCED_TYPES:
        return False
    return not COMMIT_TASK_PREFIX.match(subject)


def main(argv=None):
    ap = argparse.ArgumentParser(description="develop 格式与规范泄漏自检（A 层）")
    ap.add_argument("src_dir", nargs="?", default=".", help="Java 源目录（默认 .）")
    ap.add_argument("--changed", action="store_true",
                    help="仅查本 change（git status）改动的 .java，排除存量债噪音")
    ap.add_argument("--check-commit", action="store_true", help="额外检查最近提交 subject")
    ap.add_argument("--json", action="store_true",
                    help="Gate Result Contract：stdout 仅输出结构化结果"
                         "（gate/stage/outcome/facts/diagnostics）；人类可读输出改道 stderr")
    args = ap.parse_args(argv)

    # Gate Result Contract V1（frozen）：exit code 是进程通信机制，不是 Result Contract。
    # 判定依据只在 facts（Runner 可依赖），逐条明细只在 diagnostics（仅审计，Runner 不得依赖）。
    # 硬约束：stage 与 outcome 正交；本 gate 不产生 unclassified（4/4 路径可确定归类）。
    # 不改检查规则、不改 exit 语义 —— 仅新增出口。
    human = sys.stderr if args.json else sys.stdout

    def finish(stage, outcome, facts, diagnostics, code):
        if args.json:
            print(json.dumps({"gate": "format-check", "stage": stage, "outcome": outcome,
                              "facts": facts, "diagnostics": diagnostics},
                             ensure_ascii=False))
        return code

    root = Path(args.src_dir)
    if not root.is_dir():
        print(f"format-check: ERROR — 源目录不存在: {root}", file=sys.stderr)
        return finish("input", "failed", {}, {"error": f"源目录不存在: {root}"}, 2)

    files = None
    no_java_changes = False
    if args.changed:
        files = _changed_java_files(root)
        if files is None:
            print("format-check: WARN — 非 git 仓，回退全量扫描", file=sys.stderr)
        elif not files:
            # ISSUE-20261018-01：0 个改动 .java 只应豁免 **Java 格式** leg，
            # 不得连同 --check-commit 一起早退（提交后工作树干净 = 本 change
            # 无改动 .java，恰是提交 leg 必须校验该提交的时刻）。
            no_java_changes = True
            message = ("format-check: NOT-APPLICABLE（本 change 无改动 .java："
                       "Java 格式 leg 不适用")
            if args.check_commit:
                message += "；提交 leg 仍执行"
            print(message + "）", file=human)

    findings = []
    if not no_java_changes:
        if files is not None:
            for p in sorted(files):
                check_file(p, findings)
            check_duplicates(root, files, findings)   # 第 23 项：仅 --changed 增量模式
        else:
            for p in sorted(root.rglob("*.java")):
                check_file(p, findings)

    if args.check_commit:
        try:
            subj = subprocess.check_output(
                ["git", "log", "-1", "--format=%s"], text=True, cwd=str(root)
            ).strip()
            branch = _current_branch(root)
            if "T-" in subj and not COMMIT_TASK_PREFIX.match(subj):
                findings.append(("FAIL",
                                 f"最近提交 subject 含任务编号但不符合 type(scope): T-xxx 格式"
                                 f"（commit-content.md）: {subj}"))
            elif _missing_task_id(subj, branch):
                findings.append(("FAIL",
                                 f"任务分支 [{branch}] 上的任务提交缺 T-<id>"
                                 f"（commit-content.md §Task-branch rule）: {subj}"))
        except Exception as exc:
            # fail loud：无法判定提交 subject 时必须可见（非 git/无 git 同理），
            # 否则"提交约定"这条门禁在异常环境下静默失效。
            findings.append(("WARN",
                             f"--check-commit 无法检查最近提交（{exc}）："
                             f"提交 subject 约定未校验"))

    if no_java_changes and not findings:
        # facts 形状保持 Gate Result Contract V1 冻结口径：仅 changed。
        return finish("check", "not-applicable", {"changed": 0}, {}, 0)

    if not findings:
        print("format-check: PASS（无格式/规范泄漏）", file=human)
        return finish("check", "passed", {"FAIL": 0, "WARN": 0}, {}, 0)

    n_fail = sum(1 for s, _ in findings if s == "FAIL")
    n_warn = sum(1 for s, _ in findings if s == "WARN")
    has_fail = n_fail > 0
    has_warn = n_warn > 0
    for sev, msg in findings:
        print(f"[{sev}] {msg}", file=human)
    print(f"format-check: {'FAIL' if has_fail else 'WARN' if has_warn else 'PASS'} "
          f"（FAIL={n_fail} WARN={n_warn}）", file=human)
    return finish(
        "check",
        "failed" if has_fail else "warned" if has_warn else "passed",
        {"FAIL": n_fail, "WARN": n_warn},
        {"findings": [{"severity": s, "message": m} for s, m in findings]},
        2 if has_fail else (1 if has_warn else 0),
    )


if __name__ == "__main__":
    sys.exit(main())