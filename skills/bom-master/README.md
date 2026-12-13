# bom-master Skill

把 BOM Master 包成 Agent Skill，让 Agent 能直接用自然语言驱动：

> 「帮我把这块板的料单理出来」

## 安装

把整个 `skills/bom-master/` 目录复制到你的 Agent 技能目录，或在 Agent 里指定这个路径。

技能本身不含代码，只描述"什么时候、怎么调用"仓库里的 `tools/`。

## 依赖

仓库根目录的 `tools/` 必须在同一台机器上可访问（Skill 里用相对路径引用）。
