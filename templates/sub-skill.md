---
name: "{{SKILL_NAME}}"
description: "{{SKILL_DESCRIPTION}}"
---

# {{SKILL_TITLE}}

{{SKILL_OVERVIEW}}

## 使用流程

1. **匹配文档**：根据用户问题，在「文档映射」表中查找最相关的 permalink
2. **获取缓存**：在 skills 根目录下执行 `python3 scripts/cache_docs.py --skill {{SKILL_NAME}} --permalink <permalink>` 脚本，缓存目录为 `references/.cache/{{SKILL_NAME}}/`，不存在时自动回退到 `~/.cache/doc-skills/{{SKILL_NAME}}/`
3. **读取内容**：先读 `__00.md` 目录索引文件，了解章节结构，按需读取 `__01.md`~`__NN.md`
4. **回答问题**：缓存文件有效期3天，自动更新缓存，并基于读取的文档内容回答

## 关键词

{{KEYWORDS}}

## 触发场景

{{TRIGGER_SCENARIOS}}

## 文档映射

| 文档标题 | sidebarTitle | permalink | 摘要与关键章节 | 关联文档 |
|----------|-------------|-----------|---------------|---------|
{{DOC_MAPPING_TABLE}}

## 常见问题映射

| 用户问题 | 推荐文档 | WebFetch URL |
|----------|----------|-------------|
{{FAQ_TABLE}}
