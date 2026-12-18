#!/usr/bin/env python3
"""tools/format-check.py 单元测试（A 层格式化自检，2026-09-02）。

覆盖：干净通过 / 单行 Javadoc FAIL / 中文方法名 FAIL / T-xxx 泄漏 FAIL /
Map payload WARN / 目录不存在 ERROR。运行：python -m unittest cli/tests/test_format_check.py
"""
import contextlib
import importlib.util
import io
import json
import pathlib
import subprocess
import tempfile
import unittest

REPO = pathlib.Path(__file__).resolve().parents[2]
_TOOL = REPO / "tools" / "format-check.py"

spec = importlib.util.spec_from_file_location("format_check", _TOOL)
fc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fc)

CLEAN = """package x;
public class Clean {
    /**
     * 标准多行 Javadoc
     */
    private String tag;

    public void syncToBeisen() {
        // 业务逻辑
    }
}
"""

ONE_LINE_JAVADOC = """package x;
public class Bad {
    /** 单行 Javadoc */
    private String tag;
}
"""

CHINESE_METHOD = """package x;
public class Bad {
    public void 中文方法_场景() {
        // logic
    }
}
"""

TASK_REF = """package x;
public class Bad {
    /** 全量同步（T-001） */
    private String tag;
}
"""

MAP_PAYLOAD = """package x;
public class Bad {
    public void send() {
        Map<String, Object> content = new HashMap<>();
        content.put("eventType", "FULL_RESYNC");
        content.put("ts", 1L);
        content.put("enterpriseId", 9L);
    }
}
"""

LOG_CJK = """package x;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
public class Bad {
    private static final Logger log = LoggerFactory.getLogger(Bad.class);
    public void save() {
        log.error("落 bs_fail_task 失败，跳过该条，enterpriseId={}", 1L, e);
        log.info("开始处理：enterpriseId={}", 1L);
    }
}
"""

LOG_EN = """package x;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
public class Good {
    private static final Logger log = LoggerFactory.getLogger(Good.class);
    public void save() {
        log.error("Failed to save to bs_fail_task, skipping record, enterpriseId={}", 1L, e);
        log.info("Starting to process enterprise {}", 1L);
    }
}
"""

# ---- 第 7 项（方法显式访问修饰符）样例 ----

PKG_PRIVATE = """package x;

public class PkgPrivate
        implements Runnable {

    ReconcileDiffResult computeDiff(Map<Long, String> a) {
        return null;
    }
}
"""

PRIVATE_OK = """package x;
public class Prv {
    private void hid() {
    }

    public void pub() {
    }

    Prv() {
    }
}
"""

INTERFACE_OK = """package x;
public interface Iface {
    void tap();
}
"""

TRINARY_OK = """package x;
public class Tri {
    private Object pick(boolean b) {
        return b ? query(1) : null;
    }

    private String query(long id) {
        return null;
    }
}
"""

ENUM_WARN = """package x;
public enum Color {
    RED;
    String hex() {
        return \"#f00\";
    }
}
"""

CONTROL_FLOW_OK = """package x;
public class Ctrl {
    private void run(boolean ok, long id) {
        if (ok) {
            return;
        } else if (id > 0) {
            // do nothing
        }
        BsUserSyncMessage m = new BsUserSyncMessage(id);
    }
}
"""

TRAILING_COMMENT_DECL = """package x;
public class Trail {
    void helper() { // 行尾注释形态
    }
}
"""

PKG_PRIVATE_EXEMPTED = """package x;
public class Exempted {
    /**
     * 供同包测试直接调用（§Visibility 例外，review 重点）
     *
     * @param a 入参
     * @return 结果
     */
    ReconcileDiffResult computeReconcileDiff(Map<Long, String> a) {
        return null;
    }
}
"""

# ---- 第 8 项（@Value 配置字段）样例 ----

VALUE_DUAL = """package x;

public class Dual {
    @Value("${bs.org.sync.max-attempts:3}")
    private int maxAttempts = 3;
}
"""

VALUE_DUAL_EXEMPT = """package x;

public class DualEx {
    /**
     * 测试直构兜底，与 @Value 默认一致
     */
    @Value("${bs.org.sync.max-attempts:3}")
    private int maxAttempts = 3;
}
"""

VALUE_CLEAN = """package x;

public class Val {
    @Value("${bs.org.sync.batch-size:100}")
    private int batchSize; // 同步分批大小
}
"""

VALUE_NO_COMMENT = """package x;

public class NoCom {
    @Value("${bs.org.sync.timeout:30}")
    private int timeoutSeconds;
}
"""

VALUE_TRAILING_COMMENT = """package x;

public class Com {
    @Value("${bs.org.sync.retry:3}")
    private int retryTimes; // 重试次数
}
"""

