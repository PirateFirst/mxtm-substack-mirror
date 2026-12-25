#!/usr/bin/env python3
"""MXTM Substack Mirror sync (public data only, Python 3 standard library only).

Keeps this repository in step with the public sources:
  https://mxtm.substack.com/api/v1/archive?sort=new&limit=25 (cursor paging)
  https://mxtm.substack.com/api/v1/posts/<slug>
  https://www.youtube.com/feeds/videos.xml?channel_id=UCZzJ84d9IAKxGCDjXvhM69A

What it does on every run:
  1. Finds Substack posts not yet mirrored and saves each as substack/posts/<slug>.md
     with its FULL-RESOLUTION original cover image in substack/images/<slug>.<ext>
     (originals are never resized or recompressed; a cover is skipped only if the
     single file is 95 MB or larger, because GitHub rejects files over 100 MB).
  2. Merges new entries from the public YouTube RSS feed into youtube/videos.json
     (older videos are never dropped), downloads missing compact thumbnails,
     and rewrites youtube/INDEX.md and the persistent cloned feed youtube/feed.xml.
  3. Re-runs the Substack <-> YouTube cross-linker and rewrites every post header,
     substack/INDEX.md and substack/AUDIO-INDEX.md.

Audio and video binaries are never downloaded; they are linked.
No secrets or keys are needed.

Usage:
  python3 scripts/sync_mirror.py [--limit N] [--workers 6] [--no-thumbs]
"""
import argparse
import datetime as dt
import difflib
import hashlib
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

SUBSTACK = "https://mxtm.substack.com"
YT_CHANNEL_ID = "UCZzJ84d9IAKxGCDjXvhM69A"  # @veejaytsunamix
YT_FEED = "https://www.youtube.com/feeds/videos.xml?channel_id=" + YT_CHANNEL_ID

ROOT = Path(__file__).resolve().parent.parent
SS_DIR = ROOT / "substack"
SS_POSTS = SS_DIR / "posts"
SS_IMG = SS_DIR / "images"
SS_STATE = SS_DIR / "posts.json"
YT_DIR = ROOT / "youtube"
YT_IMG = YT_DIR / "images"
YT_STATE = YT_DIR / "videos.json"

MAX_COVER_BYTES = 95 * 1024 * 1024  # GitHub hard-rejects files over 100 MB
ARCHIVE_PAGE = 25
UA = "Mozilla/5.0 (compatible; mxtm-substack-mirror/1.0; +https://github.com/PirateFirst/mxtm-substack-mirror)"

AUDIO_HOSTS = ("suno.com", "suno.ai", "soundcloud.com", "bandcamp.com", "audiomack.com")
AUDIO_EXT = re.compile(r"\.(mp3|wav|m4a|aac|ogg|flac|opus)(\?|#|$)", re.I)
DIVIDER = re.compile(r"^\s*([=\-_.\u2014\u2013*~#]\s*){3,}$")
TEXT_MARK = "## Text"


def log(*a):
    print(*a, flush=True)


def fetch(url, timeout=60, max_bytes=None, tries=5):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read(max_bytes + 1) if max_bytes else r.read()
                return data, (r.headers.get("Content-Type") or ""), r.geturl()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 403, 404, 410):
                break
        except Exception as e:
            last = e
        time.sleep(3 * (i + 1))
    raise RuntimeError("fetch failed %s: %s" % (url, last))


def fetch_json(url):
    data, _, _ = fetch(url)
    return json.loads(data.decode("utf-8"))


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def clean_md(text):
    """Drop ASCII divider lines (text-to-speech reads them aloud) and trailing spaces."""
    out = []
    for line in (text or "").splitlines():
        if DIVIDER.match(line):
            if out and out[-1] != "":
                out.append("")
            continue
        out.append(line.rstrip())
    s = "\n".join(out)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip() + "\n"


def one_line(s):
    s = html.unescape(s or "")
    s = re.sub(r"\s+", " ", s).strip()
    return s.replace("|", "/").replace("[", "(").replace("]", ")")


