import html
import io
import json
import os
import re
from pathlib import Path
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import urlopen

from bs4 import BeautifulSoup
from PIL import Image, ImageOps

ROOT = Path("docs")
GALLERY = ROOT / "dooles"
SOURCE = "https://chenyichenyi.com/tagged/zoolife"

def read(url, limit=24_000_000):
    with urlopen(url, timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Source response exceeded size limit")
    return data

def public_posts():
    url, visited = SOURCE, set()
    while url:
        if url in visited or urlsplit(url).netloc != urlsplit(SOURCE).netloc:
            raise ValueError("Unexpected archive pagination")
        visited.add(url)
        page = BeautifulSoup(read(url), "html.parser")
        articles = page.select("article")
        if not articles:
            raise ValueError("The public archive did not return posts.")
        for article in articles:
            permalink = article.select_one('time a[href*="/post/"]')
            if not permalink:
                continue
            post_id = re.search(r"/post/(\d+)", permalink["href"])[1]
            caption = article.select_one(".inside .content, .post-caption")
            yield post_id, permalink.get_text(strip=True), caption.get_text("\n", strip=True) if caption else "", [
                image["src"] for image in article.select("img[src]") if media_url(image["src"])
            ]
        older = page.select_one("a.older[href]")
        url = urljoin(url, older["href"]) if older else None

def media_url(url):
    parts = urlsplit(url)
    return parts.scheme == "https" and bool(re.fullmatch(r"\d+\.media\.tumblr\.com", parts.hostname or ""))

def api_posts(key):
    from datetime import datetime
    before = None
    while True:
        query = {"api_key": key, "tag": "zoolife", "limit": 20, "npf": "true"}
        if before is not None:
            query["before"] = before
        try:
            data = json.loads(read("https://api.tumblr.com/v2/blog/chenyishow.tumblr.com/posts?" + urlencode(query)))
        except Exception:
            raise RuntimeError("Tumblr API request failed. Check the API key and blog access.") from None
        posts = data["response"]["posts"]
        if not posts:
            return
        for post in posts:
            blocks = post.get("content", [])
            images = []
            for block in blocks:
                if block.get("type") == "image":
                    media = block.get("media", [])
                    if media and media_url(media[0]["url"]):
                        images.append(media[0]["url"])
            caption = "\n".join(block["text"] for block in blocks if block.get("type") == "text")
            yield str(post["id"]), datetime.fromtimestamp(post["timestamp"]).strftime("%Y-%m-%d"), caption, images
        next_before = posts[-1]["timestamp"]
        if before is not None and next_before >= before:
            raise ValueError("API pagination did not advance")
        before = next_before

def card(post, prefix="", preview=False):
    date, caption, images = post
    if preview:
        images = images[:1]
    pictures = "".join(
        f'<a href="{prefix}{path}" aria-label="查看大圖"><img src="{prefix}{path}" alt="隨手畫日記" width="{width}" height="{height}" loading="lazy"></a>'
        for path, width, height in images
    )
    timestamp = f'<time>{html.escape(date)}</time>'
    note = f'<p>{html.escape(caption)}</p>' if caption else ''
    if caption and pictures and not preview:
        note = f'<details><summary>{timestamp} · 讀日記</summary>{note}</details>'
    else:
        note = timestamp + note
    return f'<article class="doodle-card"><div class="doodle-images">{pictures}</div>{note}</article>'

def main():
    key = os.environ.get("TUMBLR_API_KEY")
    posts = {}
    for post_id, date, caption, images in (api_posts(key) if key else public_posts()):
        if re.fullmatch(r"\d+", post_id):
            posts.setdefault(post_id, (date, caption, list(dict.fromkeys(images))))
    if not posts or not any(post[2] for post in posts.values()):
        raise ValueError("No illustrated diary entries were returned")
    (GALLERY / "images").mkdir(parents=True, exist_ok=True)
    cards = []
    for post_id, (date, caption, images) in posts.items():
        paths = []
        for index, url in enumerate(images, 1):
            path = f"images/{post_id}-{index}.webp"
            with Image.open(io.BytesIO(read(url))) as original:
                image = ImageOps.exif_transpose(original).convert("RGB")
                image.thumbnail((1400, 1400))
                image.save(GALLERY / path, "WEBP", quality=85)
            paths.append((path, image.width, image.height))
        cards.append((date, caption, paths))
    template = Path("scripts/dooles.html").read_text(encoding="utf-8")
    (GALLERY / "index.html").write_text(template.replace("<!-- ENTRIES -->", "".join(card(post) for post in cards)), encoding="utf-8")
    homepage = ROOT / "index.html"
    recent = [post for post in cards if post[2]][:3]
    preview = "".join(card(post, "dooles/", True) for post in recent)
    section = (
        '  <section id="dooles" aria-labelledby="dooles-title">'
        '<div class="dooles-heading"><h2 id="dooles-title"><span lang="en">Dooles</span>'
        '<small class="zh">隨手畫日記</small></h2>'
        '<a href="dooles/"><span class="zh">看全部日記 ↗</span><span class="en">View diary ↗</span></a></div>'
        '<div class="doodle-grid">' + preview + '</div></section>'
    )
    style = '  <link rel="stylesheet" href="dooles/gallery.css?v=5">'
    source = homepage.read_text(encoding="utf-8")
    source = source.replace("</head>", style + "\n</head>")
    source = source.replace('  <section id="picturebooks"', section + '\n  <section id="picturebooks"', 1)
    source = source.replace('<a href="#picturebooks">', '<a href="dooles/"><span class="zh">隨手畫日記</span><span class="en">Dooles</span></a>\n        <a href="#picturebooks">', 1)
    homepage.write_text(source, encoding="utf-8")
    print(f"Built {len(cards)} entries with {sum(len(post[2]) for post in cards)} images.")

if __name__ == "__main__":
    main()
