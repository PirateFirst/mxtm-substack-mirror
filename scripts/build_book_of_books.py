#!/usr/bin/env python3
"""Book of Books, full-mirror offline restore reader generator.

Reads the pinned public mirror commit of PirateFirst/mxtm-substack-mirror and writes:
  RESTORE-MANIFEST.json   schema mxtm.restore.full.v1, every mirrored file
  SHA256SUMS.txt          repository-relative paths, check from the repository root
  docs/index.html         standalone offline reader with every post embedded verbatim
  docs/.nojekyll

Original mirrored Markdown posts and original cover images are only read, never written.
Cover thumbnails are derivatives held in memory and embedded in the reader only.
Standard library plus Pillow. No network access.
"""
from pathlib import Path
from PIL import Image
import argparse, base64, datetime, hashlib, io, json, subprocess, sys

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = "0e716081d8db4bd7739d30bb7fedc243c23f3d9c"
THUMB_WIDTH = 220
THUMB_QUALITY = 62

INDEX_FILES = [
    "README.md",
    "substack/INDEX.md",
    "substack/AUDIO-INDEX.md",
    "substack/posts.json",
    "youtube/INDEX.md",
    "youtube/videos.json",
    "youtube/feed.xml",
]


def git(*args, binary=False):
    out = subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout
    return out if binary else out.decode("utf-8")


def blob_sha1(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def classify(path: str) -> str:
    if path.startswith("substack/posts/") and path.endswith(".md"):
        return "post"
    if path.startswith("substack/images/"):
        return "cover"
    if path.startswith("youtube/images/"):
        return "youtube_thumbnail"
    return "index"


def mirrored_paths(commit):
    paths = []
    for line in git("ls-tree", "-r", commit).splitlines():
        meta, path = line.split("\t", 1)
        mode, kind, sha = meta.split()
        if kind != "blob":
            continue
        if path in INDEX_FILES or path.startswith(("substack/posts/", "substack/images/", "youtube/images/")):
            paths.append((path, sha))
    order = {"post": 0, "cover": 1, "index": 2, "youtube_thumbnail": 3}
    paths.sort(key=lambda p: (order[classify(p[0])], p[0]))
    return paths


def build_manifest(commit):
    files = []
    for path, tree_sha in mirrored_paths(commit):
        data = (ROOT / path).read_bytes()
        committed = git("show", f"{commit}:{path}", binary=True)
        local_blob = blob_sha1(data)
        files.append({
            "path": path,
            "kind": classify(path),
            "bytes": len(data),
            "git_blob_sha1": tree_sha,
            "sha256": hashlib.sha256(data).hexdigest(),
            "git_verified": local_blob == tree_sha and committed == data,
            "url": f"https://raw.githubusercontent.com/PirateFirst/mxtm-substack-mirror/{commit}/{path}",
        })
    counts = {}
    for f in files:
        c = counts.setdefault(f["kind"], {"files": 0, "bytes": 0})
        c["files"] += 1
        c["bytes"] += f["bytes"]
    manifest = {
        "schema": "mxtm.restore.full.v1",
        "repo": "PirateFirst/mxtm-substack-mirror",
        "source_commit": commit,
        "checked_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "totals": {
            "files": len(files),
            "bytes": sum(f["bytes"] for f in files),
            "git_verified": sum(1 for f in files if f["git_verified"]),
            "by_kind": counts,
        },
        "files": files,
        "scope": (
            "Full public mirror restore record: every mirrored Substack Markdown post, every full-resolution "
            "original Substack cover image, the repository README, the Substack indexes and posts.json, and the "
            "YouTube channel index, videos.json, cloned feed and compact YouTube thumbnails. Audio and video files "
            "are not stored in the mirror and are not certified here. The private vault and raw source export "
            "completeness are not certified. Git blob SHA-1 and byte lengths verified against the pinned tree; "
            "SHA-256 recorded independently for future offline comparison. SHA256SUMS.txt paths are relative to the "
            "repository root."
        ),
    }
    return manifest