CONFIG_PROPS_OK = """package x;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "security.storage")
public class StorageSecurityProperties {
    /**
     * 可见码
     */
    private String visibilityCode = "******";

    /**
     * 单批条数上限
     */
    private int batchSize = 500;
}
"""

NESTED_STREAM_VIOLATION = """package x;

import java.util.List;

public class StreamBad {
    public List<String> nested(List<List<String>> lists) {
        return lists.stream().flatMap(l -> l.stream()).collect(Collectors.toList());
    }
}
"""

SINGLE_STREAM_OK = """package x;

import java.util.List;

public class StreamOk {
    public List<String> simple(List<String> items) {
        return items.stream().filter(s -> !s.isEmpty()).collect(Collectors.toList());
    }
}
"""

LOMB_VIOLATION = """package x;

public class LombBad {
    private String name;

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
}
"""

JSONOBJECT_VIOLATION = """package x;

public class MqBad {
    public void send() {
        JSONObject msg = new JSONObject();
        msg.put("type", "order");
    }
}
"""

LOMB_OK = """package x;

import lombok.Data;

@Data
class LombOk {
    private String x;

    public String getX() { return x; }

    public String real() { return "c"; }
}
"""

MAGIC_STR_VIOLATION = """package x;

public class MagicStr {
    public void run(String status) {
        if (status.equals("SUCCESS")) {
            sync();
        }
    }

    private void sync() {
    }
}
"""

MAGIC_NUM_VIOLATION = """package x;

public class MagicNum {
    public void run(int n) {
        if (n > 5000) {
            sync();
        }
    }

    private void sync() {
    }
}
"""

MAGIC_OK = """package x;

public class MagicOk {
    private static final int TIMEOUT = 5000;

    public void run(int n) {
        if (n > TIMEOUT) {
            sync();
        }
    }

    private void sync() {
    }
}
"""

HARDCODE_VIOLATION = """package x;

public class CfgBad {
    private String url = "https://api.example.com/v1";
    private String token = "abc123def456";
}
"""

COLL_NULL_VIOLATION = """package x;

import java.util.List;

public class CollBad {
    public List<String> names() {
        if (empty) {
            return null;
        }
        return List.of();
    }
}
"""

CONFIG_COLL_OK = """package x;

import java.util.List;

public class CfgOk {
    private String url = "${app.url}";
    private String token = "<token-placeholder>";

    public List<String> safe() {
        return List.of();
    }
}
"""

OPTIONAL_VIOLATION = """package x;

import java.util.Optional;

public class OptBad {
    private Optional<String> name;

    public String find2(Optional<String> filter) {
        return "x";
    }
}
"""

LEGACY_DATE_VIOLATION = """package x;

public class DateBad {
    public void go() {
        java.util.Date d = new java.util.Date();
        java.util.Calendar c = java.util.Calendar.getInstance();
    }
}
"""

NEW_THREAD_VIOLATION = """package x;

public class ThreadBad {
    public void go() {
        new Thread(() -> {}).start();
    }
}
"""

STD_OK = """package x;

import java.util.Optional;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.time.LocalDate;

public class StdOk {
    public Optional<String> find(long id) {
        return Optional.empty();
    }

    public LocalDate now() {
        return LocalDate.now();
    }

    public void pool() {
        ExecutorService es = Executors.newFixedThreadPool(2);
        es.execute(() -> {});
    }
}
"""

STR_EQ_VIOLATION = """package x;

public class StrEq {
    public void run(String status) {
        if (status == "OK") {
            sync();
        }
    }

    private void sync() {
    }
}
"""

LOG_VIOLATION = """package x;

public class LogBad {
    public void run() {
        try {
            risky();
        } catch (Exception e) {
            e.printStackTrace();
        }
        System.out.println("done");
    }

    private void risky() {
    }
}
"""

THROWS_VIOLATION = """package x;

public class ThrowsBad {
    private void risky() throws Exception {
        throw new Exception("x");
    }
}
"""

ALIBABA_OK = """package x;

public class AlibabaOk {
    public void run(String a, String b) {
        if (Objects.equals(a, b)) {
            sync();
        }
    }

    private void sync() {
    }
}
"""

BRACES_OK = """package x;

public class Ok {
    public void run(boolean ok) {
        if (ok) {
            sync();
        }
    }

    private void sync() {
    }
}
"""

BRACES_VIOLATION = """package x;

public class Bad {
    public void run(boolean ok, long id) {
        if (ok) sync();
        else fail();
        list.forEach(p -> {
            if (p != null) p.go();
        });
    }

    private void sync() {
    }

    private void fail() {
    }
}
"""

PLAIN_INIT = """package x;

public class Plain {
    private int plainCounter = 3;
}
"""


