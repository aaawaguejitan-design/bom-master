#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一条命令跑完所有测试案例，输出汇总表。

用法：
    python tools/demo.py

演示视频里也就用这一条，省得切来切去。
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bom_reader as B  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = [
    ("正常件", "tests/fixtures/demo.eprj3", 3, 2, 1),
    ("脏数据", "tests/fixtures/dirty.eprj3", 5, 2, 4),
    ("规模件", "tests/fixtures/large.eprj3", 60, 6, 0),
]


def run_one(path):
    t0 = time.time()
    comps = B.read_components(path)
    rows = B.merge(comps)
    problems = B.check(comps)      # 复用同一套体检逻辑，避免两处不一致
    return len(comps), len(rows), len(problems), time.time() - t0


def main():
    print("=" * 46)
    print("BOM Master · 全部案例自检")
    print("=" * 46)
    print(f"{'案例':<8}{'元件':>5}{'料单行':>7}{'问题':>6}{'耗时':>9}   结果")
    print("-" * 46)

    ok = True
    for name, rel, exp_comp, exp_rows, exp_prob in CASES:
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            print(f"{name:<8}  缺少样例：{rel}")
            ok = False
            continue
        n, rows, prob, cost = run_one(path)
        good = (n == exp_comp and rows == exp_rows and prob == exp_prob)
        ok = ok and good
        print(f"{name:<8}{n:>5}{rows:>7}{prob:>6}{cost:>8.2f}s   {'✓ 通过' if good else '× 不符'}")

    print("-" * 46)
    print("全部通过 ✓" if ok else "有案例不符合预期 ×")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
