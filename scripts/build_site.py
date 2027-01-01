"""根据 index.json 生成 GitHub Pages 静态站点（全量首页与页内搜索、分页 HTML、sitemap）。

条目标题和链接来自自动抓取的第三方内容，写入 HTML 前一律转义。
"""
import html
import json
import os
import shutil
import sys
from urllib.parse import quote

import readme_lib

REPO_BLOB = "https://github.com/Mr-xn/Penetration_Testing_POC/blob/master/"
PAGE_SIZE = 200
SITE_NAME = "Penetration_Testing_POC"
DESCRIPTION = "渗透测试 POC、漏洞利用、工具与文章资料索引"

STYLE = """body{font:16px/1.6 system-ui,sans-serif;max-width:960px;margin:0 auto;padding:16px}
input{width:100%;box-sizing:border-box;padding:10px;font-size:16px}
li{margin:4px 0;overflow-wrap:anywhere}nav a{margin-right:12px;display:inline-block}
small{color:#666}"""

# 直接过滤首页已渲染的条目
SEARCH_JS = """const q=document.getElementById('q'),info=document.getElementById('info');
const groups=[...document.querySelectorAll('section')].map(el=>({el,items:[...el.querySelectorAll('li')].map(
  li=>({li,text:(li.textContent+' '+li.firstChild.getAttribute('href')).toLowerCase()}))}));
function search(){
  const words=q.value.toLowerCase().split(/\\s+/).filter(Boolean);
  history.replaceState(null,'',words.length?'?q='+encodeURIComponent(q.value):location.pathname+location.hash);
  let total=0;
  for(const g of groups){
    let hits=0;
    for(const i of g.items){i.li.hidden=!words.every(w=>i.text.includes(w));if(!i.li.hidden)hits++}
    g.el.hidden=!hits;total+=hits;
  }
  info.textContent=words.length?'匹配 '+total+' 条':'';
}
let timer;
q.addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(search,200)});
q.value=new URLSearchParams(location.search).get('q')||'';if(q.value)search();"""


def entry_url(entry):
    if entry["type"] == "external":
        return entry["url"]
    path = entry["url"].removeprefix("./")
    return REPO_BLOB + quote(path, safe="/#-_.~")


def page(title, canonical, body, root=""):
    return (f'<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(title)}</title>'
            f'<meta name="description" content="{html.escape(title)} - {DESCRIPTION}">'
            f'<link rel="canonical" href="{html.escape(canonical)}">'
            f'<link rel="stylesheet" href="{root}style.css"></head><body>\n{body}\n</body></html>\n')


def build(out_dir):
    with open(readme_lib.INDEX_PATH, "r", encoding="utf-8") as f:
        index = json.load(f)
    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(os.path.join(out_dir, "s"))

    def write(name, text):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)

    urls = [readme_lib.SITE_URL]
    nav, sections, browse = [], [], []
    for key, info in readme_lib.SECTIONS.items():
        # 新条目排在前面
        entries = [e for e in index["entries"] if e["section"] == key][::-1]
        pages = max(1, -(-len(entries) // PAGE_SIZE))
        items = [f'<li><a href="{html.escape(entry_url(e))}">{html.escape(e["title"])}</a></li>'
                 for e in entries]
        heading = f'{html.escape(info["title"])} ({len(entries)})'
        nav.append(f'<a href="#{key}">{heading}</a>')
        sections.append(f'<section id="{key}"><h2>{heading}</h2>\n<ul>\n' + "\n".join(items) + '\n</ul></section>')
        browse.append(f'<a href="s/{key}-1.html">{html.escape(info["title"])}</a>')
        for number in range(1, pages + 1):
            name = f"s/{key}-{number}.html"
            chunk = "\n".join(items[(number - 1) * PAGE_SIZE:number * PAGE_SIZE])
            pager = " ".join(f'<a href="{key}-{n}.html">{n}</a>' if n != number else f"<b>{n}</b>"
                             for n in range(1, pages + 1))
            title = f'{info["title"]} 第 {number}/{pages} 页 - {SITE_NAME}'
            body = (f'<p><a href="../">返回首页与搜索</a></p><h1>{html.escape(info["title"])}</h1>'
                    f'<p>{pager}</p>\n<ul>\n{chunk}\n</ul>\n<p>{pager}</p>')
            write(name, page(title, readme_lib.SITE_URL + name, body, "../"))
            urls.append(readme_lib.SITE_URL + name)

    body = (f'<h1>{SITE_NAME}</h1><p>{DESCRIPTION}，共 {index["total"]} 条。</p>'
            f'<input id="q" type="search" placeholder="搜索标题、CVE 编号或链接" aria-label="搜索">'
            f'<p id="info"></p><nav>{"".join(nav)}</nav>\n' + "\n".join(sections) +
            f'\n<p>分页浏览：</p><nav>{"".join(browse)}</nav>'
            f'<p><a href="https://github.com/Mr-xn/Penetration_Testing_POC">GitHub 仓库</a></p>'
            f'<script src="search.js"></script>')
    write("index.html", page(f"{SITE_NAME} - {DESCRIPTION}", readme_lib.SITE_URL, body))
    write("style.css", STYLE)
    write("search.js", SEARCH_JS)
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"<url><loc>{html.escape(u)}</loc></url>\n" for u in urls)
          + "</urlset>\n")
    print(f"Site built: {len(urls)} pages, {index['total']} entries -> {out_dir}")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(readme_lib.ROOT, "_site"))