def _run_single(fname, content, extra=None):
    with tempfile.TemporaryDirectory() as td:
        src = pathlib.Path(td) / "src"
        src.mkdir()
        (src / fname).write_text(content, encoding="utf-8")
        args = [str(src)] + (extra or [])
        return fc.main(args)


def _run_commit_check(subject):
    """构造一次性 git 仓并提交 subject，跑 format-check --check-commit。"""
    import subprocess
    with tempfile.TemporaryDirectory() as td:
        repo = pathlib.Path(td)
        subprocess.run(["git", "init", "-q", td], check=True)
        subprocess.run(["git", "-C", td, "config", "user.email", "t@example.com"], check=True)
        subprocess.run(["git", "-C", td, "config", "user.name", "t"], check=True)
        subprocess.run(["git", "-C", td, "config", "commit.gpgsign", "false"], check=True)
        (repo / "A.java").write_text("class A {}\n", encoding="utf-8")
        subprocess.run(["git", "-C", td, "add", "-A"], check=True)
        subprocess.run(["git", "-C", td, "commit", "-q", "-m", subject], check=True)
        return fc.main([td, "--check-commit"])


class TestFormatCheck(unittest.TestCase):

    def test_clean_pass(self):
        self.assertEqual(_run_single("Clean.java", CLEAN), 0)

    def test_missing_dir_error(self):
        self.assertEqual(fc.main(["/no/such/dir-xyz"]), 2)

    def test_one_line_javadoc_fail(self):
        self.assertEqual(_run_single("Bad.java", ONE_LINE_JAVADOC), 2)

    def test_chinese_method_fail(self):
        self.assertEqual(_run_single("Bad.java", CHINESE_METHOD), 2)

    def test_task_ref_fail(self):
        self.assertEqual(_run_single("Bad.java", TASK_REF), 2)

    def test_map_payload_warn(self):
        self.assertEqual(_run_single("Bad.java", MAP_PAYLOAD), 1)

    def test_cjk_error_log_fail(self):
        self.assertEqual(_run_single("Bad.java", LOG_CJK), 2)

    def test_english_log_pass(self):
        self.assertEqual(_run_single("Good.java", LOG_EN), 0)

    # ---- 第 7 项：方法显式访问修饰符（java-alibaba.md §Visibility，仅 main，启发式 WARN）----

    def test_pkg_private_method_warn(self):
        # 跨行类声明 + package-private 方法 → WARN（exit 1）
        self.assertEqual(_run_single("PkgPrivate.java", PKG_PRIVATE), 1)

    def test_explicit_visibility_pass(self):
        # private/public 方法 + 构造器 → 不报（exit 0）
        self.assertEqual(_run_single("Prv.java", PRIVATE_OK), 0)

    def test_interface_method_skip(self):
        # 接口体方法隐式 public → 不报
        self.assertEqual(_run_single("Iface.java", INTERFACE_OK), 0)

    def test_ternary_call_no_false_positive(self):
        # 三目运算符/方法调用行 → 不报
        self.assertEqual(_run_single("Tri.java", TRINARY_OK), 0)

    def test_enum_pkg_private_warn(self):
        # 枚举体内无修饰方法 → WARN（exit 1）
        self.assertEqual(_run_single("Color.java", ENUM_WARN), 1)

    def test_control_flow_no_false_positive(self):
        # else-if / 赋值 / 构造调用行 → 不报
        self.assertEqual(_run_single("Ctrl.java", CONTROL_FLOW_OK), 0)

    def test_trailing_comment_decl_warn(self):
        # 方法声明行带行尾注释（`void helper() { // 注释`）→ 仍命中可见性检查
        self.assertEqual(_run_single("Trail.java", TRAILING_COMMENT_DECL), 1)

    def test_exempted_pkg_private_pass(self):
        # §Visibility 例外：Javadoc 首行注明「供同包测试直接调用」→ 豁免（exit 0）
        self.assertEqual(_run_single("Exempted.java", PKG_PRIVATE_EXEMPTED), 0)

    # ---- 第 8 项：@Value 配置字段（spring.md §Configuration Injection）----

    def test_value_dual_default_warn(self):
        # 占位符已带默认 + 字段初始化 → WARN（exit 1）
        self.assertEqual(_run_single("Dual.java", VALUE_DUAL), 1)

    def test_value_dual_exempt_pass(self):
        # 过渡豁免：Javadoc 注明「测试直构兜底」→ 不报双默认
        self.assertEqual(_run_single("DualEx.java", VALUE_DUAL_EXEMPT), 0)

    def test_value_clean_pass(self):
        # @Value 带默认 + 字段无初始化 + 行尾注释 → 0
        self.assertEqual(_run_single("Val.java", VALUE_CLEAN), 0)

    def test_value_no_comment_warn(self):
        # @Value 字段无注释说明 → WARN（exit 1）
        self.assertEqual(_run_single("NoCom.java", VALUE_NO_COMMENT), 1)

    def test_value_trailing_comment_pass(self):
        # @Value 字段带行尾注释 → 0
        self.assertEqual(_run_single("Com.java", VALUE_TRAILING_COMMENT), 0)

    def test_plain_init_no_false_positive(self):
        # 非 @Value 字段初始化 → 不报（exit 0）
        self.assertEqual(_run_single("Plain.java", PLAIN_INIT), 0)

    # ---- 第 9 项：单行无大括号控制语句（java-alibaba.md §Braces）----

    def test_braces_ok(self):
        self.assertEqual(_run_single("Ok.java", BRACES_OK), 0)

    def test_braces_violation_warn(self):
        # 单行 if/else 无大括号（含 lambda 内）→ WARN（exit 1）
        self.assertEqual(_run_single("Bad.java", BRACES_VIOLATION), 1)

    # ---- 第 10-12 项：§String / §Log / §Exception ----

    def test_str_eq_literal_warn(self):
        # 字符串字面量 == 比较 → WARN（exit 1）
        self.assertEqual(_run_single("StrEq.java", STR_EQ_VIOLATION), 1)

    def test_log_forbidden_warn_main_only(self):
        # main：printStackTrace/System.out.println → WARN（exit 1）
        self.assertEqual(_run_single("LogBad.java", LOG_VIOLATION), 1)

    def test_throws_exception_warn(self):
        # throws Exception → WARN（exit 1）
        self.assertEqual(_run_single("ThrowsBad.java", THROWS_VIOLATION), 1)

    def test_alibaba_rules_ok(self):
        # Objects.equals / 业务异常 / SLF4J → 不报（exit 0）
        self.assertEqual(_run_single("AlibabaOk.java", ALIBABA_OK), 0)

    # ---- 第 13-15 项：§Optional / §Date / §Thread ----

    def test_optional_field_param_warn(self):
        # Optional 字段 + 参数 → WARN（exit 1）
        self.assertEqual(_run_single("OptBad.java", OPTIONAL_VIOLATION), 1)

    def test_legacy_date_warn(self):
        # Date/Calendar/SimpleDateFormat → WARN（exit 1）
        self.assertEqual(_run_single("DateBad.java", LEGACY_DATE_VIOLATION), 1)

    def test_new_thread_warn(self):
        # new Thread() → WARN（exit 1）
        self.assertEqual(_run_single("ThreadBad.java", NEW_THREAD_VIOLATION), 1)

    def test_std_rules_ok(self):
        # Optional 返回 / LocalDate / 线程池 → 不报（exit 0）
        self.assertEqual(_run_single("StdOk.java", STD_OK), 0)

    # ---- 第 16-17 项：§Config / §Collection ----

    def test_hardcode_config_warn(self):
        # 硬编码 URL / 密钥 → WARN（exit 1）
        self.assertEqual(_run_single("CfgBad.java", HARDCODE_VIOLATION), 1)

    def test_collection_return_null_warn(self):
        # 集合方法返回 null → WARN（exit 1）
        self.assertEqual(_run_single("CollBad.java", COLL_NULL_VIOLATION), 1)

    def test_config_collection_ok(self):
        # 占位符 / 空集合返回 → 不报（exit 0）
        self.assertEqual(_run_single("CfgOk.java", CONFIG_COLL_OK), 0)

    # ---- 第 18-19 项：魔法值 ----

    def test_magic_string_warn(self):
        # 裸字符串 equals / switch-case → WARN（exit 1）
        self.assertEqual(_run_single("MagicStr.java", MAGIC_STR_VIOLATION), 1)

    def test_magic_number_warn(self):
        # 方法体内 4+ 位裸数字 → WARN（exit 1）
        self.assertEqual(_run_single("MagicNum.java", MAGIC_NUM_VIOLATION), 1)

    def test_magic_ok(self):
        # 常量声明 / @Value / 消息字符串 → 不报（exit 0）
        self.assertEqual(_run_single("MagicOk.java", MAGIC_OK), 0)

    # ---- 第 20-21 项：§Lombok / §MQ ----

    def test_manual_getter_setter_warn(self):
        # 无注解类的手动 getter/setter（单行形态）→ WARN（exit 1）
        self.assertEqual(_run_single("LombBad.java", LOMB_VIOLATION), 1)

    def test_jsonobject_mq_warn(self):
        # new JSONObject() 组装 → WARN（exit 1）
        self.assertEqual(_run_single("MqBad.java", JSONOBJECT_VIOLATION), 1)

    def test_lombok_ok(self):
        # @Data 类豁免 + 非 getter 方法 → 不报（exit 0）
        self.assertEqual(_run_single("LombOk.java", LOMB_OK), 0)

    # ---- 第 22 项：§Stream ----

    def test_nested_stream_warn(self):
        # 单行嵌套 stream（2 次 .stream()）→ WARN（exit 1）
        self.assertEqual(_run_single("StreamBad.java", NESTED_STREAM_VIOLATION), 1)

    def test_single_stream_ok(self):
        # 单层 stream → 不报（exit 0）
        self.assertEqual(_run_single("StreamOk.java", SINGLE_STREAM_OK), 0)

    def test_config_properties_pojo_ok(self):
        # @ConfigurationProperties POJO：字段默认值（第 8 项豁免）+ 三行注释 → PASS
        self.assertEqual(_run_single("PropsOk.java", CONFIG_PROPS_OK), 0)

    def test_throws_exception_test_class_exempt(self):
        # test 目录下 throws Exception → 豁免（exit 0，§Exception test 类允许）
        import tempfile
        import pathlib
        with tempfile.TemporaryDirectory() as td:
            src = pathlib.Path(td) / "src" / "test"
            src.mkdir(parents=True)
            (src / "MyTest.java").write_text(
                "package test;\n"
                "public class MyTest {\n"
                "    public void setUp() throws Exception {}\n"
                "}\n", encoding="utf-8")
            self.assertEqual(fc.main([str(pathlib.Path(td) / "src")]), 0)

    # ---- --check-commit（commit-content.md）----

    def test_check_commit_task_format_pass(self):
        # 合规 type(scope): T-xxx → PASS（exit 0）
        self.assertEqual(_run_commit_check("feat(gate): T-015 提交信息规范收敛"), 0)

    def test_check_commit_bare_taskid_fail(self):
        # 裸「T-015 ...」（无 type 前缀）→ FAIL（exit 2，Commit Content）
        self.assertEqual(_run_commit_check("T-015 完成提交信息校验"), 2)

    def test_check_commit_non_task_pass(self):
        # 治理提交（无 T-）→ PASS（exit 0）
        self.assertEqual(_run_commit_check("style: apply format baseline"), 0)

    # ---- ISSUE-20261018-01：0 个改动 .java 时提交 leg 不得被早退跳过 ----

    def _make_repo(self, td, subject, files):
        subprocess.run(["git", "init", "-q", td], check=True)
        subprocess.run(["git", "-C", td, "config", "user.email", "t@example.com"], check=True)
        subprocess.run(["git", "-C", td, "config", "user.name", "t"], check=True)
        subprocess.run(["git", "-C", td, "config", "commit.gpgsign", "false"], check=True)
        for name, text in files.items():
            p = pathlib.Path(td) / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        subprocess.run(["git", "-C", td, "add", "-A"], check=True)
        subprocess.run(["git", "-C", td, "commit", "-q", "-m", subject], check=True)

    def test_check_commit_runs_when_changed_java_empty(self):
        # 提交后工作树干净（changed .java = 0）：提交 leg 必须仍校验该提交，
        # 且提交后复跑仍校验（回归 ISSUE-20261018-01）。
        with tempfile.TemporaryDirectory() as td:
            self._make_repo(td, "T-015 完成提交信息校验", {"A.java": "class A {}\n"})
            for _ in range(2):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    code = fc.main([td, "--changed", "--check-commit"])
                self.assertEqual(code, 2, out.getvalue())
                self.assertIn("[FAIL]", out.getvalue())
                self.assertIn("T-015", out.getvalue())
                self.assertIn("提交 leg 仍执行", out.getvalue())

    def test_not_applicable_message_on_non_java_change(self):
        # 只改非 Java 文件：显式输出 not-applicable，而不是静默 changed:0 / PASS；
        # 未传 --check-commit 时不得声称提交 leg 会执行。
        with tempfile.TemporaryDirectory() as td:
            self._make_repo(td, "docs: 初始", {"README.md": "x\n"})
            (pathlib.Path(td) / "README.md").write_text("y\n", encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = fc.main([td, "--changed"])
            self.assertEqual(code, 0)
            self.assertIn("NOT-APPLICABLE", out.getvalue())
            self.assertIn("不适用", out.getvalue())
            self.assertNotIn("提交 leg", out.getvalue())


class TestDuplicationCheck(unittest.TestCase):
    """第 23 项：结构相似重复实现（L1，参考 dupehound 方法论）。"""

    def test_norm_tokens_blinds_identifiers_literals(self):
        toks = fc._norm_tokens("public int calc(int a, int b) { int sum = a + b; if (sum > 100) { return sum * 2; } return sum; }")
        self.assertIn("$ID", toks)
        self.assertIn("$LIT", toks)
        self.assertIn("public", toks)
        self.assertIn("if", toks)
        self.assertNotIn("calc", toks)   # 方法名/标识符被盲化
        self.assertNotIn("100", toks)    # 字面量被盲化

    def test_extract_functions_skips_constructors(self):
        src = """package x;
public class A {
    public A() { this.y = 1; }
    public int calc(int a, int b) {
        int sum = a + b;
        return sum;
    }
}
"""
        funcs = fc._extract_functions(src)
        names = [f[0] for f in funcs]
        self.assertEqual(names, ["calc"])
        self.assertGreater(len(funcs[0][2]), 0)   # 捕获了 body tokens

    def test_extract_functions_single_line(self):
        src = "public int one() { return 1; }"
        funcs = fc._extract_functions(src)
        self.assertEqual([f[0] for f in funcs], ["one"])

    def test_check_duplicates_detects_renamed_reimpl(self):
        # 存量 A.calc（提交态）；B.compute 与 calc 同骨架改标识符/字面量 → WARN
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "A.java").write_text(
                "package x;\npublic class A {\n"
                "    public int calc(int a, int b) {\n"
                "        int total = a + b;\n"
                "        if (total > 100) {\n"
                "            return total * 2;\n"
                "        }\n"
                "        return total;\n"
                "    }\n"
                "}\n", encoding="utf-8")
            changed = root / "B.java"
            changed.write_text(
                "package x;\npublic class B {\n"
                "    public int compute(int x, int y) {\n"
                "        int sum = x + y;\n"
                "        if (sum > 50) {\n"
                "            return sum * 3;\n"
                "        }\n"
                "        return sum;\n"
                "    }\n"
                "}\n", encoding="utf-8")
            findings = []
            fc.check_duplicates(root, [changed], findings)
        self.assertTrue(any("结构近似既有函数" in msg for sev, msg in findings),
                        findings)

    def test_check_duplicates_distinct_no_warn(self):
        # 改动函数与存量函数骨架不同 → 无 WARN
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / "A.java").write_text(
                "public int calc(int a, int b) {\n int t = a + b;\n return t; }\n", encoding="utf-8")
            changed = root / "B.java"
            changed.write_text(
                "public String build(String s) { return s.trim(); }\n", encoding="utf-8")
            findings = []
            fc.check_duplicates(root, [changed], findings)
        self.assertEqual(findings, [])

    def test_check_duplicates_none_changed_skips(self):
        # changed_files=None（全量模式）→ 跳过重复检查（防存量债噪音）
        findings = []
        fc.check_duplicates(pathlib.Path("."), None, findings)
        self.assertEqual(findings, [])

