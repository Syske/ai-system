#!/usr/bin/env python3
"""派生式检查注册表一致性校验（A3 / t86）——单一事实来源，消除硬编码计数连坐。

背景：`tools/checks/_entries()` 是生产注册表（全部检查），`CHANGE_CHECK_NAMES`
是 change 档的子集清单（P112 有意设计：change ⊂ full，二者**不相等**）。旧测试
在三处（test_check_scopes/test_card_sync/test_spec_drift/test_scope_guard）各写
魔法数字 `== 42`，每加一个检查器就要同步改多处，债务高、易漏。

本模块把「注册表健康」的表达集中到一处，全部从生产注册表派生：

不变量（对真实注册表恒应成立）：
  1) `_entries()` 条目名不得重复；
  2) `CHANGE_CHECK_NAMES` 不得重名；
  3) 每个 `CHANGE_CHECK_NAMES` 必须已注册进 `_entries()`（不得悬挂）；
  4) 每条 entry 至少登记一条执行腿（repo / environment）。

反例能力：`registry_problems()` 还接受可选 `expected` 全量名单——给定时期望与
实际集合必须精确相等（多一项/少一项都会被判出），配合重名检测，证明本校验
能抓住「多 / 少 / 重名」漂移，而非恒真断言（见 test_check_scopes.TestRegistryDrift）。
"""

from collections import Counter


def _dups(names):
    """返回出现次数 >1 的名字（排序）。"""
    return sorted(n for n, c in Counter(names).items() if c > 1)


def registry_problems(entry_names, change_names, expected=None):
    """返回注册表问题列表；空列表 = 一致。纯函数，可被负例注入假数据。"""
    problems = []
    dup_entry = _dups(list(entry_names))
    if dup_entry:
        problems.append(f"_entries() 名重复: {dup_entry}")
    dup_change = _dups(list(change_names))
    if dup_change:
        problems.append(f"CHANGE_CHECK_NAMES 重名: {dup_change}")
    missing = sorted(n for n in change_names if n not in set(entry_names))
    if missing:
        problems.append(f"CHANGE_CHECK_NAMES 中未注册进 _entries()（悬挂名）: {missing}")
    if expected is not None:
        extra = sorted(set(entry_names) - set(expected))
        lack = sorted(set(expected) - set(entry_names))
        if extra or lack:
            problems.append(f"与期望全量名单不符——多出: {extra}; 缺少: {lack}")
    return problems


def assert_registry_consistent(tc, entries=None, change_names=None):
    """供各测试类调用：断言生产注册表满足全部派生不变量（无硬编码计数）。"""
    if entries is None:
        from checks import _entries

        entries = _entries({}, {})
    if change_names is None:
        from checks import CHANGE_CHECK_NAMES

        change_names = list(CHANGE_CHECK_NAMES)

    names = [name for name, _ in entries]
    problems = registry_problems(names, list(change_names))
    legless = [name for name, legs in entries if not legs]
    if legless:
        problems.append(f"存在无执行腿的条目: {legless}")
    tc.assertEqual([], problems, "检查注册表不一致：\n  - " + "\n  - ".join(problems))
    return names
