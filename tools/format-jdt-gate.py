#!/usr/bin/env python3
r"""C2 eclipse JDT formatter 干跑门禁（机器环境感知版，2026-09-02）。

对指定 Java 源目录执行 eclipse JDT formatter 干跑（不写盘），校验代码是否
与 eclipse-format.xml profile（tab=4 space）一致。该 profile 为 **IDEA 风格族导出**
（eclipse jdt 设定），**但参数表语义与 IDEA 不同**：`alignment_for_arguments_in_method_invocation=0`
表「不折行」，手工折的参数会被合并且可**越过 `lineSplit=120`**；`join_wrapped_lines=false`
仅覆盖二元/条件表达式。故本门禁保证的是「与 profile 一致」，**不保证行 ≤ 120**
（详见报告 reports/proposals/P65-C2-PROFILE-SEMANTICS.md）。不改业务仓。

环境策略（按用户需求）：
- JDK 可用性：**自动探测**（JAVA_HOME → ~/.jdks/* → PATH → /usr/lib/jvm/*），
  也接受 `--java <path>` **用户提供**；
- 组件（jdt.core + org.eclipse.text jar、wrapper 编译产物）缺时：
  **交互授权** = [S]etup（下载 jar + javac 编译）/ [p]rovide（提供 jar/javac 路径）
  / [s]kip（跳过本次）/ [a]bort；
- 无 TTY / `--batch`：无法交互 → 跳过仅凭 `--skip` 显式声明，否则 exit 3；
- 配置持久化到机器级 `~/.config/ai-system/env.yaml`（runtime.jdt.*，本工具即 consumer）：
  java / jdt-jar / text-jar / build-dir；首次配置后无需再探测。

退出码：0=PASS（全部一致） 1=WARN（差异 ≤5 文件） 2=FAIL（差异 >5 文件）
        3=ENV 不可用（且未显式跳过）

用法：
    python3 tools/format-jdt-gate.py <src_dir> [--batch] [--json] [--skip]
                                   [--changed] [--apply] [--files-list …]
                                   [--ignore-file …] [--xml …] [--java …] [--jar …]
exit code: 0=PASS  1=WARN  2=FAIL  3=ENV/用法错误
--json 输出单行 Gate Result Contract（gate/stage/outcome/facts/diagnostics）。
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

HOME = Path.home()
ENV_YAML = HOME / ".config" / "ai-system" / "env.yaml"
LIB_DIR = HOME / ".local" / "lib" / "jdt-gate"
JDT_CORE_VERSION = "3.13.0"          # JDK8 可运行的 jdt.core（eclipse 2017 系）
TEXT_JAR_VERSION = "3.8.0"           # org.eclipse.text（配套）
MAVEN = "https://repo1.maven.org/maven2"
AI_ROOT = Path(__file__).resolve().parent.parent
XML_DEFAULT = AI_ROOT / "tools" / "jdt-format-gate" / "eclipse-format.xml"
WRAPPER_SRC = AI_ROOT / "tools" / "jdt-format-gate" / "JdtFormatCheck.java"
DIFF_WARN_MAX_FILES = 5

# JDK8 可运行的 eclipse 2017 系运行闭包（实测验证：jdt.core 3.13 需 core.resources/
# core.runtime/osgi 等；classpath 按目录通配 LIB_DIR/* 装载）
JDT_JARS = [
    ("org/eclipse/jdt/org.eclipse.jdt.core/3.13.0/org.eclipse.jdt.core-3.13.0.jar", "org.eclipse.jdt.core-3.13.0.jar"),
    ("org/eclipse/platform/org.eclipse.text/3.8.0/org.eclipse.text-3.8.0.jar", "org.eclipse.text-3.8.0.jar"),
    ("org/eclipse/platform/org.eclipse.core.runtime/3.13.0/org.eclipse.core.runtime-3.13.0.jar", "org.eclipse.core.runtime-3.13.0.jar"),
    ("org/eclipse/platform/org.eclipse.equinox.common/3.9.0/org.eclipse.equinox.common-3.9.0.jar", "org.eclipse.equinox.common-3.9.0.jar"),
    ("org/eclipse/platform/org.eclipse.core.resources/3.12.0/org.eclipse.core.resources-3.12.0.jar", "org.eclipse.core.resources-3.12.0.jar"),
    ("org/eclipse/platform/org.eclipse.core.expressions/3.6.0/org.eclipse.core.expressions-3.6.0.jar", "org.eclipse.core.expressions-3.6.0.jar"),
    ("org/eclipse/platform/org.eclipse.core.filesystem/1.7.0/org.eclipse.core.filesystem-1.7.0.jar", "org.eclipse.core.filesystem-1.7.0.jar"),
    ("org/eclipse/platform/org.eclipse.core.jobs/3.9.0/org.eclipse.core.jobs-3.9.0.jar", "org.eclipse.core.jobs-3.9.0.jar"),
    ("org/eclipse/platform/org.eclipse.osgi/3.12.0/org.eclipse.osgi-3.12.0.jar", "org.eclipse.osgi-3.12.0.jar"),
    ("org/eclipse/platform/org.eclipse.equinox.preferences/3.7.0/org.eclipse.equinox.preferences-3.7.0.jar", "org.eclipse.equinox.preferences-3.7.0.jar"),
    ("org/eclipse/platform/org.eclipse.equinox.registry/3.8.0/org.eclipse.equinox.registry-3.8.0.jar", "org.eclipse.equinox.registry-3.8.0.jar"),
    ("org/osgi/org.osgi.core/6.0.0/org.osgi.core-6.0.0.jar", "org.osgi.core-6.0.0.jar"),
]


# Gate Result Contract V1（frozen 2026-09-30）：--json 时人类输出改道 stderr，
# 保证 stdout 只有一行结构化结果（Runner 不得解析文本猜业务语义）。
_JSON_MODE = False


def log(msg):
    print(f"[jdt-gate] {msg}", file=sys.stderr if _JSON_MODE else sys.stdout)


def emit_result(stage, outcome, facts, diagnostics, code):
    """输出 Gate Result 并**原样返回既有 exit code** —— 不新增、不改写 exit 语义。

    stage 与 outcome 正交；facts 为判定依据（Runner 可依赖），
    diagnostics 仅审计（Runner 不得依赖）。
    stage=unclassified 是 Contract Gap 的显式机器状态，不得被猜测映射。
    """
    if _JSON_MODE:
        print(json.dumps({"gate": "format-jdt-c2", "stage": stage, "outcome": outcome,
                          "facts": facts, "diagnostics": diagnostics}, ensure_ascii=False))
    return code


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


# ---------- 环境探测 ----------

def _read_env_yaml():
    if not ENV_YAML.exists():
        return {}
    try:
        import yaml
        return yaml.safe_load(ENV_YAML.read_text(encoding="utf-8")) or {}
    except Exception:
        return {}


def _write_env_yaml(cfg, entries):
    """把 runtime.jdt.* 条目并入机器级 env.yaml（P29：仅当有 consumer 时写入）。"""
    try:
        import yaml
        cfg.setdefault("runtime", {}).setdefault("jdt", {}).update(entries)
        ENV_YAML.parent.mkdir(parents=True, exist_ok=True)
        ENV_YAML.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
        log(f"env 已持久化: {ENV_YAML} (runtime.jdt.{', '.join(entries)})")
    except Exception as e:
        log(f"env 持久化失败（不影响本次运行）: {e}")


def find_java(explicit):
    if explicit:
        return Path(explicit) if Path(explicit).exists() else None
    cfg = _read_env_yaml()
    for cand in [
        cfg.get("runtime", {}).get("jdt", {}).get("java"),
        os.environ.get("JAVA_HOME", "") and str(Path(os.environ["JAVA_HOME"]) / "bin" / "java"),
        *[str(j / "bin" / "java") for j in sorted(HOME.glob(".jdks/*"))],
        shutil.which("java") or "",
    ]:
        if cand and Path(cand).exists() and os.access(cand, os.X_OK):
            return Path(cand)
    for j in sorted(Path("/usr/lib/jvm").glob("*/bin/java")) if Path("/usr/lib/jvm").is_dir() else []:
        if j.exists():
            return j
    return None


def _changed_java_files(src_dir):
    """git status 驱动：已改动/新增 .java（返回**相对 src_dir** 路径列表，供
    --files-file/--dump-dir 以 src_dir 为基解析）；非 git 或异常 → None。
    注意：`git status --porcelain` 路径相对**仓库根**，src_dir 为子目录时须归一化。"""
    import subprocess as _sp
    src_dir = str(src_dir)
    try:
        # -uall：--porcelain 默认把未跟踪目录折叠成 `?? dir/`，
        # 按 .java 过滤会整条丢弃，使全新目录中的 .java 逃过 --changed。
        # -z（B2-03）：输出**原始字节**，无 C-style 引号/转义。不用 -z 时
        # git 会把含空格/双引号/反斜杠/制表符的路径整体加引号并转义，
        # `line[3:]` 得到的不是路径（endswith('.java') 为假）→ 静默丢弃。
        # 刻意不 capture text：路径是字节，须自行 fsdecode。
        r = _sp.run(["git", "status", "--porcelain", "-uall", "-z"], cwd=src_dir,
                    capture_output=True, timeout=30)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    try:
        top = _sp.run(["git", "rev-parse", "--show-toplevel"], cwd=src_dir,
                      capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        top = ""
    base = os.path.abspath(src_dir)
    rels = []
    fields = r.stdout.split(b"\0")
    i = 0
    while i < len(fields):
        fld = fields[i]
        i += 1
        if len(fld) < 4:
            continue
        xy = fld[:2].decode("ascii", "replace")
        p = os.fsdecode(fld[3:])                 # 原始字节路径
        if "R" in xy or "C" in xy:
            # -z 下 rename/copy 为两个字段：本字段是**新路径**（N3：纳入），
            # 紧随字段是**旧路径**（丢弃）。必须消费掉，否则旧路径会被当成
            # 状态行切片成一个伪造条目。
            i += 1
        if not p.endswith(".java"):
            continue
        ap = os.path.abspath(os.path.join(top, p)) if top else os.path.abspath(p)
        if not os.path.exists(ap):
            continue                             # deleted：文件不存在，排除（Contract）
        try:
            rel = os.path.relpath(ap, base)
        except Exception:
            rel = p
        if not rel.startswith(".."):
            rels.append(rel)
    return sorted(set(rels))


def _parse_hunk_ranges(diff_text, side):
    """从 unified diff 文本解析每个 hunk 的行范围（P51 增量差分）。
    side='old'/'new'；count 省略视为 1；返回 [(start, end)]，end 含。"""
    ranges = []
    for m in re.finditer(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", diff_text):
        if side == "old":
            s, c = int(m.group(1)), int(m.group(2) or 1)
        else:
            s, c = int(m.group(3)), int(m.group(4) or 1)
        ranges.append((s, s + c - 1))
    return ranges


def _changed_line_ranges(src_dir, rel, total_lines):
    """本 change 在 rel 文件中的实际改动行范围（工作区文件坐标，新侧）。
    未跟踪/新增文件或无 HEAD 提交 → 整文件视为新增（保守：全部拦截）。"""
    r = run(["git", "diff", "-U0", "HEAD", "--", rel], cwd=str(src_dir))
    if r.returncode != 0:
        return [(1, max(total_lines, 1))]
    ranges = _parse_hunk_ranges(r.stdout, "new")
    if ranges:
        return ranges
    # git diff HEAD 无输出：可能未跟踪（新增）文件 → 整文件为新增
    st = run(["git", "status", "--porcelain", "--", rel], cwd=str(src_dir))
    if st.stdout.strip().startswith("??"):
        return [(1, max(total_lines, 1))]
    return []


def _jdt_diff_hunks(worktree_file, dumped_file):
    """JDT 干跑差异 hunks（工作区文件坐标）：git diff --no-index -U0。
    不用 -w：缩进/空白正是格式债主类，滤掉会使门禁失效；行级交集判定
    已防止存量噪音误拦（P51 实施修正）。--no-index 有差异时 rc=1 属正常。"""
    r = run(["git", "diff", "--no-index", "-U0", "--",
             str(worktree_file), str(dumped_file)])
    if r.returncode not in (0, 1):
        return []
    return _parse_hunk_ranges(r.stdout, "old")


def _overlaps(jdt_ranges, changed_ranges):
    """JDT hunk 行范围是否与改动行范围相交（行级判定，防误放行）。"""
    for (a, b) in jdt_ranges:
        for (c, d) in changed_ranges:
            if a <= d and c <= b:
                return True
    return False


def dry_run_incremental(java, lib_dir, build_dir, xml, src_dir, changed_files):
    """P51 增量差分：仅扫本 change 改动文件；JDT hunk × 改动行交集——
    存量基线豁免、新增行拦截。退出码：0 PASS / 1 WARN(≤5) / 2 FAIL(>5) / 3 ENV。"""
    import tempfile
    with tempfile.TemporaryDirectory(prefix="jdt-gate-") as td:
        dump = Path(td) / "dump"
        dump.mkdir()
        rc = dry_run(java, lib_dir, build_dir, xml, src_dir,
                     files_list=changed_files, dump_dir=dump, emit=False)
        if rc == 0:
            # rc 0 恒等价 wrapper differ==0，故该事实可确定性断言
            log("PASS（本 change 改动文件全部与 profile 一致）")
            return emit_result("check", "passed", {"differ": 0, "changed": len(changed_files)}, {}, 0)
        if rc == 3:
            return 3
        new_diff_files = 0
        baseline_files = 0
        for rel in changed_files:
            dumped = dump / rel
            worktree = Path(src_dir) / rel
            if not dumped.exists():
                continue  # wrapper 未判 differ → 无需分析
            try:
                total = len(worktree.read_text(encoding="utf-8", errors="replace").splitlines())
            except Exception:
                total = 0
            changed_ranges = _changed_line_ranges(src_dir, rel, total)
            jdt_ranges = _jdt_diff_hunks(worktree, dumped)
            if _overlaps(jdt_ranges, changed_ranges):
                new_diff_files += 1
                log(f"NEW-DIFF（本次新增格式差异，拦截）: {rel}")
            elif jdt_ranges:
                baseline_files += 1
                log(f"BASELINE（存量基线豁免）: {rel}（JDT hunks {len(jdt_ranges)} 处均未触碰本次改动行）")
        log(f"增量口径：新增差异 {new_diff_files} 文件 / 存量基线豁免 {baseline_files} 文件 / 本 change 改动 {len(changed_files)} 文件")
        facts = {"new_diff_files": new_diff_files, "baseline_files": baseline_files,
                 "changed": len(changed_files)}
        if new_diff_files == 0:
            # 有 differ 但均未触碰本次改动行 → 存量基线全部豁免，本次无可判对象
            return emit_result("check", "not-applicable", facts,
                               {"reason": "存量基线豁免（JDT hunk 未触碰本次改动行）"}, 0)
        return emit_result("check", "warned" if new_diff_files <= DIFF_WARN_MAX_FILES else "failed",
                           facts, {}, 1 if new_diff_files <= DIFF_WARN_MAX_FILES else 2)


def find_lib_dir(explicit_jar):
    """返回 (lib_dir, build_dir)。jdt 闭包 jar 统一放 LIB_DIR，classpath 用通配。"""
    cfg = _read_env_yaml().get("runtime", {}).get("jdt", {})
    lib = Path(cfg.get("lib-dir") or LIB_DIR)
    build = Path(cfg.get("build-dir") or AI_ROOT / "tools" / "jdt-format-gate" / "build")
    if explicit_jar:
        return Path(explicit_jar).parent, build
    return lib, build


def _closure_ready(lib):
    """闭包完整性：所有必需 jar 都在 lib 目录。"""
    if not lib.is_dir():
        return False
    names = {p.name for p in lib.glob("*.jar")}
    return all(Path(url).name in names for url, _ in JDT_JARS)


# ---------- 干跑 ----------

def dry_run(java, lib_dir, build_dir, xml, src_dir, apply=False, ignore_file=None,
          files_list=None, dump_dir=None, emit=True):
    """files_list：显式文件集（相对路径列表，对应 Java --files-file）。
    提供时仅检查该子集（替代目录全量 walk）——用于 CI/外部工具精确指定文件。
    dump_dir：--dump-dir 透传（wrapper 写 differ 文件 formatted 副本，P51 增量差分用）。
    emit：是否由本函数输出 Gate Result。**Result 的 emit 责任归最外层调用者** ——
        `dry_run_incremental` 会调用本函数，若两者都 emit 则同一进程输出两行 JSON，
        违反附一「Result 必须单行」并被附四 R3 判为 E5（N5）。故增量路径传 emit=False。"""
    def out(stage, outcome, facts, diagnostics, code):
        """emit 受开关约束：被增量路径调用时只返回 code，由外层统一 emit。"""
        return emit_result(stage, outcome, facts, diagnostics, code) if emit else code

    lib_dir = Path(lib_dir)
    build_dir = Path(build_dir)
    cp = f"{lib_dir}/*{os.pathsep}{build_dir}"   # 闭包 jar 目录通配（分隔符按平台 os.pathsep）
    cls = build_dir / "JdtFormatCheck.class"
    if not cls.exists():
        log("编译 wrapper（javac）...")
        r = run([str(Path(java).parent / "javac"), "-cp", cp,
                 "-d", str(build_dir), str(WRAPPER_SRC)])
        if r.returncode != 0:
            log(f"javac 失败: {r.stderr.strip()[:300]}")
            return out("env", "failed", {}, {"error": f"javac 失败: {r.stderr.strip()[:300]}"}, 3)
    cmd = [str(java), "-cp", cp, "JdtFormatCheck", str(xml), str(src_dir)]
    if apply:
        cmd.append("--apply")
    if dump_dir:
        cmd += ["--dump-dir", str(dump_dir)]
    if ignore_file:
        cmd += ["--ignore-file", str(ignore_file)]
    if files_list:
        files_file = build_dir / "files-list.txt"
        files_file.write_text(
            "\n".join(f.replace("\\", "/") for f in files_list) + "\n",
            encoding="utf-8")
        cmd += ["--files-file", str(files_file)]
    r = run(cmd)
    # rc 0=一致 / 1=有差异 均为 wrapper 正常输出；其余（含 stdout 无 files=）判失败
    if r.returncode not in (0, 1) or "files=" not in r.stdout:
        log(f"wrapper 运行失败（rc={r.returncode}）: {r.stderr.strip()[:300] or r.stdout.strip()[:300]}")
        # wrapper 仅退出 0/1/2（System.exit 仅 2 处：用法错误 / differ 判定），
        # 故此处 rc 必为 2 或 stdout 缺 files= —— 属工具启动/输出异常，非代码质量。
        return out("env", "failed", {"wrapper_rc": r.returncode},
                   {"error": r.stderr.strip()[:300] or r.stdout.strip()[:300]}, 3)
    log(r.stdout.strip())
    if apply:
        # apply 模式：wrapper 已完成写回（exit 0），检查结果由 git diff 承担。
        # 写回完成 ≠ 检查通过，故不记 passed；apply 的 Result Contract 已延后（V1 排除），
        # 以 unclassified 标记而非编造 stage/outcome。双保险：main 已拦截 --json+--apply。
        return out("unclassified", "failed", {},
                   {"deferred": "apply 模式 Result Contract 延后（V1 排除）"}, 0)
    differ = 0
    for line in r.stdout.splitlines():
        if "differ=" in line:
            try:
                differ = int(line.split("differ=")[1].split()[0])
            except Exception:
                pass
    # differ 阈值（DIFF_WARN_MAX_FILES=5）：0=passed / 1..5=warned / >5=failed
    return out(
        "check", "passed" if differ == 0 else "warned" if differ <= DIFF_WARN_MAX_FILES else "failed",
        {"differ": differ}, {},
        0 if differ == 0 else (1 if differ <= DIFF_WARN_MAX_FILES else 2),
    )


# ---------- setup（授权配置环境） ----------

def setup_environment(java):
    """下载 JDT 运行闭包（JDT_JARS）到 LIB_DIR 并编译 wrapper。返回 (lib, build)。"""
    LIB_DIR.mkdir(parents=True, exist_ok=True)
    build = AI_ROOT / "tools" / "jdt-format-gate" / "build"
    build.mkdir(parents=True, exist_ok=True)
    for url, fname in JDT_JARS:
        target = LIB_DIR / fname
        if target.exists():
            continue
        log(f"下载 {fname} <- {MAVEN}/{url}")
        try:
            urllib.request.urlretrieve(f"{MAVEN}/{url}", str(target))

            # R2：记录 sha256（下载物可审计）；若同目录存在 <jar>.sha256 清单则校验
            import hashlib

            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            log(f"  sha256 {target.name}: {digest}")

            expected_file = target.with_name(target.name + ".sha256")
            if expected_file.exists():
                expected = expected_file.read_text(encoding="utf-8").split()[0].strip()
                if expected and expected.lower() != digest.lower():
                    log(f"ERROR: {target.name} 校验和不匹配（期望 {expected}）")
                    # 失败一律返回 None（与下载失败 / javac 失败一致）。
                    # 曾返回 3：3 是真值，会让 --setup 的 `0 if ok else 3` 退出 0（报成功），
                    # 并让交互式 `lib, build = res` 抛 TypeError。
                    return None
        except Exception as e:
            log(f"下载失败（网络/公司源？）: {e}")
            return None
    if build and not (build / "JdtFormatCheck.class").exists():
        cp = f"{LIB_DIR}/*"
        r = run([str(Path(java).parent / "javac"), "-cp", cp, "-d", str(build),
                 str(WRAPPER_SRC)])
        if r.returncode != 0:
            log(f"javac 失败: {r.stderr.strip()[:300]}")
            return None
    _write_env_yaml(_read_env_yaml(), {
        "java": str(java), "lib-dir": str(LIB_DIR), "build-dir": str(build),
    })
    log("环境就绪（已持久化到 env.yaml）")
    return LIB_DIR, build


# ---------- 交互 ----------

def interact(prompt, options):
    while True:
        try:
            ans = input(f"[jdt-gate] {prompt} [{options}] ").strip().lower()
        except EOFError:
            # R2：非 TTY / stdin 关闭时不得裸崩 —— 取安全缺省（能跳过则跳过，否则终止）
            return "s" if "s" in options.split("/") else "a"
        if ans:
            return ans[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description="eclipse JDT formatter 干跑门禁（C2）")
    ap.add_argument("src_dir", help="Java 源目录")
    ap.add_argument("--xml", default=str(XML_DEFAULT))
    ap.add_argument("--java", default=None, help="JDK java 可执行文件（用户提供）")
    ap.add_argument("--jar", default=None, help="jdt.core jar（用户提供）")
    ap.add_argument("--setup", action="store_true", help="直接执行环境配置（不跑检查）")
    ap.add_argument("--skip", action="store_true", help="显式跳过本次检查（环境不可用时）")
    ap.add_argument("--batch", action="store_true", help="非交互模式（无 TTY 时）")
    ap.add_argument("--apply", action="store_true",
                    help="将 formatted 结果写回源文件（格式基线；配合 git diff -w 安全校验）")
    ap.add_argument("--changed", action="store_true",
                    help="增量口径（P51）：git status 驱动——无改动 .java 快速 PASS；"
                         "有改动仅扫改动文件（JDT hunk × 改动行交集：存量基线豁免、新增行拦截）")
    ap.add_argument("--files-list", default=None,
                    help="显式 .java 文件集（相对 src_dir 路径，逗号/空格/换行分隔）；"
                         "提供时仅检查该子集（替代全量 walk）")
    ap.add_argument("--ignore-file", default=None,
                    help="已知边界文件清单（wrapper --ignore-file；默认无；C2 仓内 known-ignore.txt）")
    ap.add_argument("--json", action="store_true",
                    help="Gate Result Contract：stdout 仅输出结构化结果"
                         "（gate/stage/outcome/facts/diagnostics）；人类可读输出改道 stderr")
    args = ap.parse_args(argv)

    global _JSON_MODE
    _JSON_MODE = args.json

    # apply 模式的 Result Contract 已明确延后（V1 只含 judge 语义）。
    # 不为它编造 stage/outcome —— 以 unclassified 显式标记 Contract Gap，
    # Runner 遇之必须产生 Contract Error。该组合此前不存在，故不改变既有行为。
    if args.json and args.apply:
        log("--json 与 --apply 同用：apply 模式 Result Contract 延后（V1 排除），不产生 judge Result")
        return emit_result("unclassified", "failed", {},
                           {"deferred": "apply 模式 Result Contract 延后（V1 排除 judge 之外的写回语义）"}, 2)

    if not Path(args.src_dir).is_dir():
        log(f"ERROR: 源目录不存在: {args.src_dir}")
        return emit_result("input", "failed", {}, {"error": f"源目录不存在: {args.src_dir}"}, 2)

    changed = None
    if args.changed:
        changed = _changed_java_files(Path(args.src_dir))
        if changed is None:
            log("--changed：非 git 仓，回退全量扫描")
        elif not changed:
            log("PASS（本 change 无改动 .java 文件）")
            return emit_result("check", "not-applicable", {"changed": 0}, {}, 0)
        else:
            log(f"--changed：本 change 改动 {len(changed)} 个 .java，增量差分（hunk × 改动行交集）")

    if args.setup:
        java = find_java(args.java)
        if not java:
            log("未找到 JDK（可 --java <路径> 提供，或安装后重试）")
            return emit_result("env", "failed", {}, {"error": "未找到 JDK"}, 3)
        ok = setup_environment(java)
        # 不依赖真值：成功必须是 (lib, build) 二元组，失败一律 None。
        # 这样任何非二元组的意外返回值都不会被误判为成功（失败不得返回成功）。
        done = isinstance(ok, tuple)
        return emit_result("env", "passed" if done else "failed", {},
                           {} if done else {"error": "JDT 运行环境配置失败"}, 0 if done else 3)

    java = find_java(args.java)
    if not java:
        log("JDK 不可用（探测路径：JAVA_HOME / ~/.jdks/* / PATH / /usr/lib/jvm/*）")
        if args.batch:
            log("非交互模式：可用 --java <java 路径> 提供，或 --skip 跳过本次")
            if args.skip:
                return emit_result("check", "not-applicable", {}, {"skipped": "--skip"}, 0)
            return emit_result("env", "failed", {}, {"error": "JDK 不可用（非交互）"}, 3)
        while True:
            c = interact("JDK 未找到：提供路径 [p]/跳过本次 [s]/终止 [a]？", "p/s/a")
            if c == "p":
                try:
                    p = input("[jdt-gate] java 完整路径: ").strip()
                except EOFError:
                    # R2：EOF 时按 skip 语义（等价 --skip，exit 0）
                    log("非交互输入结束：按 --skip 语义跳过本次检查")
                    return emit_result("check", "not-applicable", {}, {"skipped": "EOF 按 --skip 语义"}, 0)
                java = find_java(p)
                if java:
                    break
                log("路径无效，请重试或选其他项")
            elif c == "s":
                log("已跳过本次 JDT 格式检查（用户选择）")
                return emit_result("check", "not-applicable", {}, {"skipped": "用户选择跳过"}, 0)
            else:
                # 用户主动中止：既非输入错误、非质量失败、非环境失败 —— 当前 Contract 无合理归属。
                # 按冻结裁定保留 unclassified，不得为 Runner 方便而塞进 env/check。
                return emit_result("unclassified", "failed", {}, {"error": "用户主动中止"}, 3)
        _write_env_yaml(_read_env_yaml(), {"java": str(java)})

    lib, build = find_lib_dir(args.jar)
    if not _closure_ready(lib):
        log("JDT 组件不完整（lib 目录缺 jar：" + str(lib) + "）")
        if args.batch:
            log("非交互模式：--setup 自动配置（下载 JDT 闭包），或 --skip 跳过本次")
            if args.skip:
                return emit_result("check", "not-applicable", {}, {"skipped": "--skip"}, 0)
            return emit_result("env", "failed", {}, {"error": "JDT 组件不完整（非交互）"}, 3)
        while True:
            c = interact("组件缺失：自动配置 [s(etup)]/跳过 [k]/终止 [a]？", "s/k/a")
            if c == "s":
                res = setup_environment(java)
                if res:
                    lib, build = res
                    break
                log("配置失败，请检查网络或手动放置 jar 到 ~/.local/lib/jdt-gate/")
            elif c == "k":
                log("已跳过本次 JDT 格式检查（用户选择）")
                return emit_result("check", "not-applicable", {}, {"skipped": "用户选择跳过"}, 0)
            else:
                # 用户主动中止：既非输入错误、非质量失败、非环境失败 —— 当前 Contract 无合理归属。
                # 按冻结裁定保留 unclassified，不得为 Runner 方便而塞进 env/check。
                return emit_result("unclassified", "failed", {}, {"error": "用户主动中止"}, 3)

    files_list = None
    if args.files_list:
        import re as _re
        files_list = [f for f in _re.split(r"[,\s]+", args.files_list.strip()) if f]

    # P51 增量差分：--changed（非 apply）且改动文件已知 → hunk × 改动行交集
    if args.changed and changed and not args.apply:
        return dry_run_incremental(java, lib, build, Path(args.xml), Path(args.src_dir), changed)
    if args.changed and changed:
        files_list = changed  # --apply + --changed：仅对改动文件写回

    return dry_run(java, lib, build, Path(args.xml), Path(args.src_dir), apply=args.apply,
                   ignore_file=args.ignore_file, files_list=files_list)


if __name__ == "__main__":
    sys.exit(main())