def _tmp_src(fname, content):
    td = tempfile.mkdtemp()
    src = pathlib.Path(td) / "src"
    src.mkdir()
    (src / fname).write_text(content, encoding="utf-8")
    return src


# ======================================================================
# Gate Result Contract V1（frozen 2026-09-30）— Failure-Proof
#
# 目的：证明 Result Contract 是真实出口，而非装饰。
# 若有人改动检查规则、exit 语义，或删掉任一路径的 Result 产出，以下测试必挂。
#
# 硬约束（见 reports/proposals/P79-CONTRACT-EVALUATOR-V1.md 附节）：
#   exit code 是进程通信机制，不是 Result Contract -> 不得用 exit 反推 outcome
#   stage 与 outcome 正交
#   facts 是判定依据（Runner 可依赖），diagnostics 仅审计（Runner 不得依赖）
# ======================================================================


def _result(src_dir, extra=None):
    """运行 --json 并返回 (exit_code, 解析后的 Result dict)。"""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = fc.main([str(src_dir), "--json"] + (extra or []))
    lines = [ln for ln in buf.getvalue().splitlines() if ln.strip()]
    assert lines, "stdout 无结构化结果 —— Result Contract 出口缺失"
    return code, json.loads(lines[-1])


class TestGateResultContract(unittest.TestCase):

    def test_schema_shape_is_exact(self):
        # Schema 冻结：gate/stage/outcome/facts/diagnostics，键集不得增删。
        _, r = _result(_tmp_src("Bad.java", ONE_LINE_JAVADOC))
        self.assertEqual(set(r), {"gate", "stage", "outcome", "facts", "diagnostics"})
        self.assertEqual(r["gate"], "format-check")
        self.assertIn(r["stage"], {"input", "check", "env", "unclassified"})
        self.assertIn(r["outcome"], {"passed", "warned", "failed", "not-applicable"})
        # 本 gate 4/4 路径可确定归类 -> 永不产生 unclassified
        self.assertNotEqual(r["stage"], "unclassified")

    def test_input_path_is_stage_input_not_check(self):
        # 关键消歧：源目录不存在与检查失败同为 exit 2，仅靠 stage 可区分。
        code, r = _result("/no/such/dir-xyz")
        self.assertEqual(code, 2)
        self.assertEqual((r["stage"], r["outcome"]), ("input", "failed"))

    def test_check_failure_is_stage_check(self):
        code, r = _result(_tmp_src("Bad.java", ONE_LINE_JAVADOC))
        self.assertEqual(code, 2)
        self.assertEqual((r["stage"], r["outcome"]), ("check", "failed"))
        self.assertEqual(r["facts"]["FAIL"], 1)
        self.assertEqual(r["facts"]["WARN"], 0)

    def test_check_warned(self):
        code, r = _result(_tmp_src("Bad.java", MAP_PAYLOAD))
        self.assertEqual(code, 1)
        self.assertEqual((r["stage"], r["outcome"]), ("check", "warned"))
        self.assertEqual(r["facts"]["FAIL"], 0)

    def test_check_passed(self):
        code, r = _result(_tmp_src("Clean.java", CLEAN))
        self.assertEqual(code, 0)
        self.assertEqual((r["stage"], r["outcome"]), ("check", "passed"))
        # passed 路径的 facts 键集同样受约束（否则删键不会被任何测试发现）
        self.assertEqual(set(r["facts"]), {"FAIL", "WARN"})
        self.assertEqual(r["facts"], {"FAIL": 0, "WARN": 0})

    def test_outcome_is_not_derived_from_exit_code(self):
        # 硬约束的直接反证：exit 2 既可能是 input+failed，也可能是 check+failed。
        # 两者 stage 与 facts 均不同 -> 证明 Runner 不能用 exit 反推 outcome。
        c1, r1 = _result("/no/such/dir-xyz")
        c2, r2 = _result(_tmp_src("Bad.java", ONE_LINE_JAVADOC))
        self.assertEqual(c1, c2)
        self.assertNotEqual(r1["stage"], r2["stage"])
        self.assertNotEqual(r1["facts"], r2["facts"])

    def test_diagnostics_carries_detail_facts_stays_minimal(self):
        # facts = 判定依据（仅计数）；diagnostics = 审计明细。职责不得互换。
        _, r = _result(_tmp_src("Bad.java", ONE_LINE_JAVADOC))
        self.assertEqual(set(r["facts"]), {"FAIL", "WARN"})
        self.assertEqual(len(r["diagnostics"]["findings"]), 1)
        self.assertIn("severity", r["diagnostics"]["findings"][0])

    def test_not_applicable_when_no_changed_files(self):
        import subprocess
        with tempfile.TemporaryDirectory() as td:
            repo = pathlib.Path(td)
            subprocess.run(["git", "init", "-q", td], check=True)
            for k, v in (("user.email", "t@example.com"), ("user.name", "t"),
                         ("commit.gpgsign", "false")):
                subprocess.run(["git", "-C", td, "config", k, v], check=True)
            (repo / "A.java").write_text(CLEAN, encoding="utf-8")
            subprocess.run(["git", "-C", td, "add", "-A"], check=True)
            subprocess.run(["git", "-C", td, "commit", "-qm", "init"], check=True)
            code, r = _result(repo, ["--changed"])
        self.assertEqual(code, 0)
        self.assertEqual((r["stage"], r["outcome"]), ("check", "not-applicable"))
        self.assertEqual(r["facts"], {"changed": 0})

    def test_json_flag_does_not_change_exit_semantics(self):
        # 回归防护：新增出口不得改动既有 exit 行为。
        src = _tmp_src("Bad.java", ONE_LINE_JAVADOC)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            plain = fc.main([str(src)])
        code_json, _ = _result(src)
        self.assertEqual(plain, 2)
        self.assertEqual(code_json, 2)



