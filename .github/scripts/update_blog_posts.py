"""Qiita・iret.media・Zenn の RSS / Atom から README.md の最近のブログ記事欄を作り直す。

どれか 1 つでも取得に失敗したら README は変えない（一時的に記事が抜けて一覧が揺れるのを防ぐ）。
"""

import html
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime

README = "README.md"
START = "<!-- BLOG-POST-LIST:START -->"
END = "<!-- BLOG-POST-LIST:END -->"
MAX_POSTS = 7
ATOM = "{http://www.w3.org/2005/Atom}"
DC_CREATOR = "{http://purl.org/dc/elements/1.1/}creator"

# (フィード URL, 形式, 記事 URL が満たすべき形, 著者で絞る場合の名前)
FEEDS = [
    ("https://qiita.com/y-mae/feed", "atom", r"https://qiita\.com/y-mae/items/[0-9a-f]+", None),
    ("https://iret.media/author/maeno/feed", "rss", r"https://iret\.media/[0-9]+/?", None),
    ("https://zenn.dev/y_mae/feed", "rss", r"https://zenn\.dev/[A-Za-z0-9_]+/articles/[A-Za-z0-9_-]+", None),
    ("https://zenn.dev/p/iret/feed", "rss", r"https://zenn\.dev/[A-Za-z0-9_]+/articles/[A-Za-z0-9_-]+", "y_mae"),
]


def fetch(url: str) -> ET.Element:
    req = urllib.request.Request(url, headers={"User-Agent": "profile-readme-updater"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return ET.fromstring(res.read())


def entries(root: ET.Element, kind: str, author: str | None):
    if kind == "atom":
        for e in root.iter(f"{ATOM}entry"):
            link = e.find(f"{ATOM}link[@rel='alternate']")
            if link is None:
                link = e.find(f"{ATOM}link")
            yield (
                e.findtext(f"{ATOM}title", ""),
                link.get("href", "") if link is not None else "",
                datetime.fromisoformat(e.findtext(f"{ATOM}published", "")),
            )
    else:
        for e in root.iter("item"):
            if author and (e.findtext(DC_CREATOR) or "").strip() != author:
                continue
            yield (
                e.findtext("title", ""),
                (e.findtext("link") or "").strip(),
                parsedate_to_datetime(e.findtext("pubDate", "")),
            )


def collect() -> list[tuple[datetime, str, str]]:
    posts: dict[str, tuple[datetime, str, str]] = {}
    for url, kind, pattern, author in FEEDS:
        root = fetch(url)
        for title, link, published in entries(root, kind, author):
            title = " ".join(title.split())
            if not title or not re.fullmatch(pattern, link):
                print(f"skip entry with unexpected link from {url}: {link!r}", file=sys.stderr)
                continue
            posts[link] = (published, title, link)
    return sorted(posts.values(), reverse=True)[:MAX_POSTS]


def render(posts: list[tuple[datetime, str, str]]) -> str:
    lines = []
    for _, title, link in posts:
        # フィードの値は公開ページにそのまま入るので、HTML と Markdown のリンク記法を無効にする
        safe = html.escape(title, quote=True).replace("[", "\\[").replace("]", "\\]")
        lines.append(f"- [{safe}]({link})")
    return "\n".join(lines)


def main() -> int:
    try:
        posts = collect()
    except Exception as e:  # noqa: BLE001 - どの失敗でも README を変えずに止める
        print(f"failed to read feeds; keep README as is: {e}", file=sys.stderr)
        return 1
    if not posts:
        print("no posts found; keep README as is", file=sys.stderr)
        return 1
    with open(README, encoding="utf-8") as f:
        content = f.read()
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(content):
        print("blog post section not found in README", file=sys.stderr)
        return 1
    block = f"{START}\n{render(posts)}\n{END}"
    with open(README, "w", encoding="utf-8") as f:
        f.write(pattern.sub(lambda _: block, content))
    print(f"rendered {len(posts)} posts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
