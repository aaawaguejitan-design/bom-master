#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成一个大工程测试样例（60 元件），用于验证性能与归并正确性。

输出：tests/fixtures/large.eprj3/
注意：这是合成数据，不是真实电路，只用于压力与正确性测试。
"""
import json
import os

SPEC = [
    ("R", 20, "10k", "R0603"),
    ("R", 10, "4.7k", "R0603"),
    ("R", 5, "1M", "R0805"),
    ("C", 12, "100nF", "C0603"),
    ("C", 5, "10uF", "C0805"),
    ("LED", 8, "Red", "LED0805"),
]


def build():
    recs, ticket, n = [], 1, 0
    for prefix, count, value, footprint in SPEC:
        start = n + 1
        for i in range(start, start + count):
            n += 1
            cid = f"c{n}"
            recs.append(({"type": "COMPONENT", "ticket": ticket, "id": cid},
                         {"partId": f"{prefix}.1", "x": i * 10, "y": 0}))
            ticket += 1
            for key, val in (("Designator", f"{prefix}{i}"),
                             ("Value", value),
                             ("Footprint", footprint)):
                recs.append(({"type": "ATTR", "ticket": ticket, "id": f"a{ticket}"},
                             {"parentId": cid, "key": key, "value": val}))
                ticket += 1
    return recs


def main():
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "tests", "fixtures", "large.eprj3")
    os.makedirs(os.path.join(root, "sch"), exist_ok=True)
    recs = build()
    text = "||".join(json.dumps(h, ensure_ascii=False) + "||" + json.dumps(b, ensure_ascii=False)
                     for h, b in recs)
    with open(os.path.join(root, "sch", "page1.esch2"), "w", encoding="utf-8") as f:
        f.write(text)
    with open(os.path.join(root, "large.eprj3"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"format": "V3", "name": "large"}, ensure_ascii=False))
    print(f"已生成：{root}，记录数 {len(recs)}")


if __name__ == "__main__":
    main()