# ======================================================================
# 审计 N1：--changed 采集必须看见未跟踪目录内的 .java（独立 Gate fix）
#
# 缺陷：`git status --porcelain` 默认把**未跟踪目录**折叠成单条目录条目
# （`?? newmod/`），按 .java 后缀过滤时整条丢弃 —— 全新目录中的 .java
# 完全逃过门禁。修复：采集时加 `-uall` 展开为逐文件条目。
#
# 本类只测 Gate 自身的采集语义，**不涉及** Runtime 契约
# （Runner cwd / Registry / Interpreter 均未改动）。
# ======================================================================


class TestChangedFileCollection(unittest.TestCase):
    """直接测 _changed_java_files 的采集口径（四类场景）。"""

    def setUp(self):
        import subprocess as sp
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        for cmd in (["git", "init", "-q", str(self.root)],
                    ["git", "-C", str(self.root), "config", "user.email", "t@example.com"],
                    ["git", "-C", str(self.root), "config", "user.name", "t"],
                    ["git", "-C", str(self.root), "config", "commit.gpgsign", "false"]):
            sp.run(cmd, check=True, capture_output=True)
        (self.root / "README.md").write_text("x\n", encoding="utf-8")
        sp.run(["git", "-C", str(self.root), "add", "-A"], check=True, capture_output=True)
        sp.run(["git", "-C", str(self.root), "commit", "-qm", "init"],
               check=True, capture_output=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _commit_all(self, msg="wip"):
        import subprocess as sp
        sp.run(["git", "-C", str(self.root), "add", "-A"], check=True, capture_output=True)
        sp.run(["git", "-C", str(self.root), "commit", "-qm", msg],
               check=True, capture_output=True)

    def _names(self):
        got = fc._changed_java_files(self.root)
        return sorted(p.name for p in got) if got is not None else None

    def test_1_untracked_single_java(self):
        (self.root / "A.java").write_text("class A {}\n", encoding="utf-8")
        self.assertEqual(self._names(), ["A.java"])

    def test_2_java_inside_untracked_directory_is_collected(self):
        # 回归 N1：修复前返回 []（目录条目被 .java 过滤丢弃）
        d = self.root / "newmod"
        d.mkdir()
        (d / "C.java").write_text("class C {}\n", encoding="utf-8")
        (d / "note.txt").write_text("x\n", encoding="utf-8")
        self.assertEqual(self._names(), ["C.java"], "未跟踪目录中的 .java 必须被采集")

    def test_3_tracked_modified_java(self):
        (self.root / "A.java").write_text("class A {}\n", encoding="utf-8")
        self._commit_all("add A")
        (self.root / "A.java").write_text("class A { int x; }\n", encoding="utf-8")
        self.assertEqual(self._names(), ["A.java"])

    def test_4_deleted_java_kept_existing_semantics(self):
        # 删除的文件在磁盘上已不存在 -> 现有实现按 p.exists() 过滤掉
        (self.root / "A.java").write_text("class A {}\n", encoding="utf-8")
        self._commit_all("add A")
        (self.root / "A.java").unlink()
        self.assertEqual(self._names(), [], "已删除文件不应作为待检查对象")

    def test_5_unstaged_rename_collects_new_path_only(self):
        # develop 真实状态：重命名尚未暂存 -> porcelain 呈现为 ` D old` + `?? new`
        import subprocess as sp
        (self.root / "A.java").write_text("class A {}\n", encoding="utf-8")
        self._commit_all("add A")
        (self.root / "A.java").rename(self.root / "B.java")
        self.assertEqual(self._names(), ["B.java"],
                         "未暂存重命名：新路径应被采集，旧路径已不存在故过滤")

    def test_5b_staged_rename_takes_new_path(self):
        """N3b 已裁定：renamed 取**新路径**，旧路径排除。

        原为「只验证现状」（整条丢弃），现断言新 Contract。
        """
        import subprocess as sp
        (self.root / "A.java").write_text("class A {}\n", encoding="utf-8")
        self._commit_all("add A")
        sp.run(["git", "-C", str(self.root), "mv", "A.java", "B.java"],
               check=True, capture_output=True)
        self.assertEqual(self._names(), ["B.java"],
                         "renamed 必须取新路径（N3b Contract）")

    def test_6_non_git_dir_returns_none(self):
        import subprocess as sp
        with tempfile.TemporaryDirectory() as td:
            sp.run(["git", "init", "-q", td], check=True, capture_output=True)
            sp.run(["git", "-C", td, "config", "user.email", "t@example.com"],
                   check=True, capture_output=True)
            sp.run(["git", "-C", td, "config", "user.name", "t"],
                   check=True, capture_output=True)
            outside = pathlib.Path(td).parent / "not-a-repo-xyz"
            outside.mkdir(exist_ok=True)
            try:
                self.assertIsNone(fc._changed_java_files(outside))
            finally:
                outside.rmdir()

    def test_7_end_to_end_gate_detects_violation_in_untracked_dir(self):
        # 端到端：未跟踪目录中的违规文件必须被 --changed 检出
        d = self.root / "newmod"
        d.mkdir()
        (d / "Bad.java").write_text(
            "class Bad {\n    /** \u5355\u884c */\n    void go() {}\n}\n", encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = fc.main([str(self.root), "--changed", "--json"])
        payload = json.loads([ln for ln in buf.getvalue().splitlines() if ln.strip()][-1])
        self.assertEqual(payload["stage"], "check")
        self.assertEqual(payload["outcome"], "failed",
                         "未跟踪目录中的违规 .java 不得逃过门禁")
        self.assertGreaterEqual(payload["facts"]["FAIL"], 1)
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()