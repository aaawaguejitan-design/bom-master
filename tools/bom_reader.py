#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BOM Master 核心读取器。

支持两种真实输入：
  1) .epro2 工程包（4.1.128 起是普通 zip，内含 .epru 文本流；早期为 7z 套 zip）
  2) .eprj3 文件夹化工程（内含 .esch2 图页文件）

工程文件的真实结构（实测自 嘉立创 EDA 专业版 4.1.126 导出的工程）：
  · 整个文件是一串 JSON 记录，用 "||" 分隔
  · 记录两两成对：第一条是「头」（含 type / id / ticket），紧跟的第二条是「数据体」
  · 属性是独立的 ATTR 记录，数据体里的 parentId 指向它所属的对象 id
  · 用 DOCHEAD 记录切分文档：SCH_PAGE 里才放 COMPONENT（原理图元件）

用法：
    py tools\\bom_reader.py <工程路径> [-o 料单.csv]
"""
import json
import os
import re
import io
import zipfile
import sys
import unicodedata
from collections import OrderedDict, defaultdict

def dw(text):
    """终端显示宽度：全角算两格。"""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in str(text))


def pad(text, width):
    return str(text) + " " * max(0, width - dw(text))


WANTED_ATTRS = ("Designator", "Value", "Footprint", "Name",
                "Manufacturer Part", "Manufacturer", "Supplier Part", "Supplier")


def iter_objects(text):
    """把文本流切成 (头, 体) 对。"""
    dec = json.JSONDecoder()
    flat, i = [], 0
    while i < len(text):
        while i < len(text) and text[i] not in "{[":
            i += 1
        if i >= len(text):
            break
        try:
            obj, end = dec.raw_decode(text, i)
        except json.JSONDecodeError:
            i += 1
            continue
        flat.append(obj)
        i = end

    objs = []
    for idx, rec in enumerate(flat):
        if not isinstance(rec, dict) or "type" not in rec:
            continue
        body = {}
        if idx + 1 < len(flat) and isinstance(flat[idx + 1], dict) and "type" not in flat[idx + 1]:
            body = flat[idx + 1]
        objs.append((rec, body))
    return objs


def split_docs(objs):
    """按 DOCHEAD 切分成文档段。没有 DOCHEAD 的文件（如 .esch2）整体算一段。"""
    docs, cur = [], {"docType": "UNKNOWN", "uuid": "", "items": []}
    has_head = any(h.get("type") == "DOCHEAD" for h, _ in objs)
    if not has_head:
        cur["items"] = objs
        return [cur]
    for h, b in objs:
        if h.get("type") == "DOCHEAD":
            if cur["items"]:
                docs.append(cur)
            cur = {"docType": b.get("docType"), "uuid": b.get("uuid"), "items": []}
        else:
            cur["items"].append((h, b))
    if cur["items"]:
        docs.append(cur)
    return docs


def attr_owner(body):
    """属性挂在谁身上：符号/器件层用 partId，图页层用 parentId。"""
    return body.get("parentId") or body.get("partId") or ""


def attrs_by_parent(items):
    m = defaultdict(dict)
    for h, b in items:
        if h.get("type") == "ATTR":
            m[attr_owner(b)][b.get("key")] = b.get("value")
    return m


def read_device_meta(doc_items):
    """DEVICE 文档的 META 里放着封装名、厂商、立创料号。"""
    for h, b in doc_items:
        if h.get("type") == "META":
            attrs = b.get("attributes") or {}
            fp = None
            raw = attrs.get("FootprintName")
            if raw:
                try:
                    fp = json.loads(raw).get("name")
                except Exception:
                    fp = None
            return {
                "symbol": attrs.get("Symbol", "") or "",
                "value": attrs.get("Value", "") or "",
                "footprint": fp or "",
                "manufacturer_part": attrs.get("Manufacturer Part", "") or "",
                "manufacturer": attrs.get("Manufacturer", "") or "",
                "supplier_part": attrs.get("Supplier Part", "") or "",
                "supplier": attrs.get("Supplier", "") or "",
                "description": attrs.get("Description", "") or "",
            }
    return {}


def read_components(path):
    """返回 [(位号, 值, 封装, 器件id)]。"""
    # 统一成 (来源名, 原始字节) 列表：目录、.esch2/.epcb2、.epro2 包都走同一条路
    sources = []
    if os.path.isdir(path):
        for cur_dir, _, names in os.walk(path):
            for n in sorted(names):
                if n.lower().endswith((".esch2", ".epru", ".epcb2")):
                    p = os.path.join(cur_dir, n)
                    sources.append((p, open(p, "rb").read()))
    else:
        raw = open(path, "rb").read()
        if raw[:2] == b"PK":          # 4.1.128 起导出的 .epro2 就是一个普通 zip
            try:
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    for n in z.namelist():
                        if n.lower().endswith((".esch2", ".epru", ".epcb2")):
                            sources.append((f"{path}!{n}", z.read(n)))
            except zipfile.BadZipFile:
                pass
        if not sources:
            sources.append((path, raw))

    comps = []
    for t, raw in sources:
        for enc in ("utf-8-sig", "utf-8", "gb18030"):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                text = raw.decode("utf-8", "replace")

        docs = split_docs(iter_objects(text))

        # 先把器件文档的元数据收集起来：device uuid -> 封装/厂商/料号
        device_meta = {}
        for doc in docs:
            if doc["docType"] == "DEVICE":
                device_meta[doc["uuid"]] = read_device_meta(doc["items"])

        # 器件 -> 符号：DEVICE 的 META 里记着它自己的 Symbol uuid
        symbol_to_device = {}
        for dev_uuid, dm in device_meta.items():
            if dm.get("symbol"):
                symbol_to_device[dm["symbol"]] = dev_uuid

        # 符号文档里：PART id -> 所属符号文档 uuid
        part_to_symbol = {}
        for doc in docs:
            if doc["docType"] != "SYMBOL":
                continue
            for h, _ in doc["items"]:
                if h.get("type") == "PART":
                    part_to_symbol[h.get("id")] = doc["uuid"]

        part_to_device = {pid: symbol_to_device.get(su, "")
                          for pid, su in part_to_symbol.items()}

        for doc in docs:
            if doc["docType"] not in ("SCH_PAGE", "UNKNOWN"):
                continue
            amap = attrs_by_parent(doc["items"])
            for h, body in doc["items"]:
                if h.get("type") != "COMPONENT":
                    continue
                a = amap.get(h.get("id"), {})
                desig = (a.get("Designator") or "").strip()
                if not desig:          # 没位号的多半是图框/标题栏，跳过
                    continue
                part_id = (body.get("partId") or "").strip()
                dev_uuid = part_to_device.get(part_id, "")
                dm = device_meta.get(dev_uuid, {})
                comps.append({
                    "designator": desig,
                    "value": (a.get("Value") or "").strip() or (dm.get("value") or "").strip(),
                    "footprint": dm.get("footprint", "") or (a.get("Footprint") or "").strip(),
                    "manufacturer_part": dm.get("manufacturer_part", ""),
                    "manufacturer": dm.get("manufacturer", ""),
                    "supplier_part": dm.get("supplier_part", ""),
                })
    return comps


def natural_key(designator):
    """位号按“字母前缀 + 数字”自然排序：R2 排在 R10 前面。"""
    m = re.match(r"^([A-Za-z_]+)(\d+)$", designator)
    return (m.group(1).upper(), int(m.group(2))) if m else (designator.upper(), 0)


def merge(comps):
    """同值同器件归并：R1,R2,R3 -> 一行 ×3。"""
    groups = OrderedDict()
    for c in comps:
        key = (c["value"], c["footprint"], c.get("manufacturer_part", ""))
        groups.setdefault(key, []).append(c["designator"])
    rows = []
    for (value, fp, mp), desigs in groups.items():
        rows.append({
            "quantity": len(desigs),
            "value": value or "(空)",
            "footprint": fp or "(空)",
            "manufacturer_part": mp,
            "designators": ",".join(sorted(desigs, key=natural_key)),
        })
    return rows


def check(comps):
    """体检：返回 [(问题类型, 说明), ...]。"""
    problems = []

    # 1) 位号重复
    seen = defaultdict(list)
    for c in comps:
        seen[c["designator"]].append(c)
    for d, lst in seen.items():
        if len(lst) > 1:
            problems.append(("位号重复", f"{d} 出现了 {len(lst)} 次，会导致贴片错位"))

    # 2) 参数缺失：值和料号都没有，才是真的买不到
    for c in comps:
        if not c["value"] and not c.get("manufacturer_part"):
            problems.append(("参数缺失", f"{c['designator']} 既没有值也没有料号，料单里买不到东西"))

    # 3) 封装缺失：全都没绑时只提示一次（多半是自建符号没关联器件库）
    no_fp = [c["designator"] for c in comps if not c["footprint"]]
    if no_fp and len(no_fp) == len(comps):
        problems.append(("封装缺失", f"全部 {len(comps)} 个元件都没绑封装，"
                                     f"通常是自建符号没关联器件，先确认库引用"))
    else:
        for d in no_fp:
            problems.append(("封装缺失", f"{d} 没绑封装，画不了板"))

    # 4) 位号跳号（按字母前缀分组，看编号是否连续）
    groups = defaultdict(list)
    for c in comps:
        m = re.match(r"^([A-Za-z_]+)(\d+)$", c["designator"])
        if m:
            groups[m.group(1).upper()].append(int(m.group(2)))
    for prefix, nums in groups.items():
        if len(nums) < 2:
            continue
        nums = sorted(set(nums))
        missing = [n for n in range(nums[0], nums[-1] + 1) if n not in nums]
        if missing:
            show = ",".join(f"{prefix}{n}" for n in missing[:6])
            more = f" 等 {len(missing)} 个" if len(missing) > 6 else ""
            problems.append(("位号跳号", f"{prefix} 系列缺 {show}{more}，确认是不是删元件忘重组编号"))

    # 5) 封装与料号冲突：同一个料号被给了不同封装
    by_mp = defaultdict(set)
    for c in comps:
        if c.get("manufacturer_part"):
            by_mp[c["manufacturer_part"]].add(c["footprint"])
    for mp, fps in by_mp.items():
        if len(fps) > 1:
            problems.append(("封装冲突", f"料号 {mp} 同时挂了 {len(fps)} 种封装：{', '.join(sorted(fps))}"))

    return problems


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not args:
        print(__doc__)
        return 1
    path = args[0]
    out_csv = None
    if "-o" in sys.argv:
        out_csv = sys.argv[sys.argv.index("-o") + 1]

    if not os.path.exists(path):
        print(f"[×] 路径不存在：{path}")
        return 1

    comps = read_components(path)
    print(f"读出元件：{len(comps)} 个")
    if not comps:
        print("没有找到带位号的元件。确认一下这个工程里是否画了原理图。")
        return 1

    rows = merge(comps)
    print(f"归并后：{len(rows)} 行\n")
    headers = ["数量", "值", "封装", "厂商料号", "位号"]
    cells = [[str(r["quantity"]), r["value"], r["footprint"], r["manufacturer_part"], r["designators"]]
             for r in rows]
    widths = [max(dw(h), max((dw(c[i]) for c in cells), default=0)) for i, h in enumerate(headers)]
    total = sum(widths) + len(widths) - 1

    if total <= 34:
        print("".join(pad(h, w) + " " for h, w in zip(headers[:-1], widths[:-1])) + headers[-1])
        print("-" * total)
        for c in cells:
            print("".join(pad(c[i], widths[i]) + " " for i in range(len(c) - 1)) + c[-1])
    else:
        # 窄屏：一行一格，手机上好读
        for i, c in enumerate(cells, 1):
            print(f"[{i}] {c[0]} 个 · {c[1]}")
            print(f"    封装：{c[2]}   料号：{c[3] or '-'}")
            print(f"    位号：{c[4]}")

    problems = check(comps)
    print(f"\n体检结果：{len(problems)} 个问题")
    if not problems:
        print("  ✓ 没发现问题（位号、参数、封装、料号都对得上）")
    for kind, detail in problems:
        print(f"  · [{kind}] {detail}")

    # ===== AI 简报 =====
    if "--explain" in sys.argv:
        print()
        print("-" * 46)
        print("AI 简报")
        print("-" * 46)
        summary = "，".join(f"{r['value']}×{r['quantity']}({r['footprint']})" for r in rows)
        detail = "；".join(f"[{k}] {d}" for k, d in problems) or "无"
        prompt = (
            "这是一块 PCB 的料单摘要和自动体检结果，请写给准备下单的人看的一段白话简报。\n\n"
            "要求：\n"
            "1. 第一句必须直接回答：能不能直接下单。\n"
            "2. 如果不能，只讲最要紧的一个问题，并给出下一步具体动作。\n"
            "3. 不要罗列全部问题，不要用标题，不要用 markdown 语法。\n"
            "4. 不超过 120 字，语气像同事说话，别客套。\n\n"
            f"料单：{summary}\n"
            f"体检：{detail}\n"
        )
        try:
            import llm
            print(llm.chat(prompt))
        except Exception as e:
            name = type(e).__name__
            if name == "NotConfigured":
                print("（未配置模型，跳过。先在 .env 里填 API_BASE / API_KEY / MODEL）")
            else:
                print(f"（简报生成失败：{name}）")
        print("-" * 46)

    if out_csv:
        import csv
        with open(out_csv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["数量", "值", "封装", "厂商料号", "位号"])
            for r in rows:
                w.writerow([r["quantity"], r["value"], r["footprint"],
                            r["manufacturer_part"], r["designators"]])
        print(f"\n已写出：{out_csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
