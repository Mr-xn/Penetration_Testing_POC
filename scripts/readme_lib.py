"""README 章节文件读写、体积保护与 index.json 索引生成的公共模块。

README.md 只保留目录，各章节内容拆分在独立 Markdown 文件中，避免超过
GitHub 的 500KiB 渲染上限。index.json 由全部章节文件重新生成，保证与内容一致。
"""
import json
import os
import re
import sys
from urllib.parse import quote, unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INDEX_PATH = os.path.join(ROOT, "index.json")

# 单个文件的体积上限，GitHub 渲染上限为 512000 字节，这里留出余量
MAX_FILE_BYTES = 480_000
# 章节文件超过 ROLL_TRIGGER_BYTES 时，把最旧的条目滚动归档到 archive/，直到不超过 ROLL_TARGET_BYTES
ROLL_TRIGGER_BYTES = 300_000
ROLL_TARGET_BYTES = 200_000
ARCHIVE_DIR = "archive"
ARCHIVE_MARKER = "> 历史归档："
HEADER_LINES = 3  # 标题、空行、返回首页提示

SITE_URL = "https://mr-xn.github.io/Penetration_Testing_POC/"
SUMMARY_START = "<!-- AUTO:START -->"
SUMMARY_END = "<!-- AUTO:END -->"
SUMMARY_LATEST = 50
MAX_README_BYTES = 200_000
KEYWORDS = ["RCE", "远程代码执行", "命令执行", "SQL注入", "反序列化", "文件上传", "文件读取",
            "未授权", "认证绕过", "提权", "XSS", "SSRF", "XXE", "内存马", "代码审计",
            "内网", "免杀", "Webshell", "Cobalt", "Windows", "Linux", "Android"]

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
# 匹配相对链接开头（排除带协议、页内锚点和根路径的链接）
_RELATIVE_RE = re.compile(r'\]\((?![a-zA-Z][a-zA-Z0-9+.-]*:|#|/)(?:\./)?')


def section_path(key):
    return os.path.join(ROOT, SECTIONS[key]["file"])


def read_file(rel):
    """按 \n 分行；不用 splitlines()，它会把 U+0085、U+2028 等字符也当作换行。"""
    with open(os.path.join(ROOT, rel), "r", encoding="utf-8") as f:
        return f.read().removesuffix("\n").split("\n")


def write_file(rel, lines):
    data = ("\n".join(lines) + "\n").encode("utf-8")
    if len(data) > MAX_FILE_BYTES:
        sys.exit(f"Error: {rel} would be {len(data)} bytes (limit {MAX_FILE_BYTES}).")
    with open(os.path.join(ROOT, rel), "wb") as f:
        f.write(data)


def read_lines(key):
    return read_file(SECTIONS[key]["file"])


def read_all_text():
    """返回 README 与全部章节文件的拼接文本，用于去重。"""
    names = ["README.md"] + [s["file"] for s in SECTIONS.values()]
    names += [f"{ARCHIVE_DIR}/{f}" for k in SECTIONS for f in archive_files(k)]
    parts = []
    for name in names:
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


def _size(lines):
    return len(("\n".join(lines) + "\n").encode("utf-8"))


def archive_files(key):
    """返回章节已有的归档文件名列表（按编号排序）。"""
    prefix = SECTIONS[key]["file"][:-3]
    d = os.path.join(ROOT, ARCHIVE_DIR)
    if not os.path.isdir(d):
        return []
    return sorted(f for f in os.listdir(d)
                  if f.startswith(prefix + "-") and f.endswith(".md"))


def _to_archive_links(line):
    """归档文件位于子目录，相对链接需要加上 ../ 前缀。"""
    return _RELATIVE_RE.sub("](../", line)


def _roll_archive(key, lines):
    """把章节最旧的条目移入新的归档文件，返回精简后的 lines。"""
    info = SECTIONS[key]
    head = [l for l in lines[:HEADER_LINES + 3] if l.startswith(ARCHIVE_MARKER)]
    body = [l for l in lines if not l.startswith(ARCHIVE_MARKER)]
    header, rest = body[:HEADER_LINES], body[HEADER_LINES:]
    while rest and rest[0].strip() == "":
        rest.pop(0)

    moved = []
    while rest and _size(header + rest) > ROLL_TARGET_BYTES:
        moved.append(rest.pop(0))
    if not moved:
        return lines

    old = archive_files(key)
    n = len(old) + 1
    name = f"{info['file'][:-3]}-{n:03d}.md"
    os.makedirs(os.path.join(ROOT, ARCHIVE_DIR), exist_ok=True)
    title = f"## {info['title']} 归档 {n:03d}"
    note = f"> [返回首页](../README.md)　|　当前内容见 [{info['file']}](../{info['file']})　|　全部资料索引见 [index.json](../index.json)"
    with open(os.path.join(ROOT, ARCHIVE_DIR, name), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join([title, "", note, ""] + [_to_archive_links(m) for m in moved]) + "\n")

    links = " ".join(f"[{f[:-3]}](./{ARCHIVE_DIR}/{f})" for f in old + [name])
    print(f"Archived {len(moved)} lines from {info['file']} to {ARCHIVE_DIR}/{name}")
    return header + [ARCHIVE_MARKER + links, ""] + rest


