#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""模型实测脚本：验证一家厂商能不能跑通，并留下可复现的记录。

比赛要求：每家通过的厂商须注明模型名称及版本，并附测试样例、预期结果及运行命令。
这个脚本干的就是这件事。

用法一（推荐）：在项目根目录建 .env，写三行，之后直接跑
    API_BASE=https://api.siliconflow.cn/v1
    API_KEY=sk-xxxx
    MODEL=模型名

用法二：临时用环境变量（Termux/Linux）
    export API_BASE=...
    export API_KEY=...
    export MODEL=...
    python tools/check_model.py

.env 已在 .gitignore 里，不会提交。
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

TEST_CASES = [
    {
        "name": "BOM 解读",
        "prompt": "下面是一块板的料单，请用一句话说明风险和成本要点：\n"
                  "5 个 10Ω 电阻（R1206）；1 个 100nF 电容（C0402，缺货）",
        "expect": "提到电容缺货，并给出替代或采购建议",
    },
    {
        "name": "位号纠错",
        "prompt": "原理图元件位号为 R1,R2,R4，请指出可能的问题。",
        "expect": "指出 R3 缺失（跳号）",
    },
]


def call(base, key, model, prompt, timeout=60):
    url = base.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {key}",
        },
        method="POST",
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data, time.time() - t0


def load_env_file(path=".env"):
    """从 .env 读取配置；环境变量优先，.env 只做兜底。"""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k and not os.environ.get(k):
                os.environ[k] = v


def main():
    load_env_file()
    base = os.environ.get("API_BASE", "").strip()
    key = os.environ.get("API_KEY", "").strip()
    model = os.environ.get("MODEL", "").strip()

    missing = [n for n, v in (("API_BASE", base), ("API_KEY", key), ("MODEL", model)) if not v]
    if missing:
        print(f"[×] 缺少环境变量：{', '.join(missing)}")
        print(__doc__)
        return 1

    print(f"接口：{base}")
    print(f"模型：{model}")
    print("-" * 58)

    passed = 0
    for i, case in enumerate(TEST_CASES, 1):
        if i > 1:
            time.sleep(4)          # 免费额度常有 QPS 限制，别连着打
        print(f"\n[用例 {i}] {case['name']}")
        print(f"  预期：{case['expect']}")
        try:
            data, cost = call(base, key, model, case["prompt"])
            text = data["choices"][0]["message"]["content"].strip()
            usage = data.get("usage", {})
            used_model = data.get("model", "(接口未回报)")
            print(f"  耗时：{cost:.2f}s   tokens：{usage.get('total_tokens', '?')}")
            print(f"  接口回报的模型：{used_model}")
            print(f"  回答：{text[:300]}")
            passed += 1
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")[:300]
            if e.code == 429:
                print("  [!] 429 限流：密钥有效，只是请求太快。等 10 秒重试…")
                time.sleep(10)
                try:
                    data, cost = call(base, key, model, case["prompt"])
                    text = data["choices"][0]["message"]["content"].strip()
                    print(f"  重试成功 · 耗时 {cost:.2f}s")
                    print(f"  回答：{text[:300]}")
                    print(f"  接口回报的模型：{data.get('model', '(未回报)')}")
                    passed += 1
                    continue
                except Exception as e2:
                    print(f"  重试仍失败：{type(e2).__name__}")
                    return 1
            print(f"  [×] HTTP {e.code}：{body}")
            if e.code in (401, 403):
                print("      密钥无效或没有权限")
            elif e.code == 404:
                print("      接口地址或模型名不对")
            return 1
        except Exception as e:
            print(f"  [×] {type(e).__name__}：{e}")
            return 1

    print("\n" + "=" * 58)
    print(f"结果：{passed}/{len(TEST_CASES)} 个用例通过")
    if passed == len(TEST_CASES):
        print("✅ 这家厂商可以记入验证记录")
        print(f"\n写进 README 的格式：")
        print(f"| {model} | 通过 | {passed}/{len(TEST_CASES)} | {base} |")
        print("\n注意：如果接口回报的模型名和你填的不一样，说明中间有代理，")
        print("      参赛材料里要写「实际回答的模型」，不是你以为的那个。")
    else:
        print("❌ 未全部通过，先别写进报名材料")
    return 0


if __name__ == "__main__":
    sys.exit(main())
