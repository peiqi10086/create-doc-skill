# create-doc-skill

> **将任意文档站点一键转换为 AI Agent 可用的智能文档 Skill**

`create-doc-skill` 是一个通用的文档技能生成器，能够将任何在线文档站点（VuePress、Docusaurus、MkDocs、Docsify、GitBook 等）自动分析并生成为 AI Agent 可检索的智能文档 Skill。它提炼自 [JeeSite Skills](https://github.com/thinkgem/skills) 的文档爬取与缓存机制，将其抽象为可复用的通用工具。

---

## 起源与致谢

本项目核心设计思想源于 [JeeSite Skills](https://github.com/thinkgem/skills) — 一套为 JeeSite 快速开发平台打造的智能文档检索系统。JeeSite Skills 在 AI 辅助开发场景中验证了以下关键能力：

- **结构化分区**：按功能模块将文档拆分为主 Skill + 多子 Skill
- **按需缓存**：3 天有效期的 HTML→Markdown 自动缓存，Token 消耗降低 60%-80%
- **智能路由**：通过触发场景、关键词、文档映射表实现精准定位
- **跨 Skill 协同**：多领域问题可同时加载多个子 Skill

`create-doc-skill` 将这些经过实战验证的模式抽象为通用工具，使**任何文档站点**都能享受同样的 AI 增强体验。

---

## 为什么使用？

你是否曾经遇到过这些问题：

- 为一个新的开源框架/库查找文档，每次都要手动搜索
- 想让 AI 助手回答基于文档的问题，但 AI 无法访问最新文档
- 不同文档站点结构各异，每次都要重新编写爬取脚本
- 文档更新后需要手动同步，费时费力

**现在，用一条命令就能搞定！**

---

## 核心亮点

### 多框架自动适配

内置主流文档框架的内容选择器，自动匹配提取正文：

| 框架 | 识别方式 |
|------|----------|
| VuePress / Vdoing | `.theme-vdoing-content` |
| Docusaurus | `article.markdown` |
| MkDocs Material | `article.md-content` |
| Docsify | `section.content` |
| GitBook | `.page-wrapper` |

无需手动分析 HTML 结构，开箱即用。

### 四阶段工作流

```
信息收集 → 站点分析 → 文件生成 → 全链路验证
```

每一步都有明确的输出和验证标准，确保生成的 Skill 可直接使用。

### 生成产物

```
<skill-name>/
├── SKILL.md                     # 主索引 — 路由表 + 子 Skill 列表
├── scripts/
│   ├── cache_docs.py            # 按需缓存（通用，仅需修改配置）
│   └── batch_cache.py           # 批量预热缓存
├── references/
│   ├── <sub-skill-1>/
│   │   └── SKILL.md             # 文档映射表 + 触发场景
│   ├── <sub-skill-2>/
│   │   └── SKILL.md
│   └── .cache/                  # 自动生成
└── assets/                      # logo 等资源（可选）
```

### 与传统方式对比

| 对比项 | 传统方式 | create-doc-skill |
|--------|----------|------------------|
| 适配新站点 | 手动编写爬虫，数小时 | 自动分析，几分钟 |
| 文档更新 | 手动重新爬取 | 3 天自动过期刷新 |
| Token 消耗 | 整篇文档加载 | 按章节拆分，降低 60%-80% |
| 多框架支持 | 每种框架单独适配 | 内置 6+ 框架选择器 |
| 图片处理 | 链接可能失效 | 自动下载缓存到本地 |

---

## 快速上手

### 前置条件

```bash
pip install requests html2text
```

### 使用方式

在 AI 编程助手中（Claude Code、Cursor、Codex、Copilot 等），直接对话创建：

```
Create a doc skill for https://example.com/docs/
```

AI Agent 将自动调用 `create-doc-skill`，依次完成：

1. **信息收集** — 确认项目名称、分区方式
2. **站点分析** — 爬取导航、匹配内容选择器
3. **文件生成** — 按模板生成 SKILL.md、cache_docs.py
4. **验证测试** — 端到端测试路由→缓存→回答流程

### 手动安装

```bash
# 克隆到 Qoder skills 目录
git clone https://github.com/peiqi10086/create-doc-skill.git ~/.qoder/skills/create-doc-skill/

# 或放到项目目录
git clone https://github.com/peiqi10086/create-doc-skill.git .qoder/skills/create-doc-skill/
```

---

## 技术原理

### 工作流程

```
用户提供文档站点 URL
  ↓
阶段 1：信息收集（项目名、URL、分区方式）
  ↓
阶段 2：站点分析（Firecrawl 爬取导航 + HTML 选择器匹配）
  ↓
阶段 3：模板化文件生成
  ├── SKILL.md（主索引 + 路由表）
  ├── references/<name>/SKILL.md（子 Skill 映射表）
  ├── scripts/cache_docs.py（通用缓存脚本，修改配置）
  └── scripts/batch_cache.py（批量预热）
  ↓
阶段 4：全链路验证
  ├── 脚本可用性测试
  ├── 缓存内容校验
  └── 端到端模拟问答
  ↓
产物：完整的可复用文档 Skill
```

### 缓存机制

- **按需缓存**：AI Agent 在回答问题时自动触发缓存
- **3 天有效期**：超时自动重新下载最新文档
- **章节拆分**：大文档自动按 `##` 标题拆分为 `__00.md`（目录） + `__01.md`~`__NN.md`（章节）
- **降级策略**：网络失败时使用过期缓存
- **权限回退**：项目目录无写入权限时自动回退到 `~/.cache/doc-skills/`

### 可扩展设计

`cache_docs.py` 中的关键配置均可自定义：

```python
# 文档站点基础 URL
DOCS_BASE_URL = "https://example.com/docs/"

# 内容选择器（支持自定义正则）
CONTENT_SELECTORS = [
    (r'<div class="my-content">(.*?)</div>', "自定义"),
    # ...
]

# 清理规则（去除导航、侧边栏等）
CONTENT_CLEAN_PATTERNS = [
    (r'<nav>.*?</nav>', "导航栏"),
    # ...
]
```

---

## 支持的文档框架

| 框架 | 典型站点 | 自动识别 |
|------|----------|:---:|
| VuePress / Vdoing | vuepress.vuejs.org | ✅ |
| Docusaurus | docusaurus.io | ✅ |
| MkDocs Material | squidfunk.github.io/mkdocs-material | ✅ |
| Docsify | docsify.js.org | ✅ |
| GitBook | docs.gitbook.com | ✅ |
| 自定义 HTML | 任意文档站点 | ✅ (手动选择器) |

---

## 目录结构

```
create-doc-skill/
├── SKILL.md                     # Skill 入口（流程定义）
├── README.md                    # 本文件
└── templates/
    ├── main-skill.md            # 主索引 SKILL.md 模板
    ├── sub-skill.md             # 子 Skill SKILL.md 模板
    └── cache_docs.py            # 通用缓存脚本模板
```

---

## 模板说明

| 模板文件 | 用途 |
|----------|------|
| [templates/main-skill.md](templates/main-skill.md) | 主索引文件模板，含 `{{SKILL_NAME}}`、`{{SKILLS_TABLE}}` 等占位符 |
| [templates/sub-skill.md](templates/sub-skill.md) | 子 Skill 模板，含 `{{DOC_MAPPING_TABLE}}`、`{{FAQ_TABLE}}` 等占位符 |
| [templates/cache_docs.py](templates/cache_docs.py) | 通用缓存脚本，修改 `DOCS_BASE_URL` 和 `CONTENT_SELECTORS` 即可适配 |

---

## 调试技巧

### 内容提取为空

```bash
# 运行缓存脚本查看 DEBUG 输出
python3 scripts/cache_docs.py --skill <name> --permalink /test/
# stderr 会显示：DEBUG: 内容提取成功，选择器: xxx
```

根据输出调整 `CONTENT_SELECTORS`。

### 图片防盗链

在 `cache_docs.py` 的 `download_images()` 中添加 Referer：

```python
img_resp = requests.get(img_url, timeout=REQUEST_TIMEOUT, headers={
    "User-Agent": "Doc-Skills-Cache/2.0",
    "Referer": doc_url,
})
```

### URL 模式不匹配

修改 `permalink_to_url()` 函数中的拼接逻辑以适配目标站点的 URL 规范。

---

## 致谢

- **[JeeSite Skills](https://github.com/thinkgem/skills)** — 本项目抽离自 JeeSite Skills 的通用文档爬取与缓存机制。感谢 JeeSite 社区提供的创新思路与实战验证。
- **[html2text](https://github.com/Alir3z4/html2text)** — Python HTML→Markdown 转换库。
- **[Firecrawl](https://www.firecrawl.dev/)** — 可选的站点爬取工具。

---

## 许可证

MIT

---

> **从 JeeSite Skills 提炼而来，赋能任意文档站点。**  
> *让 AI 真正读懂你的文档！*