def write_sums(manifest):
    lines = [f"{f['sha256']}  {f['path']}" for f in manifest["files"]]
    (ROOT / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def thumbnail(path: Path) -> bytes:
    with Image.open(path) as im:
        try:
            im.seek(0)
        except EOFError:
            pass
        im = im.convert("RGB")
        im.thumbnail((THUMB_WIDTH, THUMB_WIDTH * 3), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        im.save(out, format="WEBP", quality=THUMB_QUALITY, method=6)
        return out.getvalue()


def esc_json(obj) -> str:
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
            .replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))


def build_corpus(manifest):
    import re
    entries = {f["path"]: f for f in manifest["files"]}
    posts_meta = json.loads((ROOT / "substack/posts.json").read_text(encoding="utf-8"))["posts"]
    thumbs, thumb_index = [], {}
    cover_thumb = {}
    for path, f in entries.items():
        if f["kind"] != "cover":
            continue
        digest = f["sha256"]
        if digest not in thumb_index:
            thumb_index[digest] = len(thumbs)
            thumbs.append("data:image/webp;base64," + base64.b64encode(thumbnail(ROOT / path)).decode("ascii"))
        cover_thumb[Path(path).name] = thumb_index[digest]
    items = []
    for path in sorted(p for p in entries if entries[p]["kind"] == "post"):
        slug = Path(path).stem
        data = (ROOT / path).read_bytes()
        assert hashlib.sha256(data).hexdigest() == entries[path]["sha256"], path
        s = data.decode("utf-8")
        lines = s.splitlines()
        title = lines[0].lstrip("# ").strip()
        subtitle = next((x.strip("* ") for x in lines[1:5] if x.startswith("*")), "")
        m = re.search(r"^Date: (.*)$", s, re.M)
        date = m.group(1).strip() if m else ""
        m = re.search(r"^Word count: (\d+)$", s, re.M)
        words = int(m.group(1)) if m else len(s.split())
        meta = posts_meta.get(slug, {})
        cover_file = meta.get("cover_file") or ""
        cover_path = f"substack/images/{cover_file}" if cover_file else ""
        cover = entries.get(cover_path)
        items.append({
            "slug": slug,
            "title": title,
            "subtitle": subtitle,
            "date": date,
            "words": words,
            "type": meta.get("type", ""),
            "source": s,
            "thumb": cover_thumb.get(cover_file, -1) if cover else -1,
            "coverFile": cover_path,
            "textSha": entries[path]["sha256"],
            "coverSha": cover["sha256"] if cover else "",
            "textBytes": entries[path]["bytes"],
            "coverBytes": cover["bytes"] if cover else 0,
        })
    return items, thumbs


CSS_EXTRA = (
    ".controls{grid-template-columns:minmax(0,2fr) repeat(2,minmax(0,1fr))}"
    ".more{display:block;margin:22px auto 0;min-width:220px}"
    ".more[hidden]{display:none}"
    ".nocover{display:grid;place-items:center;color:#e9bc7288;font:64px Georgia,serif;background:linear-gradient(160deg,#13293f,#0b1726)}"
    ".reader .nocover{min-height:220px;border-radius:12px;margin:18px 0}"
    "@media(max-width:700px){.controls{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.controls #search{grid-column:1/-1}.card .nocover{height:100%;min-height:160px;font-size:40px}}"
)

