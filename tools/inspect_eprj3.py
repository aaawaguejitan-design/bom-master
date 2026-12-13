#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""探针 v2：摸清一个嘉立创 EDA 专业版 .eprj3 工程的结构。

相比 v1，重点看"元件类记录"长什么样——真实工程里第一条记录通常只是表头，
真正有用的是带位号/型号/封装的那几条。

用法：
    py tools\\inspect_eprj3.py <工程目录或 .eprj3 文件路径>

产出：
    终端报告 + 工程根目录下的 inspect_report.json
"""
import json
import os
import sys
from collections import Counter, OrderedDict

TEXT_SUFFIX = {".eprj3", ".esch2", ".epcb2", ".epan2", ".evar", ".eprj"}
REF_HINTS = ("ref", "designator", "desig", "reference", "位号")
VAL_HINTS = ("value", "name", "part", "model", "comment", "值", "型号")
FP_HINTS = ("footprint", "package", "fp", "封装")


def read_text(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace"), "utf-8(有损)"


def parse_records(text):
    """返回 (records, 解析方式)。兼容整体 JSON、JSONL、连续 JSON 三种排布。"""
    text = text.strip()
    if not text:
        return [], "空文件"
    try:
        return [json.loads(text)], "整体 JSON"
    except json.JSONDecodeError:
        pass

    records, ok = [], True
    for line in text.splitlines():
        line = line.strip().rstrip(",").strip()
        if not line or line in ("[", "]"):
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            ok = False
            break
    if ok and records:
        return records, "按行 JSON（每行一条记录）"

    dec = json.JSONDecoder()
    records, idx = [], 0
    while idx < len(text):
        while idx < len(text) and text[idx] in " \r\n\t,[]":
            idx += 1
        if idx >= len(text):
            break
        try:
            obj, end = dec.raw_decode(text, idx)
        except json.JSONDecodeError:
            break
        records.append(obj)
        idx = end
    if records:
        return records, "连续 JSON 记录"
    return [], "无法解析"


def flat_fields(obj, prefix="", out=None, depth=0, max_depth=6):
    if out is None:
        out = OrderedDict()
    if depth > max_depth:
        return out
    if isinstance(obj, dict):
        for k, v in obj.items():
            path = f"{prefix}.{k}" if prefix else k
            if path not in out:
                out[path] = []
            if len(out[path]) < 3:
                out[path].append(v)
            flat_fields(v, path, out, depth + 1, max_depth)
    elif isinstance(obj, list):
        for item in obj[:3]:
            flat_fields(item, f"{prefix}[]", out, depth + 1, max_depth)
    return out


def is_component(rec):
    if not isinstance(rec, dict):
        return False
    keys = " ".join(rec.keys()).lower()
    has_ref = any(h in keys for h in REF_HINTS)
    has_val = any(h in keys for h in VAL_HINTS + FP_HINTS)
    return has_ref and has_val


def short(v, n=60):
    s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
    return s if len(s) <= n else s[:n] + "…"


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    target = os.path.abspath(sys.argv[1])
    if not os.path.exists(target):
        print(f"[×] 路径不存在：{target}")
        return 1

    if os.path.isfile(target):
        root = os.path.dirname(target) if target.endswith(".eprj3") else os.path.dirname(target)
        single = target
    else:
        root, single = target, None
    print("=" * 60)
    print(f"工程根目录：{root}")
    print("=" * 60)

    files, suffix_stat = [], Counter()
    walk_root = root
    for cur, dirs, names in os.walk(walk_root):
        dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
        for n in names:
            p = os.path.join(cur, n)
            files.append((os.path.relpath(p, root), os.path.getsize(p)))
            suffix_stat[os.path.splitext(n)[1].lower() or "(无后缀)"] += 1

    print(f"\n[1] 共 {len(files)} 个文件")
    for suf, cnt in suffix_stat.most_common():
        print(f"    {suf:<10} {cnt} 个")
    print("\n[2] 清单：")
    for rel, size in sorted(files)[:25]:
        print(f"    {size:>8} B  {rel}")
    if len(files) > 25:
        print(f"    … 还有 {len(files)-25} 个")

    report = {"root": root, "files": len(files), "texts": []}
    for rel, size in sorted(files):
        if os.path.splitext(rel)[1].lower() not in TEXT_SUFFIX:
            continue
        text, enc = read_text(os.path.join(root, rel))
        records, mode = parse_records(text)
        print(f"\n[3] {rel}  ({size} B, {enc})")
        print(f"    解析方式：{mode}；记录数：{len(records)}")
        if not records:
            print(f"    无法解析，前 160 字符：{text[:160]!r}")
            report["texts"].append({"file": rel, "mode": mode, "records": 0, "head": text[:300]})
            continue

        # 记录类型分布
        tc = Counter()
        for r in records:
            if isinstance(r, dict):
                t = r.get("type") or r.get("Type") or r.get("kind") or "(无 type 字段)"
                tc[str(t)] += 1
        print(f"    记录类型分布：{dict(tc.most_common(8))}")

        # 元件类记录
        comps = [r for r in records if is_component(r)]
        print(f"    疑似元件记录：{len(comps)} 条")
        for i, c in enumerate(comps[:2], 1):
            print(f"      元件样本{i}：{json.dumps(c, ensure_ascii=False)[:700]}")

        # 字段总表
        allf = OrderedDict()
        for r in records:
            flat_fields(r, "", allf)
        print(f"    字段路径（共 {len(allf)} 个，列前 40）：")
        for path, vals in list(allf.items())[:40]:
            types = "/".join(sorted({type(v).__name__ for v in vals}))
            print(f"      {path:<42} {types:<10} 例：{short(vals[0])}")

        report["texts"].append({
            "file": rel, "mode": mode, "records": len(records),
            "type_dist": dict(tc.most_common(20)),
            "component_count": len(comps),
            "component_samples": [json.dumps(c, ensure_ascii=False) for c in comps[:3]],
            "fields": {p: short(v[0], 80) for p, v in list(allf.items())[:120]},
        })

    out = os.path.join(root, "inspect_report.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"\n[4] 报告已写入：{out}")
    print("    把上面终端内容整段复制发我（或发这个 json）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