def fmt_duration(sec):
    try:
        sec = float(sec)
    except Exception:
        return ""
    if sec <= 0:
        return ""
    sec = int(round(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return ("%d:%02d:%02d" % (h, m, s)) if h else ("%d:%02d" % (m, s))


def iso_date(s):
    return (s or "")[:10]


def safe_name(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")[:120] or "post"

# ---------------------------------------------------------------- HTML parsing

BLOCK_TAGS = {"p", "div", "section", "article", "figure", "figcaption", "blockquote",
              "ul", "ol", "table", "tr", "pre", "h1", "h2", "h3", "h4", "h5", "h6"}


class PostHTML(HTMLParser):
    """Turns Substack post HTML into lightweight Markdown and collects media refs."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.images = []
        self.links = []
        self.audio = []  # (url, kind, duration, label)
        self.href_stack = []
        self.list_stack = []
        self.skip_depth = 0
        self.in_pre = False

    def _nl(self, n=2):
        self.parts.append("\n" * n)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "svg", "button", "form", "noscript"):
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        comp = a.get("data-component-name") or ""
        if "AudioPlaceholder" in comp or "native-audio" in (a.get("class") or ""):
            dur, mid, label = "", "", ""
            try:
                d = json.loads(a.get("data-attrs") or "{}")
                dur = d.get("duration") or ""
                mid = d.get("mediaUploadId") or ""
                label = d.get("label") or ""
            except Exception:
                pass
            url = ("https://api.substack.com/api/v1/audio/upload/%s/src" % mid) if mid else ""
            self.audio.append((url, "embedded audio", dur, label))
        if tag in ("audio",):
            if a.get("src"):
                self.audio.append((a["src"], "audio tag", "", ""))
        if tag == "source":
            src = a.get("src") or ""
            if (a.get("type") or "").startswith("audio/") or AUDIO_EXT.search(src):
                self.audio.append((src, "audio source", "", ""))
        if tag == "iframe":
            src = a.get("src") or ""
            if any(h in src for h in AUDIO_HOSTS):
                self.audio.append((src, "embedded player", "", ""))
        if tag == "a":
            href = a.get("href") or ""
            self.href_stack.append(href)
            if href:
                self.links.append(href)
            cls = a.get("class") or ""
            if "image-link" in cls and href.startswith("http") and is_image_url(href):
                self.images.append(href)
        if tag == "img":
            src = a.get("src") or ""
            if src.startswith("http") and is_image_url(src) and "image-link" not in json.dumps(self.href_stack):
                # Prefer the full-size link collected from the wrapping anchor.
                if not self.images or src not in self.images[-1:]:
                    self.images.append(src)
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._nl()
            self.parts.append("#" * min(int(tag[1]) + 1, 6) + " ")
        elif tag == "li":
            self._nl(1)
            self.parts.append("  " * max(len(self.list_stack) - 1, 0) + "- ")
        elif tag in ("ul", "ol"):
            self.list_stack.append(tag)
            self._nl(1)
        elif tag == "blockquote":
            self._nl()
            self.parts.append("> ")
        elif tag == "br":
            self.parts.append("\n")
        elif tag == "hr":
            self._nl()
        elif tag in BLOCK_TAGS:
            self._nl()
        elif tag in ("strong", "b"):
            self.parts.append("**")
        elif tag in ("em", "i"):
            self.parts.append("*")
        elif tag == "pre":
            self.in_pre = True
            self._nl()

    def handle_endtag(self, tag):
        if tag in ("script", "style", "svg", "button", "form", "noscript"):
            self.skip_depth = max(self.skip_depth - 1, 0)
            return
        if self.skip_depth:
            return
        if tag == "a" and self.href_stack:
            href = self.href_stack.pop()
            if href.startswith("http") and "substack.com/subscribe" not in href and not is_image_url(href):
                self.parts.append(" (%s)" % href)
        if tag in ("strong", "b"):
            self.parts.append("**")
        elif tag in ("em", "i"):
            self.parts.append("*")
        elif tag in ("ul", "ol"):
            if self.list_stack:
                self.list_stack.pop()
            self._nl(1)
        elif tag in BLOCK_TAGS or tag == "li":
            self._nl(1 if tag == "li" else 2)
        if tag == "pre":
            self.in_pre = False

    def handle_data(self, data):
        if self.skip_depth:
            return
        if not self.in_pre:
            data = re.sub(r"\s+", " ", data)
        self.parts.append(data)

    def markdown(self):
        text = "".join(self.parts)
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n[ \t]+(?![-*])", "\n", text)
        text = re.sub(r"\*\*\s*\*\*", "", text)
        text = re.sub(r"(?<!\*)\*\s*\*(?!\*)", "", text)
        return clean_md(text)


def parse_post_html(body):
    p = PostHTML()
    try:
        p.feed(body or "")
        p.close()
    except Exception:
        pass
    return p



def is_image_url(u):
    u = html.unescape(u or "")
    path = urllib.parse.urlsplit(u).path.lower()
    if "substackcdn.com/image/" in u or "substack-post-media.s3" in u:
        return True
    return bool(re.search(r"\.(jpe?g|png|gif|webp|avif)$", path))


def image_ext(ctype, url):
    c = (ctype or "").split(";")[0].strip().lower()
    ext = {"image/jpeg": ".jpg", "image/jpg": ".jpg", "image/png": ".png", "image/gif": ".gif",
           "image/webp": ".webp", "image/avif": ".avif"}.get(c, "")
    if not ext:
        m = re.search(r"\.(jpe?g|png|gif|webp|avif)$", urllib.parse.urlsplit(url).path.lower())
        if m:
            ext = ".jpg" if m.group(1) == "jpeg" else "." + m.group(1)
    return ext


def original_image_url(url):
    """Return the full-resolution original behind a Substack CDN proxy URL, if any."""
    u = html.unescape(url or "")
    if "substackcdn.com/image/fetch/" in u:
        target = u.split("/image/fetch/", 1)[1].partition("/")[2]
        if target:
            return urllib.parse.unquote(target)
    return u

def normalize_audio_url(u):
    u = html.unescape((u or "").strip())
    if not u.startswith("http"):
        return ""
    parts = urllib.parse.urlsplit(u)
    q = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query) if not k.lower().startswith("utm_")]
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(q), ""))


def collect_audio(meta, body_parser, rss):
    found = []

    def add(url, kind, duration="", label="", source=""):
        url = normalize_audio_url(url)
        if not url:
            if kind:
                found.append({"url": "", "kind": kind, "duration": fmt_duration(duration), "label": label or "", "source": source})
            return
        found.append({"url": url, "kind": kind, "duration": fmt_duration(duration), "label": label or "", "source": source})

    if rss and (rss.get("enclosure_type") or "").startswith("audio/"):
        add(rss.get("enclosure_url"), "podcast enclosure", meta.get("podcast_duration"), "", "RSS enclosure")
    if meta.get("podcast_url"):
        add(meta["podcast_url"], "podcast audio" if meta.get("type") == "podcast" else "post audio",
            meta.get("podcast_duration"), "", "archive podcast_url")
    pu = meta.get("podcastUpload") or {}
    if isinstance(pu, dict) and pu.get("id") and not meta.get("podcast_url"):
        add("https://api.substack.com/api/v1/audio/upload/%s/src" % pu["id"], "podcast audio", pu.get("duration"), pu.get("name") or "", "podcastUpload")
    for key in ("audio_items", "audioItems"):
        for item in meta.get(key) or []:
            if isinstance(item, dict):
                add(item.get("audio_url") or item.get("url"), "audio item", item.get("duration"), item.get("title") or "", key)
    vo = meta.get("voiceoverUpload") or {}
    if isinstance(vo, dict) and vo.get("id"):
        add("https://api.substack.com/api/v1/audio/upload/%s/src" % vo["id"], "voiceover", vo.get("duration"), "", "voiceoverUpload")
    elif meta.get("voiceover_upload_id"):
        add("https://api.substack.com/api/v1/audio/upload/%s/src" % meta["voiceover_upload_id"], "voiceover", "", "", "voiceover_upload_id")
    if body_parser:
        for url, kind, dur, label in body_parser.audio:
            add(url, kind, dur, label, "post body embed")
        for href in body_parser.links:
            h = normalize_audio_url(href)
            host = urllib.parse.urlsplit(h).netloc.lower() if h else ""
            if h and (any(host == a or host.endswith("." + a) for a in AUDIO_HOSTS) or AUDIO_EXT.search(h)):
                kind = "song link" if any(a in host for a in AUDIO_HOSTS) else "audio file link"
                add(h, kind, "", "", "post body link")
    if any(f["source"] == "RSS enclosure" for f in found):
        found = [f for f in found if not (f["source"] == "archive podcast_url" and f["kind"] == "podcast audio")]
    # Deduplicate: same URL once; drop URL-less embeds already covered by a URL entry.
    out, seen = [], set()
    have_url = any(f["url"] for f in found)
    for f in found:
        key = f["url"] or ("nourl:" + f["kind"] + f["duration"])
        if key in seen:
            continue
        if not f["url"] and have_url:
            continue
        seen.add(key)
        out.append(f)
    # Merge durations: embedded entries may carry duration for the same upload.
    return out



# ---------------------------------------------------------------- Substack

def archive_posts():
    posts, cursor, pages = [], None, 0
    while pages < 200:
        url = "%s/api/v1/archive?sort=new&limit=%d" % (SUBSTACK, ARCHIVE_PAGE)
        if cursor:
            url += "&cursor=" + urllib.parse.quote(cursor)
        d = fetch_json(url)
        batch = d.get("posts") or []
        if not batch:
            break
        posts.extend(batch)
        pages += 1
        cursor = d.get("nextCursor")
        if not cursor:
            break
        time.sleep(0.4)
    seen, out = set(), []
    for p in posts:
        if p.get("slug") and p["slug"] not in seen:
            seen.add(p["slug"])
            out.append(p)
    return out


def fetch_post(meta):
    slug = meta["slug"]
    try:
        full = fetch_json("%s/api/v1/posts/%s" % (SUBSTACK, urllib.parse.quote(slug)))
        if isinstance(full, dict) and full.get("slug"):
            merged = dict(meta)
            merged.update({k: v for k, v in full.items() if v is not None})
            return merged, None
    except Exception as e:
        return meta, str(e)[:120]
    return meta, "empty post response"


def download_cover(slug, url):
    """Save the full-resolution original cover. Returns (filename, sha1, note)."""
    if not url or not url.startswith("http"):
        return None, None, "no cover"
    src = original_image_url(url)
    try:
        data, ctype, _ = fetch(src, max_bytes=MAX_COVER_BYTES)
    except Exception as e:
        return None, None, "download failed: %s" % str(e)[:80]
    if not ((ctype or "").lower().startswith("image/") or image_ext(ctype, src)):
        return None, None, "not an image (%s)" % ctype
    if len(data) >= MAX_COVER_BYTES:
        return None, None, "single file 95 MB or larger"
    ext = image_ext(ctype, src) or ".jpg"
    sha = hashlib.sha1(data).hexdigest()
    SS_IMG.mkdir(parents=True, exist_ok=True)
    fname = safe_name(slug) + ext
    (SS_IMG / fname).write_bytes(data)
    return fname, sha, ""


def build_record(meta, err):
    slug = meta["slug"]
    body = meta.get("body_html") or ""
    parser = parse_post_html(body) if body else None
    body_md = parser.markdown() if parser else ""
    if not body_md.strip():
        body_md = clean_md(meta.get("description") or meta.get("truncated_body_text") or "")
    audio = collect_audio(meta, parser, None)
    inline = []
    if parser:
        for u in parser.images:
            u = original_image_url(u)
            if u.startswith("http") and u not in inline:
                inline.append(u)
    rec = {
        "slug": slug,
        "file": safe_name(slug),
        "title": meta.get("title") or slug,
        "subtitle": meta.get("subtitle") or "",
        "date": iso_date(meta.get("post_date")),
        "date_full": meta.get("post_date") or "",
        "url": meta.get("canonical_url") or "%s/p/%s" % (SUBSTACK, slug),
        "type": meta.get("type") or "newsletter",
        "audience": meta.get("audience") or "",
        "wordcount": meta.get("wordcount") or 0,
        "cover_image": original_image_url(meta.get("cover_image") or ""),
        "podcast_url": normalize_audio_url(meta.get("podcast_url") or ""),
        "podcast_duration": fmt_duration(meta.get("podcast_duration")),
        "audio": audio,
        "inline_images": inline[:40],
        "body_md": body_md,
    }
    if err and not body:
        rec["fetch_note"] = err
    return rec


def sync_substack(state, limit, workers):
    posts = state.setdefault("posts", {})
    try:
        archive = archive_posts()
    except Exception as e:
        log("Substack archive unavailable:", e)
        return {"added": 0, "archive": 0}
    log("Substack archive lists %d posts" % len(archive))
    SS_POSTS.mkdir(parents=True, exist_ok=True)
    todo = []
    for meta in archive:
        slug = meta["slug"]
        rec = posts.get(slug)
        if rec is None or not (SS_POSTS / ((rec.get("file") or safe_name(slug)) + ".md")).exists() or rec.get("fetch_note"):
            todo.append(meta)
    if limit:
        todo = todo[:limit]
    log("Substack posts to fetch: %d" % len(todo))
    added = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i, (meta, err) in enumerate(ex.map(fetch_post, todo), 1):
            rec = build_record(meta, err)
            old = posts.get(rec["slug"]) or {}
            for k in ("cover_file", "cover_sha1", "cover_note"):
                if old.get(k):
                    rec[k] = old[k]
            posts[rec["slug"]] = rec
            added += 1
            if i % 50 == 0:
                log("  fetched %d/%d" % (i, len(todo)))
                save_state(state)
    # Refresh light metadata (title, audio) for posts already mirrored, from the archive listing.
    for meta in archive:
        rec = posts.get(meta["slug"])
        if rec and meta not in todo:
            rec["title"] = meta.get("title") or rec["title"]
            if meta.get("podcast_url") and not rec.get("podcast_url"):
                rec["podcast_url"] = normalize_audio_url(meta["podcast_url"])
    save_state(state)
    # Covers: full-resolution originals, only when missing.
    need = [r for r in posts.values() if r.get("cover_image") and not (r.get("cover_file") and (SS_IMG / r["cover_file"]).exists())
            and not (r.get("cover_note") or "").startswith("single file")]
    log("Cover images to download (full-resolution originals): %d" % len(need))

    def job(r):
        return r["slug"], download_cover(r["slug"], r["cover_image"])

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i, (slug, (fname, sha, note)) in enumerate(ex.map(job, need), 1):
            rec = posts[slug]
            if fname:
                rec["cover_file"], rec["cover_sha1"] = fname, sha
                rec.pop("cover_note", None)
            else:
                rec["cover_note"] = note
            if i % 100 == 0:
                log("  covers %d/%d" % (i, len(need)))
    dedupe_covers(posts)
    save_state(state)
    return {"added": added, "archive": len(archive)}


def dedupe_covers(posts):
    """Identical original covers are stored once; later posts point to the first copy."""
    by_sha = {}
    for rec in sorted(posts.values(), key=lambda r: r.get("date_full") or ""):
        f = rec.get("cover_file")
        if not f or not (SS_IMG / f).exists():
            continue
        sha = rec.get("cover_sha1")
        if not sha:
            sha = hashlib.sha1((SS_IMG / f).read_bytes()).hexdigest()
            rec["cover_sha1"] = sha
        first = by_sha.get(sha)
        if first is None:
            by_sha[sha] = f
        elif first != f:
            try:
                (SS_IMG / f).unlink()
            except FileNotFoundError:
                pass
            rec["cover_file"] = first


# ---------------------------------------------------------------- YouTube

def xml_escape(s):
    return html.escape(s or "", quote=True)


def sync_youtube(yt, thumbs=True, workers=8):
    vids = yt.setdefault("videos", {})
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015",
          "m": "http://search.yahoo.com/mrss/"}
    new = 0
    try:
        data, _, _ = fetch(YT_FEED)
        root = ET.fromstring(data)
        yt["channel_title"] = root.findtext("a:title", default="", namespaces=ns) or yt.get("channel_title", "")
        for e in root.findall("a:entry", ns):
            vid = e.findtext("yt:videoId", default="", namespaces=ns)
            if not vid:
                continue
            link_el = e.find("a:link", ns)
            url = link_el.get("href") if link_el is not None else "https://www.youtube.com/watch?v=" + vid
            group = e.find("m:group", ns)
            desc = group.findtext("m:description", default="", namespaces=ns) if group is not None else ""
            rec = vids.get(vid)
            if rec is None:
                rec = {"video_id": vid, "first_seen": dt.date.today().isoformat(),
                       "kind": "short" if "/shorts/" in url else "video"}
                vids[vid] = rec
                new += 1
            rec.update({
                "title": e.findtext("a:title", default="", namespaces=ns) or rec.get("title", ""),
                "url": url,
                "published": e.findtext("a:published", default="", namespaces=ns),
                "updated": e.findtext("a:updated", default="", namespaces=ns),
            })
            if desc:
                rec["description"] = desc
    except Exception as e:
        log("YouTube feed unavailable:", e)
    got = 0
    if thumbs:
        missing = [v for v in vids if not (YT_IMG / (v + ".jpg")).exists()]

        def tjob(v):
            try:
                data, ctype, _ = fetch("https://i.ytimg.com/vi/%s/hqdefault.jpg" % v, max_bytes=5_000_000)
                if (ctype or "").startswith("image/"):
                    YT_IMG.mkdir(parents=True, exist_ok=True)
                    (YT_IMG / (v + ".jpg")).write_bytes(data)
                    return True
            except Exception as ex:
                log("  thumbnail failed", v, str(ex)[:80])
            return False

        with ThreadPoolExecutor(max_workers=workers) as ex:
            got = sum(1 for ok in ex.map(tjob, missing) if ok)
    for v, rec in vids.items():
        if (YT_IMG / (v + ".jpg")).exists():
            rec["thumbnail"] = "images/%s.jpg" % v
    yt["channel_id"] = YT_CHANNEL_ID
    YT_DIR.mkdir(parents=True, exist_ok=True)
    save_json(YT_STATE, yt)
    return new, got


def yt_sort_key(r):
    # Newest first: dated entries by date; undated entries keep channel order (lower order = newer).
    return r.get("published") or ""


def write_youtube_outputs(yt):
    vids = list(yt["videos"].values())
    dated = sorted([r for r in vids if r.get("published")], key=yt_sort_key, reverse=True)
    undated = sorted([r for r in vids if not r.get("published")], key=lambda r: r.get("order", 10**9))
    ordered = dated + undated
    title = (yt.get("channel_title") or "YouTube channel").strip()
    L = ["# YouTube channel index", "",
         "Channel: [%s](https://www.youtube.com/channel/%s) (@veejaytsunamix). Titles, links and compact thumbnails only; no video files are stored." % (
             one_line(title), YT_CHANNEL_ID), "",
         "The persistent cloned feed [feed.xml](feed.xml) keeps every video listed here, while YouTube's own RSS feed only shows the latest 15.", "",
         "Videos indexed: %d" % len(ordered), ""]
    for r in ordered:
        bits = []
        if r.get("published"):
            bits.append(iso_date(r["published"]))
        if r.get("kind") == "short":
            bits.append("short")
        if r.get("duration"):
            bits.append("duration " + fmt_duration(r["duration"]))
        L.append("- %s[%s](%s)%s" % ("", one_line(r.get("title") or r["video_id"]), r.get("url"),
                                   (" (" + ", ".join(bits) + ")") if bits else ""))
    (YT_DIR / "INDEX.md").write_text(clean_md("\n".join(L)), encoding="utf-8")

    chan = YT_CHANNEL_ID
    updated = max([r.get("updated") or r.get("published") or "" for r in vids] or [""])
    X = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/" xmlns="http://www.w3.org/2005/Atom">',
         "  <title>%s (persistent mirror)</title>" % xml_escape(title),
         '  <link rel="self" href="https://raw.githubusercontent.com/PirateFirst/mxtm-substack-mirror/main/youtube/feed.xml"/>',
         '  <link rel="alternate" href="https://www.youtube.com/channel/%s"/>' % chan,
         "  <id>yt:channel:%s</id>" % chan[2:],
         "  <yt:channelId>%s</yt:channelId>" % chan[2:],
         "  <updated>%s</updated>" % xml_escape(updated),
         "  <author>",
         "    <name>%s</name>" % xml_escape(title),
         "    <uri>https://www.youtube.com/channel/%s</uri>" % chan,
         "  </author>"]
    for r in ordered:
        vid = r["video_id"]
        X += ["  <entry>",
              "    <id>yt:video:%s</id>" % xml_escape(vid),
              "    <yt:videoId>%s</yt:videoId>" % xml_escape(vid),
              "    <yt:channelId>%s</yt:channelId>" % chan[2:],
              "    <title>%s</title>" % xml_escape(r.get("title")),
              '    <link rel="alternate" href="%s"/>' % xml_escape(r.get("url") or "https://www.youtube.com/watch?v=" + vid),
              "    <published>%s</published>" % xml_escape(r.get("published")),
              "    <updated>%s</updated>" % xml_escape(r.get("updated") or r.get("published")),
              "    <media:group>",
              "      <media:title>%s</media:title>" % xml_escape(r.get("title")),
              '      <media:thumbnail url="https://i.ytimg.com/vi/%s/hqdefault.jpg" width="480" height="360"/>' % xml_escape(vid),
              "      <media:description>%s</media:description>" % xml_escape(r.get("description")),
              "    </media:group>",
              "  </entry>"]
    X.append("</feed>")
    (YT_DIR / "feed.xml").write_text("\n".join(X) + "\n", encoding="utf-8")
    return len(ordered)


# ---------------------------------------------------------------- Cross-linker

STOP = {"the", "a", "an", "of", "and", "de", "la", "le", "el", "los", "las", "y", "en", "to", "in", "on", "for",
        "du", "des", "et", "un", "une", "del", "por", "con", "litcore", "mxtm", "pirate", "first"}


def norm_title(s):
    s = html.unescape(s or "")
    s = unicodedata.normalize("NFKC", s).lower()
    s = "".join(c for c in s if not (unicodedata.combining(c) and ord(c) < 0x300 + 0x40))
    s = s.replace("&", " and ")
    s = re.sub(r"#\w+", " ", s)
    s = "".join(c if c.isalnum() else " " for c in s)
    return re.sub(r"\s+", " ", s).strip()


def tokens(s):
    return [t for t in s.split() if t not in STOP]


def slug_words(slug):
    return norm_title(re.sub(r"-[0-9a-f]{3}$", "", slug or "").replace("-", " "))


def similarity(a, b):
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    seq = difflib.SequenceMatcher(None, a, b).ratio()
    ta, tb = set(tokens(a)), set(tokens(b))
    jac = len(ta & tb) / len(ta | tb) if ta and tb else 0.0
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    sub = 0.0
    if len(short) >= 14 and len(tokens(short)) >= 2 and short in long_ and len(short) / len(long_) >= 0.6:
        sub = 0.85
    return max(seq, jac, sub)


def duration_seconds(d):
    try:
        parts = [int(x) for x in str(d).split(":")]
    except Exception:
        return 0
    t = 0
    for x in parts:
        t = t * 60 + x
    return t


def plausible(n, v, rec):
    """Reject loose title matches whose distinctive words disagree."""
    a, b = set(tokens(n)), set(tokens(v["_n"]))
    if not a or not b:
        return False
    shared = a & b
    if len(shared) / len(a | b) < 0.6:
        return False
    ps = duration_seconds(rec.get("podcast_duration"))
    if ps and v.get("duration") and ps > 60:
        ratio = float(v["duration"]) / ps
        if ratio < 0.8 or ratio > 1.25:
            return False
    return True


def crosslink(state, yt):
    vids = list(yt.get("videos", {}).values())
    by_slug = {}
    index = []
    for v in vids:
        nv = norm_title(v.get("title"))
        v["_n"] = nv
        for m in re.finditer(r"mxtm\.substack\.com/p/([A-Za-z0-9\-]+)", v.get("description") or ""):
            by_slug.setdefault(m.group(1), []).append(v)
        index.append(v)
    exact = {}
    for v in index:
        if v["_n"]:
            exact.setdefault(v["_n"], []).append(v)

    def rank(v):
        # Prefer full videos over shorts, then longer duration, then dated.
        return (0 if v.get("kind") == "short" else 1, float(v.get("duration") or 0), v.get("published") or "")

    matched = 0
    for rec in state.get("posts", {}).values():
        best, score, how = None, 0.0, ""
        cands = by_slug.get(rec["slug"])
        if cands:
            best, score, how = max(cands, key=rank), 1.0, "YouTube description links this post"
        if best is None:
            names = [norm_title(rec.get("title"))]
            sw = slug_words(rec["slug"])
            if sw and sw not in names:
                names.append(sw)
            for n in names:
                if n in exact:
                    best, score, how = max(exact[n], key=rank), 1.0, "identical title"
                    break
            if best is None:
                for n in names:
                    if len(n) < 6:
                        continue
                    for v in index:
                        s = similarity(n, v["_n"])
                        if s > score or (s == score and best is not None and rank(v) > rank(best)):
                            best, score = v, s
                if best is not None and score >= 0.78 and plausible(names[0], best, rec):
                    how = "similar title (%.2f)" % score
                else:
                    best = None
        if best is None and rec.get("podcast_duration"):
            # Same audio length (within 2 seconds) plus a related title confirms a match
            # when titles differ only by decoration, or for scripts the title pass missed.
            ps = duration_seconds(rec.get("podcast_duration"))
            n = norm_title(rec.get("title"))
            cands = []
            for v in index:
                if ps and v.get("duration") and abs(float(v["duration"]) - ps) <= 2:
                    sim = similarity(n, v["_n"]) if n and v["_n"] else 0.0
                    if sim >= 0.6 or (n and v["_n"] and (n in v["_n"] or v["_n"] in n)):
                        cands.append((sim, v))
            if cands:
                sim, best = max(cands, key=lambda t: (t[0], rank(t[1])))
                how = "same duration and related title (%.2f)" % sim
        if best is not None:
            rec["youtube"] = {"video_id": best["video_id"], "title": best.get("title") or "",
                              "url": best.get("url") or "https://www.youtube.com/watch?v=" + best["video_id"],
                              "match": how}
            others = [v for v in (exact.get(best["_n"]) or []) if v["video_id"] != best["video_id"]]
            if others:
                o = max(others, key=rank)
                rec["youtube"]["alternate"] = {"title": o.get("title") or "", "url": o.get("url")}
            else:
                rec["youtube"].pop("alternate", None)
            matched += 1
        else:
            rec.pop("youtube", None)
    for v in vids:
        v.pop("_n", None)
    return matched


# ---------------------------------------------------------------- Writers

def post_markdown(rec):
    L = ["# " + one_line(rec["title"]), ""]
    if rec.get("subtitle"):
        L += ["*" + one_line(rec["subtitle"]) + "*", ""]
    L += ["Date: " + rec.get("date", ""), "",
          "Canonical Substack URL: [%s](%s)" % (rec["url"], rec["url"]), "",
          "Type: %s" % (rec.get("type") or "newsletter"), "",
          "Word count: %s" % (rec.get("wordcount") or 0), ""]
    if rec.get("cover_file"):
        L += ["Cover image (full-resolution original):", "",
              "![Cover of %s](../images/%s)" % (one_line(rec["title"]), rec["cover_file"]), ""]
    elif rec.get("cover_image"):
        L += ["Cover image (original on Substack): [%s](%s)" % (rec["cover_image"], rec["cover_image"]), ""]
    y = rec.get("youtube")
    if y:
        L += ["Matched YouTube audio/video: [%s](%s)" % (one_line(y["title"]), y["url"]), ""]
        if y.get("alternate"):
            L += ["Also on YouTube: [%s](%s)" % (one_line(y["alternate"]["title"]), y["alternate"]["url"]), ""]
    else:
        L += ["Matched YouTube audio/video: none found", ""]
    if rec.get("podcast_url"):
        d = rec.get("podcast_duration")
        L += ["Substack audio backup: [%s](%s)%s" % (rec["podcast_url"], rec["podcast_url"], (" (duration %s)" % d) if d else ""), ""]
    extra = [a for a in rec.get("audio") or [] if a.get("url") and a["url"] != rec.get("podcast_url")]
    if extra:
        L += ["## Sound files and songs", ""]
        for a in extra:
            bits = [a["kind"]]
            if a.get("duration"):
                bits.append("duration " + a["duration"])
            if a.get("label"):
                bits.append(one_line(a["label"]))
            L.append("- [%s](%s): %s" % (a["url"], a["url"], ", ".join(bits)))
        L.append("")
    if rec.get("inline_images"):
        L += ["## Images in this post (originals on Substack)", ""]
        for u in rec["inline_images"]:
            L += ["![](%s)" % u, ""]
    L += [TEXT_MARK, "", rec.get("body_md") or ""]
    return clean_md("\n".join(L))


def write_posts(state):
    SS_POSTS.mkdir(parents=True, exist_ok=True)
    for rec in state.get("posts", {}).values():
        (SS_POSTS / (rec["file"] + ".md")).write_text(post_markdown(rec), encoding="utf-8")


def sorted_posts(state):
    return sorted(state.get("posts", {}).values(), key=lambda r: r.get("date_full") or r.get("date") or "", reverse=True)


def write_substack_indexes(state):
    posts = sorted_posts(state)
    matched = sum(1 for r in posts if r.get("youtube"))
    L = ["# MXTM Substack mirror index", "",
         "Source: [MXTM's Newsletter](%s), by Pirate First By Nature. Every public post is mirrored as Markdown in [posts](posts/), with its full-resolution original cover image in [images](images/). Posts with audio or a YouTube match are listed in [AUDIO-INDEX.md](AUDIO-INDEX.md)." % SUBSTACK, "",
         "Posts mirrored: %d" % len(posts), "",
         "Posts matched to a YouTube audio/video: %d" % matched, ""]
    for r in posts:
        line = "- %s: [%s](posts/%s.md), [Substack](%s)" % (r.get("date", ""), one_line(r["title"]), r["file"], r["url"])
        if r.get("youtube"):
            line += ", [YouTube](%s)" % r["youtube"]["url"]
        L.append(line)
    (SS_DIR / "INDEX.md").write_text(clean_md("\n".join(L)), encoding="utf-8")

    rows = [r for r in posts if r.get("youtube") or r.get("podcast_url") or
            any(a.get("url") for a in r.get("audio") or [])]
    n_yt = sum(1 for r in rows if r.get("youtube"))
    n_pod = sum(1 for r in posts if r.get("podcast_url"))
    songs = [(r, a) for r in posts for a in r.get("audio") or []
             if a.get("url") and any(h in a["url"] for h in AUDIO_HOSTS)]
    A = ["# MXTM Substack audio and songs index", "",
         "Sound files and songs attached to MXTM's Newsletter posts. The lightweight YouTube copies on the [@veejaytsunamix channel](https://www.youtube.com/channel/%s) come first; the Substack audio URL is kept as the backup. No audio binaries are stored in this repository." % YT_CHANNEL_ID, "",
         "Posts listed: %d" % len(rows), "",
         "Posts with a matched YouTube audio/video: %d" % n_yt, "",
         "Posts with a Substack audio file (podcast_url): %d" % n_pod, "",
         "Song links (Suno, SoundCloud, Bandcamp and similar): %d" % len(songs), ""]
    for r in rows:
        A.append("## %s: %s" % (r.get("date", ""), one_line(r["title"])))
        A.append("")
        A.append("Post: [local file](posts/%s.md), [Substack](%s)" % (r["file"], r["url"]))
        A.append("")
        if r.get("youtube"):
            A.append("YouTube audio/video: [%s](%s)" % (one_line(r["youtube"]["title"]), r["youtube"]["url"]))
            A.append("")
            if r["youtube"].get("alternate"):
                A.append("Also on YouTube: [%s](%s)" % (one_line(r["youtube"]["alternate"]["title"]), r["youtube"]["alternate"]["url"]))
                A.append("")
        if r.get("podcast_url"):
            d = r.get("podcast_duration")
            A.append("Substack audio backup: [%s](%s)%s" % (r["podcast_url"], r["podcast_url"], (" (duration %s)" % d) if d else ""))
            A.append("")
        for a in r.get("audio") or []:
            if a.get("url") and a["url"] != r.get("podcast_url"):
                A.append("Other sound: [%s](%s) (%s%s)" % (a["url"], a["url"], a["kind"], (", duration " + a["duration"]) if a.get("duration") else ""))
                A.append("")
    (SS_DIR / "AUDIO-INDEX.md").write_text(clean_md("\n".join(A)), encoding="utf-8")
    return {"posts": len(posts), "matched": matched, "audio_rows": len(rows), "podcast": n_pod, "songs": len(songs)}


def hydrate_bodies(state):
    for rec in state.get("posts", {}).values():
        if rec.get("body_md"):
            continue
        path = SS_POSTS / (rec["file"] + ".md")
        if path.exists():
            text = path.read_text(encoding="utf-8")
            marker = "\n" + TEXT_MARK + "\n"
            rec["body_md"] = text.split(marker, 1)[1].strip() + "\n" if marker in text else ""


def save_state(state):
    slim = {"posts": {k: {kk: vv for kk, vv in r.items() if kk != "body_md"} for k, r in state.get("posts", {}).items()}}
    save_json(SS_STATE, slim)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, default=0, help="max new Substack posts to fetch this run (0 = all)")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--no-thumbs", action="store_true")
    args = ap.parse_args()
    state = load_json(SS_STATE, {"posts": {}})
    hydrate_bodies(state)
    yt = load_json(YT_STATE, {"channel_id": YT_CHANNEL_ID, "videos": {}})
    s = sync_substack(state, args.limit, max(args.workers, 1))
    new, thumbs = sync_youtube(yt, thumbs=not args.no_thumbs)
    matched = crosslink(state, yt)
    write_posts(state)
    stats = write_substack_indexes(state)
    nvid = write_youtube_outputs(yt)
    save_state(state)
    covers = len([p for p in SS_IMG.glob("*") if p.is_file()]) if SS_IMG.exists() else 0
    log("Summary: archive %d, new posts %d, mirrored %d, cover files %d, YouTube videos %d (new from RSS %d, thumbnails downloaded %d), matched %d, audio rows %d, podcast_url %d, song links %d" % (
        s["archive"], s["added"], stats["posts"], covers, nvid, new, thumbs, matched, stats["audio_rows"], stats["podcast"], stats["songs"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