def write_section(key, lines):
    """写回章节文件；过大时先滚动归档，仍超过硬上限则拒绝写入。"""
    name = SECTIONS[key]["file"]
    if _size(lines) > ROLL_TRIGGER_BYTES:
        lines = _roll_archive(key, lines)
    write_file(name, lines)


def _clean(text):
    return _TAG_RE.sub("", text).strip()


def _parse_file(key, rel=None):
    info = SECTIONS[key]
    rel = rel or info["file"]
    base = os.path.dirname(rel)
    heading = info["title"]
    entries = []
    for line in read_file(rel):
        m = _HEADING_RE.match(line)
        if m:
            if len(m.group(1)) >= 3:
                heading = _clean(m.group(2)) or heading
            continue
        if line.startswith(">"):  # 导航与归档链接
            continue
        for title, target in _LINK_RE.findall(line):
            target = target.strip()
            external = target.lower().startswith(("http://", "https://"))
            entry = {
                "title": _clean(title),
                "url": target if external else unquote(target),
                "type": "external" if external else "local",
                "section": key,
                "file": rel,
                "heading": heading,
            }
            cves = sorted({c.upper() for c in _CVE_RE.findall(title)})
            if cves:
                entry["cves"] = cves
            if not external:
                path = entry["url"].split("#", 1)[0]
                entry["exists"] = os.path.exists(os.path.join(ROOT, base, path))
                if base:
                    entry["url"] = "./" + os.path.normpath(os.path.join(base, entry["url"]))
            entries.append(entry)
    return entries


def build_index():
    entries = []
    summary = {}
    for key, info in SECTIONS.items():
        found = _parse_file(key)
        archives = archive_files(key)
        for f in archives:
            found += _parse_file(key, f"{ARCHIVE_DIR}/{f}")
        entries.extend(found)
        summary[key] = {"file": info["file"], "title": info["title"], "count": len(found),
                        "archives": [f"{ARCHIVE_DIR}/{f}" for f in archives]}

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


def _summary_block(index, latest):
    out = [SUMMARY_START, "",
           f"> 以下内容由 `scripts/readme_lib.py` 自动生成，请勿手动修改。共收录 {index['total']} 条资料，"
           f"全量搜索请访问 [在线检索站点]({SITE_URL})。", ""]
    for number, (key, info) in enumerate(SECTIONS.items(), 3):
        entries = [e for e in index["entries"] if e["section"] == key]
        current = [e for e in entries if e["file"] == info["file"]]
        titles = " ".join(e["title"].lower() for e in entries)
        hits = [(word, titles.count(word.lower())) for word in KEYWORDS]
        keywords = "、".join(f"{w}({n})" for w, n in sorted(hits, key=lambda x: -x[1])[:10] if n)
        out += [f'## <span id="head{number}"> {info["title"]}</span>', "",
                f"共 {len(entries)} 条，[查看全部](./{info['file']})。" + (f"常见主题：{keywords}" if keywords else ""), ""]
        for e in reversed(current[-latest:]):
            url = e["url"] if e["type"] == "external" else quote(e["url"], safe="./#-_~")
            out.append(f"- [{e['title']}]({url})")
        out.append("")
    out.append(SUMMARY_END)
    return "\n".join(out)


def update_readme_summary(index):
    """在 README 的标记之间写入各章节摘要；超出体积预算时减少每节条数。"""
    path = os.path.join(ROOT, "README.md")
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    start, end = text.find(SUMMARY_START), text.find(SUMMARY_END)
    if start == -1 or end < start:
        sys.exit("Error: summary markers not found in README.md")
    head, tail = text[:start], text[end + len(SUMMARY_END):]
    for latest in range(SUMMARY_LATEST, -1, -10):
        result = head + _summary_block(index, latest) + tail
        if len(result.encode("utf-8")) <= MAX_README_BYTES:
            break
    else:
        sys.exit("Error: README.md exceeds the size budget")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(result)


def update_index():
    """根据当前全部章节文件重新生成 index.json，返回条目总数。"""
    index = build_index()
    text = _dump(index)
    json.loads(text)
    with open(INDEX_PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    update_readme_summary(index)
    return index["total"]


if __name__ == "__main__":
    print(f"index.json updated: {update_index()} entries")
