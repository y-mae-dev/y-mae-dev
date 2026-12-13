"""Credly の公開バッジ一覧から README.md の資格バッジ欄を作り直す。

画像の URL は 80x80 指定でも、Credly が縮めずに元の大きさで返すバッジがあるので、
img タグに width / height を付けて表示の大きさをそろえる。
"""

import html
import json
import re
import sys
import urllib.request

CREDLY_USER = "y-mae-dev"
README = "README.md"
START = "<!--START_SECTION:badges-->"
END = "<!--END_SECTION:badges-->"
SIZE = 80
# Credly から来た値は README にそのまま入るので、決まった形のものだけ通す
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
IMAGE = re.compile(r"^https://images\.credly\.com/images/[0-9a-f-]{36}/[A-Za-z0-9._-]+$")


def fetch_badges() -> list[dict]:
    badges: list[dict] = []
    url = f"https://www.credly.com/users/{CREDLY_USER}/badges.json"
    while url:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as res:
            body = json.load(res)
        badges.extend(body["data"])
        url = body.get("metadata", {}).get("next_page_url")
    return badges


def render(badges: list[dict]) -> str:
    shown = [b for b in badges if b.get("state") == "accepted" and b.get("public")]
    shown.sort(key=lambda b: b["issued_at"], reverse=True)
    lines = []
    for b in shown:
        if not UUID.match(b.get("id", "")) or not IMAGE.match(b.get("image_url", "")):
            print(f"skip badge with unexpected id or image_url: {b.get('id')!r}", file=sys.stderr)
            continue
        name = html.escape(b["badge_template"]["name"], quote=True)
        image = re.sub(
            r"^https://images\.credly\.com/images/",
            f"https://images.credly.com/size/{SIZE}x{SIZE}/images/",
            b["image_url"],
        )
        lines.append(
            f'<a href="https://www.credly.com/badges/{b["id"]}">'
            f'<img src="{image}" alt="{name}" title="{name}" width="{SIZE}" height="{SIZE}" /></a>'
        )
    return "\n".join(lines)


def main() -> int:
    badges = fetch_badges()
    if not badges:
        print("no badges returned from Credly; keep README as is", file=sys.stderr)
        return 1
    with open(README, encoding="utf-8") as f:
        content = f.read()
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(content):
        print("badges section not found in README", file=sys.stderr)
        return 1
    block = f"{START}\n{render(badges)}\n{END}"
    new_content = pattern.sub(lambda _: block, content)
    with open(README, "w", encoding="utf-8") as f:
        f.write(new_content)
    print(f"rendered {block.count('<img ')} badges")
    return 0


if __name__ == "__main__":
    sys.exit(main())
