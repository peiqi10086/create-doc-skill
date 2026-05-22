#!/usr/bin/env python3
"""
通用文档按需缓存脚本（可适配任意文档站点）

按需缓存单篇文档，缓存有效期为3天。超过3天自动重新下载更新。
缓存的页面转换为 Markdown 格式，方便 AI 直接读取。

用法:
    python3 scripts/cache_docs.py --skill quick-start --permalink /overview/
    python3 scripts/cache_docs.py --skill backend-dev --permalink /install-deploy/
    python3 scripts/cache_docs.py --skill frontend-vue --permalink /vue-basic-form/ --force

注意:
    - 必须同时提供 --skill 和 --permalink 参数
    - 强制更新(--force)仅对单篇文档生效

退出码:
    0 - 缓存有效或已成功更新
    1 - 缓存失败
"""

import os
import re
import sys
import json
import hashlib
import argparse
from pathlib import Path
from datetime import datetime, timedelta
from urllib.parse import urljoin, urlparse

import requests
import html2text

# ============================================================
# TODO: 修改为你的文档站点基础 URL
# ============================================================
DOCS_BASE_URL = "https://example.com/docs/"

# ============================================================
# TODO: 根据目标文档站点的 HTML 结构调整内容提取正则
# 默认提取 <main> 或 <article> 标签内的内容
# ============================================================
# 内容选择器配置：正则列表，按优先级尝试匹配
CONTENT_SELECTORS = [
    # VuePress/Vdoing 主题
    (r'<div[^>]*class="[^"]*theme-vdoing-content[^"]*"[^>]*>(.*?)</div>\s*<footer', "Vdoing主题"),
    (r'<div[^>]*class="[^"]*theme-vdoing-content[^"]*"[^>]*>(.*)', "Vdoing主题(备选)"),
    # 通用：<main> 标签
    (r'<main[^>]*>(.*?)</main>', "main标签"),
    # 通用：<article> 标签
    (r'<article[^>]*>(.*?)</article>', "article标签"),
    # Docusaurus 主题
    (r'<article[^>]*class="[^"]*markdown[^"]*"[^>]*>(.*?)</article>', "Docusaurus"),
    # Docsify 主题
    (r'<section[^>]*class="[^"]*content[^"]*"[^>]*>(.*?)</section>', "Docsify"),
    # MkDocs Material 主题
    (r'<article[^>]*class="[^"]*md-content[^"]*"[^>]*>(.*?)</article>', "MkDocs"),
    # GitBook 主题
    (r'<div[^>]*class="[^"]*page-wrapper[^"]*"[^>]*>(.*?)</div>', "GitBook"),
    # 兜底：body 标签
    (r'<body[^>]*>(.*?)</body>', "body标签"),
]

# ============================================================
# 内容清理正则（可自定义添加）
# ============================================================
CONTENT_CLEAN_PATTERNS = [
    (r'<div[^>]*class="[^"]*line-numbers-wrapper[^"]*"[^>]*>.*?</div>', "行号组件"),
    (r'<a[^>]*class="[^"]*header-anchor[^"]*"[^>]*>.*?</a>', "标题锚点"),
    (r'<span[^>]*class="[^"]*sr-only[^"]*"[^>]*>.*?</span>', "屏幕阅读器文本"),
    # TODO: 添加你的站点特有清理规则
    # (r'<nav[^>]*>.*?</nav>', "导航栏"),
    # (r'<div[^>]*class="[^"]*sidebar[^"]*"[^>]*>.*?</div>', "侧边栏"),
]

SKILLS_DIR = Path(__file__).resolve().parent.parent
REFERENCES_DIR = SKILLS_DIR / "references"

CACHE_EXPIRE_DAYS = 3
REQUEST_TIMEOUT = 30