BODY = """</style></head><body><main><header class="brand"><div class="brandmark"><div class="crest" aria-hidden="true">✧</div><div>MXTM · THE ATELIER<br><span style="color:#a3b8c9;font-weight:500">MANDATE 002 · BOOK OF BOOKS · FULL MIRROR</span></div></div><span class="pill">● OFFLINE READY</span></header><section id="library"><div class="hero"><span class="eyebrow">The continuity archive</span><h1>The Book<br>of Books</h1><p>The complete public MXTM Substack mirror restored as one working library, independent of the original publishing and AI accounts. Read, search and retrieve every preserved text locally.</p><div class="notice">Full public mirror: every mirrored post is embedded verbatim, with compact offline cover thumbnails. The full-resolution original covers stay untouched in the repository. Audio, video and other inline media remain source references; they are not included.</div><div style="margin-top:16px;display:flex;flex-wrap:wrap;gap:10px"><a class="action" style="text-decoration:none;display:inline-flex;align-items:center;gap:8px" href="https://github.com/PirateFirst/mxtm-substack-mirror/releases/download/v1.0-book-of-books/Book-of-Books-Full-Mirror-2026-12-25.zip" rel="noopener noreferrer">Download Offline Bundle (.zip · 21.5 MiB)</a><a class="action secondary" style="text-decoration:none;display:inline-flex;align-items:center;gap:8px" href="https://github.com/PirateFirst/mxtm-substack-mirror" target="_blank" rel="noopener noreferrer">View GitHub Mirror</a></div></div><div class="metrics"><div class="metric"><strong id="mPosts"></strong><small>Restored works</small></div><div class="metric"><strong id="mFiles"></strong><small>Verified source files</small></div><div class="metric"><strong id="mBytes"></strong><small>Original file bytes</small></div></div><div class="sectionHead"><h2>Explore the recovered collection</h2></div><div class="controls"><input id="search" class="control" type="search" placeholder="Search titles, slugs, dates and full text…" aria-label="Search the recovered corpus" autocomplete="off"><select id="sort" class="control" aria-label="Order articles"><option value="new">Newest first</option><option value="old">Oldest first</option><option value="long">Longest first</option><option value="title">Title A–Z</option></select><select id="year" class="control" aria-label="Filter by year"><option value="">All years</option></select></div><div id="count" class="count" aria-live="polite"></div><div id="grid" class="grid"></div><button class="action more" id="more" type="button" hidden>Load more works</button><footer class="footer"><strong>Provenance: </strong><span id="repo"></span><br><strong>Pinned commit: </strong><code id="commit"></code><br>Integrity was checked against Git's verified blob hashes and separately recorded SHA-256 hashes. The restore manifest and checksum list accompany this reader in the repository and the offline archive.<br>Nothing in this reader requires an API, account, remote image, script, or internet connection.</footer></section><article class="reader" id="reader" hidden><div class="readerHeader"><button class="action secondary" id="back">← Library</button><button class="action" id="download">Download original text</button></div><div id="article"></div><p id="status" class="statusText" aria-live="polite"></p></article></main>"""

