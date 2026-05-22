---
name: "{{SKILL_NAME}}"
description: "{{SKILL_DESCRIPTION}}"
---

# {{PROJECT_NAME}} 文档 Skills 集合

{{PROJECT_NAME}} 文档 Skills 集合，供 AI Agent 检索和调用。

## 使用流程

1. **匹配 Skill**：根据用户问题，在「Skills 列表」或「快速路由参考」中找到最相关的 skill-name
2. **加载子 Skill**：读取 `references/<skill-name>/SKILL.md` 获取详细文档映射
3. **匹配文档**：在子 Skill 的「文档映射」表中找到最相关的 permalink
4. **获取缓存**：执行 `python3 scripts/cache_docs.py --skill <skill-name> --permalink <permalink>` 脚本，缓存目录为 `references/.cache/<skill-name>/`，不存在时自动回退到 `~/.cache/doc-skills/<skill-name>/`
5. **读取内容**：先读 `__00.md` 目录索引文件，了解章节结构，按需读取 `__01.md`~`__NN.md`
6. **回答问题**：缓存文件有效期3天，自动更新缓存，并基于读取的文档内容回答
7. **跨 Skill 场景**：如问题涉及多个领域，可同时加载多个子 Skill（见「跨 Skill 关联」）

## Skills 列表

{{SKILLS_TABLE}}

## 快速路由参考

{{ROUTING_TABLE}}

## 跨 Skill 关联

当用户问题涉及多个领域时，同时加载多个子 Skill：

{{CROSS_SKILL_TABLE}}