def get_cache_dir() -> Path:
    """获取缓存目录，支持权限自动回退机制"""
    default_cache = REFERENCES_DIR / ".cache"
    try:
        test_file = default_cache / ".test_write_permission"
        default_cache.mkdir(parents=True, exist_ok=True)
        test_file.touch(exist_ok=True)
        test_file.unlink()
        return default_cache
    except (PermissionError, OSError):
        home_cache = Path.home() / ".cache" / "doc-skills"
        home_cache.mkdir(parents=True, exist_ok=True)
        return home_cache


CACHE_DIR = get_cache_dir()
MANIFEST_FILE = CACHE_DIR / "manifest.json"

print(f"INFO: 缓存目录: {CACHE_DIR}", file=sys.stderr)

h2t = html2text.HTML2Text()
h2t.ignore_links = False
h2t.ignore_images = False
h2t.body_width = 0
h2t.skip_internal_links = True
h2t.ignore_emphasis = False
h2t.protect_links = True
h2t.wrap_links = False


def permalink_to_filename(permalink: str) -> str:
    """将 permalink 转换为文件名，如 /overview/ -> overview.md"""
    slug = permalink.strip("/")
    if not slug:
        slug = "index"
    return slug.replace("/", "_") + ".md"


def permalink_to_url(permalink: str) -> str:
    """将 permalink 转换为完整URL"""
    slug = permalink.strip("/")
    return DOCS_BASE_URL.rstrip("/") + "/" + slug + "/"


def load_manifest() -> dict:
    """加载缓存清单文件"""
    if MANIFEST_FILE.exists():
        try:
            with open(MANIFEST_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {"version": "2.0", "skills": {}}


def save_manifest(manifest: dict):
    """保存缓存清单文件"""
    manifest["updatedAt"] = datetime.now().isoformat()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    with open(MANIFEST_FILE, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)


def is_cache_expired(cached_at: str) -> bool:
    """判断缓存是否超过有效期（3天）"""
    try:
        cached_time = datetime.fromisoformat(cached_at)
        expire_time = cached_time + timedelta(days=CACHE_EXPIRE_DAYS)
        return datetime.now() > expire_time
    except (ValueError, TypeError):
        return True


def clean_html(html: str) -> str:
    """在转换为 Markdown 前，清理 HTML 中不需要的元素"""
    for pattern, desc in CONTENT_CLEAN_PATTERNS:
        html = re.sub(pattern, '', html, flags=re.DOTALL)
    return html


def extract_content(html_content: str) -> str | None:
    """
    尝试用配置的内容选择器提取文档正文。
    返回匹配到的 HTML 片段，未匹配返回原始内容。
    """
    for pattern, desc in CONTENT_SELECTORS:
        match = re.search(pattern, html_content, re.DOTALL)
        if match:
            html_fragment = match.group(1)
            # 尝试截断尾部（footer, page-nav 等）
            for cut_marker in ['<footer', '<div class="page-nav', '<nav class="pagination']:
                idx = html_fragment.find(cut_marker)
                if idx > 0:
                    html_fragment = html_fragment[:idx]
            print(f"DEBUG: 内容提取成功，选择器: {desc}", file=sys.stderr)
            return html_fragment

    return None


def fetch_and_convert(url: str) -> str | None:
    """请求 URL 获取 HTML 并转换为 Markdown"""
    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT, headers={
            "User-Agent": "Doc-Skills-Cache/2.0",
            "Accept": "text/html",
        })
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding or "utf-8"
        html_content = resp.text

        html_fragment = extract_content(html_content)
        if html_fragment is None:
            print(f"WARN: 未匹配到任何内容选择器，使用原始 HTML", file=sys.stderr)
            html_fragment = html_content

        html_fragment = clean_html(html_fragment)

        markdown = h2t.handle(html_fragment)
        markdown = re.sub(r"\n{3,}", "\n\n", markdown)
        markdown = re.sub(r"^(#{1,6})\s{2,}", r"\1 ", markdown, flags=re.MULTILINE)
        return markdown.strip()

    except requests.RequestException as e:
        print(f"ERROR: 请求失败 {url} - {e}", file=sys.stderr)
        return None