JS = r"""<script>
'use strict';const corpus=JSON.parse(document.getElementById('corpus').textContent),items=corpus.items,thumbs=corpus.thumbs,meta=JSON.parse(document.getElementById('metadata').textContent);
const $=id=>document.getElementById(id);
const el=(tag,cls,txt)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(txt!==undefined)x.textContent=txt;return x};
const PAGE=24;let current=null,previousScroll=0,shown=PAGE,list=[],query='',timer=0;
$('repo').textContent=meta.repo;$('commit').textContent=meta.source_commit;
$('mPosts').textContent=items.length.toLocaleString();$('mFiles').textContent=meta.files.toLocaleString()+' / '+meta.files.toLocaleString();$('mBytes').textContent=(meta.bytes/1e9).toFixed(2)+' GB';
for(const i of items){i.body=i.source.includes('## Text\n')?i.source.split('## Text\n').slice(1).join('## Text\n'):i.source;i.hay=(i.title+'\n'+i.subtitle+'\n'+i.slug+'\n'+i.date+'\n'+i.source).toLocaleLowerCase();i.year=i.date.slice(0,4)}
for(const y of [...new Set(items.map(i=>i.year).filter(Boolean))].sort().reverse()){const o=el('option','',y);o.value=y;$('year').append(o)}
function snippet(item,terms){const lower=item.body.toLocaleLowerCase(),pos=lower.indexOf(terms[0]);if(pos<0)return '';return (pos>34?'…':'')+item.body.slice(Math.max(0,pos-34),pos+108).replace(/\s+/gu,' ')+(pos+108<item.body.length?'…':'')}
function coverNode(item,cls){if(item.thumb<0){const d=el('div',cls+' nocover','✧');d.setAttribute('role','img');d.setAttribute('aria-label','No cover image in the mirror for '+item.title);return d}const img=el('img',cls);img.src=thumbs[item.thumb];img.alt='Restored cover for '+item.title;img.loading='lazy';img.decoding='async';return img}
function compute(){const q=$('search').value.trim().toLocaleLowerCase(),sort=$('sort').value,year=$('year').value,terms=q.split(/\s+/u).filter(Boolean);query=q;list=items.filter(i=>(!year||i.year===year)&&terms.every(t=>i.hay.includes(t)));list.sort((a,b)=>sort==='title'?a.title.localeCompare(b.title):sort==='old'?a.date.localeCompare(b.date)||a.slug.localeCompare(b.slug):sort==='long'?b.words-a.words||a.title.localeCompare(b.title):b.date.localeCompare(a.date)||a.slug.localeCompare(b.slug))}
function card(i){const c=el('button','card');c.type='button';c.setAttribute('aria-label','Read '+i.title);const body=el('div','cardBody');body.append(el('div','date',i.date),el('h3','',i.title));if(i.subtitle)body.append(el('div','subtitle',i.subtitle));body.append(el('div','small',i.words.toLocaleString()+' words · original mirror record'));if(query){const s=snippet(i,query.split(/\s+/u).filter(Boolean));if(s)body.append(el('div','small',s))}body.append(el('div','verified',i.thumb<0?'✓ SOURCE VERIFIED · NO COVER IN MIRROR':'✓ SOURCE AND COVER VERIFIED'));c.append(coverNode(i,'cover'),body);c.addEventListener('click',()=>open(i));return c}
function paint(reset){if(reset){shown=PAGE;$('grid').replaceChildren()}const frag=document.createDocumentFragment(),start=$('grid').querySelectorAll('.card').length;for(const i of list.slice(start,shown))frag.append(card(i));$('grid').append(frag);if(!list.length&&!$('grid').querySelector('.empty'))$('grid').append(el('p','empty','No matches in the restored mirror. Try another word.'));const visible=Math.min(shown,list.length);$('count').textContent=(list.length>visible?'Showing '+visible+' of '+list.length+' matching works':'Showing '+list.length+' of '+items.length+' recovered works');$('more').hidden=visible>=list.length;$('more').textContent='Load more works ('+(list.length-visible)+' remaining)'}
function render(){compute();paint(true)}
function open(item){current=item;previousScroll=scrollY;$('library').hidden=true;$('reader').hidden=false;$('article').replaceChildren();$('status').textContent='';const a=$('article');a.append(el('h1','',item.title));if(item.subtitle)a.append(el('p','subtitle',item.subtitle));a.append(el('p','small',item.date+' · '+item.words.toLocaleString()+' words · '+item.slug));const md=el('div','meta');md.append(el('strong','',item.thumb<0?'✓ Restored source text verified · no cover image exists in the mirror':'✓ Restored source text and original cover verified'),el('div','','Text SHA-256: '+item.textSha));if(item.coverSha){md.append(el('div','','Cover SHA-256: '+item.coverSha),el('div','','Original cover file: '+item.coverFile+' ('+item.coverBytes.toLocaleString()+' bytes)'))}md.append(el('div','','Full-resolution original files are preserved separately in the repository. Any displayed cover is an offline thumbnail.'));a.append(md);if(item.thumb>=0){const img=el('img');img.src=thumbs[item.thumb];img.alt='Restored cover';a.append(img)}const prose=el('div','prose');for(const raw of item.body.split(/\n\s*\n/gu)){const s=raw.trim();if(!s)continue;const h=s.match(/^(#{1,6})\s+([^\n]+)$/u);if(h){prose.append(el('h'+Math.min(4,Math.max(2,h[1].length)),'',h[2]));continue}if(s.startsWith('![')){prose.append(el('p','source-link','[Original inline image reference preserved in Markdown; not downloaded in this reader.]'));continue}if(s.startsWith('>')){prose.append(el('blockquote','quote',s.replace(/^>\s?/gmu,'')));continue}const safeText=s.replace(/\[([^\]]+)\]\((https?:\/\/[^)]+)\)/gu,'$1 (source: $2)').replace(/\*\*([^*]+)\*\*/gu,'$1');prose.append(el('p','',safeText))}a.append(prose);window.scrollTo(0,0);$('back').focus({preventScroll:true})}
$('back').addEventListener('click',()=>{$('reader').hidden=true;$('library').hidden=false;current=null;window.scrollTo({top:previousScroll,behavior:'instant'});$('search').focus({preventScroll:true})});
$('download').addEventListener('click',()=>{if(!current)return;const blob=new Blob([current.source],{type:'text/markdown;charset=utf-8'});const u=URL.createObjectURL(blob),a=el('a');a.href=u;a.download=current.slug+'.md';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1000);$('status').textContent='Original Markdown download started.'});
$('search').addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(render,140)});$('sort').addEventListener('change',render);$('year').addEventListener('change',render);
$('more').addEventListener('click',()=>{shown+=PAGE;paint(false)});
render();
</script></body></html>"""


