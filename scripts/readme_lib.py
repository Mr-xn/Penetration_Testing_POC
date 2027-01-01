"""README 章节文件读写、体积保护与 index.json 索引生成的公共模块。

README.md 只保留目录，各章节内容拆分在独立 Markdown 文件中，避免超过
GitHub 的 500KiB 渲染上限。index.json 由全部章节文件重新生成，保证与内容一致。
"""
import json
import os
import re
import sys
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX_PATH = os.path.join(ROOT, "index.json")

# 单个文件的体积上限，GitHub 渲染上限为 512000 字节，这里留出余量
MAX_FILE_BYTES = 480_000

SECTIONS = {
    "iot": {"file": "IOT.md", "title": "IOT Device&Mobile Phone"},
    "web": {"file": "WEB.md", "title": "Web APP"},
    "privesc": {"file": "PRIVESC.md", "title": "提权辅助相关"},
    "pc": {"file": "PC.md", "title": "PC"},
    "tools": {"file": "TOOLS.md", "title": "tools-小工具集合"},
    "books": {"file": "BOOKS.md", "title": "文章/书籍/教程相关"},
}

_LINK_RE = re.compile(r'\[((?:[^\[\]]|\[[^\]]*\])*)\]\(((?:[^()]|\([^()]*\))+)\)')
_CVE_RE = re.compile(r'CVE-\d{4}-\d{4,}', re.I)
_HEADING_RE = re.compile(r'^(#{1,6})\s+(?:<span[^>]*>)?\s*(.*?)\s*(?:</span>)?\s*$')
_TAG_RE = re.compile(r'</?[a-z][^>]*>')


def section_path(key):
    return os.path.join(ROOT, SECTIONS[key]["file"])


def read_lines(key):
    with open(section_path(key), "r", encoding="utf-8") as f:
        return f.read().splitlines()


def read_all_text():
    """返回 README 与全部章节文件的拼接文本，用于去重。"""
    parts = []
    for name in ["README.md"] + [s["file"] for s in SECTIONS.values()]:
        path = os.path.join(ROOT, name)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                parts.append(f.read())
    return "\n".join(parts)


def append_entries(lines, entries):
    """把条目追加到章节末尾（最后一个非空行之后）。"""
    pos = len(lines)
    while pos > 0 and lines[pos - 1].strip() == "":
        pos -= 1
    lines[pos:pos] = entries


def write_section(key, lines):
    """写回章节文件；超过体积上限时拒绝写入，避免再次被 GitHub 截断。"""
    data = ("\n".join(lines) + "\n").encode("utf-8")
    name = SECTIONS[key]["file"]
    if len(data) > MAX_FILE_BYTES:
        sys.exit(f"Error: {name} would be {len(data)} bytes (limit {MAX_FILE_BYTES}); "
                 f"split this section before adding more entries.")
    with open(section_path(key), "wb") as f:
        f.write(data)


def _clean(text):
    return _TAG_RE.sub("", text).strip()


def _parse_file(key):
    info = SECTIONS[key]
    heading = info["title"]
    entries = []
    with open(section_path(key), "r", encoding="utf-8") as f:
        for lineno, line in enumerate(f.read().splitlines(), 1):
            m = _HEADING_RE.match(line)
            if m:
                if len(m.group(1)) >= 3:
                    heading = _clean(m.group(2)) or heading
                continue
            if not line.startswith(("- ", "* ")):
                continue
            for title, target in _LINK_RE.findall(line):
                target = target.strip()
                external = target.lower().startswith(("http://", "https://"))
                entry = {
                    "title": _clean(title),
                    "url": target if external else unquote(target),
                    "type": "external" if external else "local",
                    "section": key,
                    "file": info["file"],
                    "heading": heading,
                    "line": lineno,
                }
                cves = sorted({c.upper() for c in _CVE_RE.findall(title)})
                if cves:
                    entry["cves"] = cves
                if not external:
                    path = entry["url"].split("#", 1)[0]
                    entry["exists"] = os.path.exists(os.path.join(ROOT, path))
                entries.append(entry)
    return entries


def build_index():
    entries = []
    summary = {}
    for key, info in SECTIONS.items():
        found = _parse_file(key)
        entries.extend(found)
        summary[key] = {"file": info["file"], "title": info["title"], "count": len(found)}

    linked = {e["url"].split("#", 1)[0].rstrip("/") for e in entries if e["type"] == "local"}
    books_dir = os.path.join(ROOT, "books")
    unlisted = []
    if os.path.isdir(books_dir):
        for name in sorted(os.listdir(books_dir)):
            rel = f"./books/{name}"
            if rel not in linked and f"books/{name}" not in {p.lstrip("./") for p in linked}:
                unlisted.append(rel)

    return {
        "total": len(entries),
        "sections": summary,
        "entries": entries,
        "unlisted_books_files": unlisted,
    }


def _dump(index):
    # 每个条目单独一行，便于 git diff
    head = {k: v for k, v in index.items() if k != "entries"}
    body = ",\n".join("    " + json.dumps(e, ensure_ascii=False) for e in index["entries"])
    head_json = json.dumps(head, ensure_ascii=False, indent=2)
    return head_json[:-2] + ',\n  "entries": [\n' + body + "\n  ]\n}\n"


def update_index():
    """根据当前全部章节文件重新生成 index.json，返回条目总数。"""
    index = build_index()
    text = _dump(index)
    json.loads(text)
    with open(INDEX_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return index["total"]


if __name__ == "__main__":
    print(f"index.json updated: {update_index()} entries")
