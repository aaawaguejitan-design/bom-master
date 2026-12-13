#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""极简模型调用：OpenAI 兼容接口，只用标准库。

配置优先级：环境变量 > 项目根目录的 .env
需要的三个变量：API_BASE / API_KEY / MODEL
"""
import json
import os
import urllib.error
import urllib.request


class NotConfigured(Exception):
    """没有配置模型，调用方应友好提示而不是崩掉。"""


def load_env(path=None):
    if path is None:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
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


def config():
    load_env()
    base = os.environ.get("API_BASE", "").strip()
    key = os.environ.get("API_KEY", "").strip()
    model = os.environ.get("MODEL", "").strip()
    if not (base and key and model):
        raise NotConfigured("没有配置模型（API_BASE / API_KEY / MODEL）")
    return base, key, model


def chat(prompt, system=None, max_tokens=600, timeout=60):
    base, key, model = config()
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload = {"model": model, "messages": messages,
               "temperature": 0.2, "max_tokens": max_tokens}
    req = urllib.request.Request(
        base.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()


if __name__ == "__main__":
    try:
        print(chat("用一句话说明 BOM 是什么。", max_tokens=100))
    except NotConfigured as e:
        print("未配置：", e)