def download_images(markdown: str, doc_url: str, skill_name: str, cache_file_dir: Path) -> str:
    """
    下载文档中引用的图片到本地缓存，并替换 Markdown 中的图片链接。
    """
    img_pattern = re.compile(r'!\[([^\]]*)\]\(([^)]+)\)')
    img_cache_dir = CACHE_DIR / "images" / skill_name
    img_cache_dir.mkdir(parents=True, exist_ok=True)

    def replace_img(match):
        alt_text = match.group(1)
        img_src = match.group(2).strip()

        if not img_src:
            return match.group(0)

        img_url = img_src
        if not img_url.startswith(("http://", "https://")):
            img_url = urljoin(doc_url, img_url)

        url_hash = hashlib.md5(img_url.encode()).hexdigest()[:12]
        parsed = urlparse(img_url)
        ext = os.path.splitext(parsed.path)[1]
        if not ext or len(ext) > 6:
            ext = ".png"
        local_name = f"{url_hash}{ext}"
        local_path = img_cache_dir / local_name

        if not local_path.exists():
            try:
                img_resp = requests.get(img_url, timeout=REQUEST_TIMEOUT, headers={
                    "User-Agent": "Doc-Skills-Cache/2.0",
                })
                img_resp.raise_for_status()
                local_path.write_bytes(img_resp.content)
            except requests.RequestException as e:
                print(f"WARN: 图片下载失败 {img_url} - {e}", file=sys.stderr)
                return match.group(0)

        relative_path = os.path.relpath(str(local_path), str(cache_file_dir))
        return f"![{alt_text}]({relative_path})"

    return img_pattern.sub(replace_img, markdown)


def split_document(markdown: str, title: str, url: str, cache_path: Path) -> list[Path]:
    """
    按一级标题（##）将文档拆分为多个子文件。
    前言部分保留在主索引文件中，仅 ## 章节拆分为独立子文件。
    返回拆分后的文件路径列表（不含主索引文件）。
    """
    stem = cache_path.stem
    parent_dir = cache_path.parent

    index_filename = f"{stem}__00.md"
    index_path = parent_dir / index_filename

    # 清理旧的缓存文件
    deleted_count = 0
    old_main_file = parent_dir / f"{stem}.md"
    if old_main_file.exists() and old_main_file != cache_path:
        try:
            old_main_file.unlink()
            deleted_count += 1
        except Exception as e:
            print(f"WARN: 删除旧主文件失败 {old_main_file.name} - {e}", file=sys.stderr)

    old_split_files = list(parent_dir.glob(f"{stem}__*.md"))
    for old_file in old_split_files:
        try:
            old_file.unlink()
            deleted_count += 1
        except Exception as e:
            print(f"WARN: 删除旧拆分文件失败 {old_file.name} - {e}", file=sys.stderr)
    if deleted_count > 0:
        print(f"CLEANUP: 共删除 {deleted_count} 个旧文件", file=sys.stderr)

    lines = markdown.split("\n")
    preamble_lines = []
    chapters = []
    current_chapter = []
    current_heading = ""
    in_preamble = True

    for line in lines:
        if re.match(r'^##\s+', line):
            in_preamble = False
            if current_chapter:
                chapters.append((current_heading, "\n".join(current_chapter)))
            current_heading = line.strip()
            current_chapter = [line]
        elif in_preamble:
            if not re.match(r'^#\s+', line) and not re.match(r'^>\s*(来源|缓存时间|章节):', line):
                preamble_lines.append(line)
        else:
            current_chapter.append(line)

    if current_chapter:
        chapters.append((current_heading, "\n".join(current_chapter)))

    if not chapters:
        chapters.append(("", ""))

    split_files = []

    for i, (heading, content) in enumerate(chapters):
        chapter_num = i + 1
        chapter_title = heading.lstrip("#").strip() if heading else "概述"
        split_filename = f"{stem}__{chapter_num:02d}.md"
        split_path = parent_dir / split_filename

        header = f"# {title}\n\n> 来源: {url}\n> 缓存时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n> 章节: {chapter_num}/{len(chapters)} - {chapter_title}\n\n"

        nav_lines = ["\n---\n\n**章节导航：**\n"]
        if i > 0:
            prev_file = f"{stem}__{i:02d}.md"
            nav_lines.append(f"- [上一章：{chapters[i-1][0].lstrip('#').strip() if chapters[i-1][0] else '概述'}]({prev_file})\n")
        if i < len(chapters) - 1:
            next_file = f"{stem}__{i+2:02d}.md"
            nav_lines.append(f"- [下一章：{chapters[i+1][0].lstrip('#').strip() if chapters[i+1][0] else '概述'}]({next_file})\n")
        nav_lines.append(f"- [返回目录]({index_filename})\n")

        full_content = header + content + "".join(nav_lines)
        split_path.write_text(full_content, encoding="utf-8")
        split_files.append(split_path)

    preamble = "\n".join(preamble_lines).strip()

    index_lines = [f"# {title} - 目录\n\n", f"> 来源: {url}\n> 缓存时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n> 共 {len(chapters)} 个章节\n"]
    if preamble:
        index_lines.append("\n---\n\n" + preamble)
    index_lines.append("\n---\n\n")
    for i, (heading, _) in enumerate(chapters):
        chapter_title = heading.lstrip("#").strip() if heading else "概述"
        split_filename = f"{stem}__{i+1:02d}.md"
        index_lines.append(f"{i+1}. [{chapter_title}]({split_filename})\n")

    index_path.write_text("".join(index_lines), encoding="utf-8")

    return split_files