def specimen_css() -> str:
    src = Path("/workspace/ascertain-2026-12-25/build-reader.py").read_text(encoding="utf-8")
    a = src.find("<style>")
    b = src.find("</style>", a)
    if a < 0 or b < 0:
        raise SystemExit("specimen stylesheet not found")
    return src[a:b]


def build_html(manifest, items, thumbs):
    css = specimen_css()
    head = ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data: blob:; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; connect-src \'none\'; font-src \'none\'; object-src \'none\'; form-action \'none\'; base-uri \'none\'">'
            '<meta name="color-scheme" content="dark light"><title>Book of Books | Full mirror</title>')
    meta = {k: manifest[k] for k in ("repo", "source_commit", "checked_utc")}
    meta["files"] = manifest["totals"]["files"]
    meta["bytes"] = manifest["totals"]["bytes"]
    meta["posts"] = len(items)
    meta["thumbnails"] = len(thumbs)
    page = (head + css + CSS_EXTRA + BODY
            + '<script id="corpus" type="application/json">' + esc_json({"thumbs": thumbs, "items": items}) + "</script>"
            + '<script id="metadata" type="application/json">' + esc_json(meta) + "</script>"
            + JS)
    out = ROOT / "docs" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding="utf-8")
    (ROOT / "docs" / ".nojekyll").write_text("", encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source-commit", default=DEFAULT_SOURCE)
    ap.add_argument("--manifest-only", action="store_true")
    args = ap.parse_args()
    commit = git("rev-parse", args.source_commit).strip()
    manifest = build_manifest(commit)
    bad = [f["path"] for f in manifest["files"] if not f["git_verified"]]
    if bad:
        print("Git verification failed:", *bad[:20], sep="\n", file=sys.stderr)
        raise SystemExit(1)
    (ROOT / "RESTORE-MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_sums(manifest)
    t = manifest["totals"]
    print(f"manifest: {t['files']} files, {t['bytes']} bytes, git verified {t['git_verified']}/{t['files']}")
    for k, v in t["by_kind"].items():
        print(f"  {k}: {v['files']} files, {v['bytes']} bytes")
    if args.manifest_only:
        return
    items, thumbs = build_corpus(manifest)
    out = build_html(manifest, items, thumbs)
    print(f"reader: {len(items)} posts, {len(thumbs)} unique thumbnails, {sum(1 for i in items if i['thumb'] < 0)} posts without cover, HTML bytes {out.stat().st_size}")


if __name__ == "__main__":
    main()