def parse_skill_md(skill_md_path: Path) -> dict:
    """
    解析 SKILL.md 文件，提取 name 和文档映射表中的 permalink、url 信息。
    """
    content = skill_md_path.read_text(encoding="utf-8")
    name_match = re.search(r'^name:\s*"?([^"\n]+)"?', content, re.MULTILINE)
    skill_name = name_match.group(1).strip() if name_match else skill_md_path.parent.name

    documents = []
    lines = content.split("\n")
    in_table = False
    headers = []

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("|") and "---" in stripped:
            in_table = True
            continue
        if not stripped.startswith("|"):
            if in_table and documents:
                break
            continue
        if not in_table:
            header_line = stripped
            headers = [h.strip() for h in header_line.split("|")[1:-1]]
            continue

        cells = [c.strip() for c in stripped.split("|")[1:-1]]
        if len(cells) < 4:
            continue

        row = dict(zip(headers, cells))

        permalink = row.get("permalink", "").strip()
        url = row.get("完整URL", row.get("url", "")).strip()
        title = row.get("文档标题", row.get("title", "")).strip()

        if not permalink and not url:
            continue

        if not url and permalink:
            url = permalink_to_url(permalink)

        if not permalink and url:
            m = re.search(r"/docs(/.+?)/?$", url)
            permalink = m.group(1) + "/" if m else "/"

        documents.append({
            "title": title,
            "permalink": permalink,
            "url": url,
        })

    return {"name": skill_name, "documents": documents}


def resolve_doc_info(skill_name: str, permalink: str) -> dict | None:
    """
    从 SKILL.md 中解析文档标题和URL。
    """
    skill_md = REFERENCES_DIR / skill_name / "SKILL.md"
    if not skill_md.exists():
        return None

    content = skill_md.read_text(encoding="utf-8")
    url = permalink_to_url(permalink)
    title = permalink.strip("/").split("/")[-1]

    lines = content.split("\n")
    headers = []
    in_table = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("|") and "---" in stripped:
            in_table = True
            continue
        if not stripped.startswith("|"):
            if in_table:
                break
            continue
        if not in_table:
            headers = [h.strip() for h in stripped.split("|")[1:-1]]
            continue

        cells = [c.strip() for c in stripped.split("|")[1:-1]]
        if len(cells) < 4:
            continue

        row = dict(zip(headers, cells))
        row_permalink = row.get("permalink", "").strip()

        if row_permalink == permalink:
            title = row.get("文档标题", row.get("title", title)).strip()
            row_url = row.get("完整URL", row.get("url", "")).strip()
            if row_url:
                url = row_url
            return {"title": title, "permalink": permalink, "url": url}

    return {"title": title, "permalink": permalink, "url": url}


def cache_page(skill_name: str, permalink: str, force: bool = False) -> str:
    """
    缓存单篇文档。
    返回缓存文件的绝对路径，失败返回空字符串。
    """
    doc_info = resolve_doc_info(skill_name, permalink)
    if not doc_info:
        print(f"ERROR: 未找到 Skill '{skill_name}' 或 permalink '{permalink}'", file=sys.stderr)
        return ""

    title = doc_info["title"]
    url = doc_info["url"]
    filename = permalink_to_filename(permalink)
    skill_cache_dir = CACHE_DIR / skill_name
    cache_path = skill_cache_dir / filename

    stem = cache_path.stem
    index_filename = f"{stem}__00.md"
    index_path = skill_cache_dir / index_filename

    manifest = load_manifest()
    skill_manifest = manifest["skills"].get(skill_name, {"documents": {}})
    if "documents" not in skill_manifest:
        skill_manifest["documents"] = {}

    doc_manifest = skill_manifest["documents"].get(permalink, {})

    if not force and index_path.exists():
        cached_at = doc_manifest.get("updatedAt", "")
        if cached_at and not is_cache_expired(cached_at):
            print(f"CACHED: {title} (缓存有效，{cached_at[:10]})")
            print(f"FILE: {index_path}")
            return str(index_path)
        else:
            print(f"EXPIRED: {title} (缓存已过期，需更新)")

    print(f"FETCH: {title} <- {url}")

    markdown = fetch_and_convert(url)
    if markdown is None:
        if index_path.exists():
            print(f"FALLBACK: 使用过期缓存 {index_path}")
            return str(index_path)
        return ""

    header = f"# {title}\n\n> 来源: {url}\n> 缓存时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    full_content = header + markdown

    full_content = download_images(full_content, url, skill_name, skill_cache_dir)

    skill_cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(full_content, encoding="utf-8")

    split_files = split_document(full_content, title, url, cache_path)

    if cache_path.exists():
        try:
            cache_path.unlink()
        except Exception as e:
            print(f"WARN: 删除临时文件失败 {cache_path.name} - {e}", file=sys.stderr)

    result_path = index_path if index_path.exists() else cache_path

    skill_manifest["documents"][permalink] = {
        "title": title,
        "url": url,
        "file": str(index_path.relative_to(CACHE_DIR)),
        "splitFiles": [str(p.relative_to(CACHE_DIR)) for p in split_files],
        "updatedAt": datetime.now().isoformat(),
    }
    manifest["skills"][skill_name] = skill_manifest
    save_manifest(manifest)

    print(f"SAVED: {result_path} ({len(full_content)} 字符)")
    return str(result_path)


def discover_skills() -> list[dict]:
    """自动发现所有子 Skill 目录并解析"""
    skills = []
    for item in sorted((REFERENCES_DIR).iterdir()):
        if not item.is_dir() or item.name.startswith("."):
            continue
        skill_md = item / "SKILL.md"
        if skill_md.exists():
            skill_info = parse_skill_md(skill_md)
            skills.append(skill_info)
    return skills


def main():
    parser = argparse.ArgumentParser(description="通用文档按需缓存工具（3天有效期）")
    parser.add_argument("--skill", help="Skill 名称")
    parser.add_argument("--permalink", help="文档 permalink")
    parser.add_argument("--force", action="store_true", help="强制更新（忽略缓存有效期）")
    args = parser.parse_args()

    if not args.skill or not args.permalink:
        parser.print_help()
        print("\nERROR: 必须提供 --skill 和 --permalink 参数", file=sys.stderr)
        sys.exit(1)

    result = cache_page(args.skill, args.permalink, force=args.force)
    if result:
        print(f"OK: {result}")
        sys.exit(0)
    else:
        print("FAIL: 缓存失败", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
