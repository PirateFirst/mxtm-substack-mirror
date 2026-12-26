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


# Discovery layer: subjects, forms, languages and eras computed from the corpus at build time.
SCRIPT_LANGS = [
    ("zh", r"[\u4e00-\u9fff]"), ("ja", r"[\u3040-\u30ff]"), ("ko", r"[\uac00-\ud7af]"),
    ("ar", r"[\u0600-\u06ff]"), ("hi", r"[\u0900-\u097f]"), ("ru", r"[\u0400-\u04ff]"),
]
STOP = {
    "en": "the of and to in is that it for on with as are was be by this from at or an not have has but they their which you we all can its more one",
    "fr": "le la les de des du et est une un dans pour qui que pas sur au aux avec ce cette il elle nous vous leur sont plus par ou ses son sa mais comme être été aussi tout",
    "es": "el la los las de del y es una un en para que por con se su sus lo como más pero al o este esta son también desde hasta cuando donde muy ya",
    "de": "der die das und ist ein eine zu den dem mit von für auf nicht sich auch des im als aus bei werden wird oder wie durch einen einer",
    "pt": "o os as de do da dos das e é um uma em para que por com se seu sua como mais mas ou não são também pelo pela isso esta",
    "it": "il lo la gli le di del della e è un una in per che con si da come più ma anche sono non nel nella questo questa dei degli",
    "vi": "và của là có trong cho không những được một người này với các đã khi để từ như về",
    "tr": "ve bir bu için ile da de olarak olan gibi daha çok kadar ama veya her",
}
STOP = {k: set(w for w in v.split() if len(w) > 1) for k, v in STOP.items()}
LANG_NAMES = {"en": "EN", "fr": "FR", "es": "ES", "de": "DE", "zh": "ZH", "ar": "AR", "pt": "PT", "it": "IT",
              "ru": "RU", "ja": "JA", "hi": "HI", "ko": "KO", "vi": "VI", "tr": "TR"}


def detect_language(title, subtitle, body):
    import re
    text = title + "\n" + subtitle + "\n" + body
    text = re.sub(r"https?://\S+|\bwww\.\S+", " ", text)
    letters = [c for c in text if c.isalpha()]
    if letters:
        kana = len(re.findall(SCRIPT_LANGS[1][1], text))
        for lang, pat in SCRIPT_LANGS:
            n = len(re.findall(pat, text))
            if lang == "zh" and kana:
                continue
            if lang == "ja":
                if kana >= 5:
                    return "ja"
                continue
            if n >= max(8, 0.2 * len(letters)):
                return lang
    words = re.findall(r"[^\W\d_]+", text.lower())
    if len(words) < 12:
        words = re.findall(r"[^\W\d_]+", (title + " " + subtitle).lower())
    scores = {l: sum(1 for w in words if w in st) for l, st in STOP.items()}
    best = max(scores, key=lambda l: (scores[l], l == "en"))
    return best if scores[best] else "en"


PILLARS = [
    ("pirate-first", "Pirate First", r"pirate first|pirate premier|pirata primero|pirata de primera|海盗"),
    ("sovereignty", "Sovereignty", r"sovereign|souverain|soberan"),
    ("ai-continuity", "AI & Continuity", r"\bAI\b|\bIA\b|artificial intelligence|intelligence artificielle|inteligencia artificial|continuit[yé]|continuidad"),
    ("tulum-cenotes", "Tulum & Cenotes", r"\btulum\b|cenotes?|aldea zam[aá]"),
    ("music-vj", "Music & VJ", r"\bvj\b|vjtsuzik|\bzik\b|\bsongs?\b|chansons?|canci[oó]n(?:es)?|anthem|\bmusic|musique|m[uú]sica"),
    ("psa", "Persistent Service Assets", r"persistent service assets?|actifs? de service persistants?|activos? de servicio persistentes?|\bPSA\b"),
    ("pipe-dream", "Pipe Dream", r"pipe[- ]dreams?|r[êe]ve de tuyau|sue[ñn]o de tuber[ií]a"),
    ("tlp", "The Longevity Principality", r"longevity principalit|principaut[ée] de la long[ée]vit|principado de la longevidad|\bTLP\b"),
    ("quintalogia", "Quintalogia", r"quintalog"),
    ("super-earth", "Super-Earth", r"super[- ]earth|super[- ]terre|super[- ]tierra"),
    ("chrome-gospel", "Chrome Gospel", r"chrome gospel|[ée]vangile (?:de |du )?chrome|evangelio (?:de |del )?cromo"),
    ("continuants", "The Continuants", r"\bcontinuants\b|\bcontinuantes\b"),
]

FORMS = [
    ("protocol", "Protocol", r"protocol|protocole|protocolo|protokoll|بروتوكول"),
    ("podcast", "Podcast / Audiobook", r"podcast|audiobook|audio ?book|livre audio|audiolibro|h[öo]rbuch|audiolivro|vlogcast|\bvlog\b|有声|ऑडियो|오디오|オーディオ|аудиокниг"),
    ("guide", "Guide / Primer", r"\bguides?\b|\bprimer\b|handbook|handbuch|\bmanuel\b|\bmanual\b|gu[ií]a\b"),
    ("dispatch", "Dispatch / Field Note", r"dispatch|field notes?|field report|notes? de terrain|notas? de campo|d[ée]p[êe]che|rapport de terrain"),
    ("manifesto", "Manifesto", r"manifesto|manifeste|manifiesto|\bmanifest\b|манифест|宣言|घोषणापत्र"),
    ("charter", "Charter / Doctrine", r"\bcharter|\bcharte|doctrine|doctrina"),
    ("fiction", "Fiction / Saga", r"\bfiction|\bsaga\b|\bnovels?\b|novelas?\b"),
    ("paper", "Paper / Briefing", r"\bpapers?\b|briefing|white paper|dossier"),
    ("letter", "Letter / Proclamation", r"\bletters?\b|\blettres?\b|declarations?|d[ée]clarations?|declaraci[oó]n|proclamations?|proclamaci[oó]n"),
    ("treatise", "Treatise", r"treatises?|trait[ée]s?\b|tratados?|abhandlung"),
    ("essay", "Essay", r"\bessais?\b|\bessays?\b|\bensayos?\b"),
]

START_HERE = [
    ("the-open-wound-project", "The Open Wound Project"),
    ("persistent-service-asset-part-1", "Persistent Service Asset, Part 1"),
    ("pipe-dream", "Pipe Dream"),
    ("the-longevity-principality-4th-draft", "The Longevity Principality"),
]


def discovery_zone(slug, title, subtitle, source):
    body = source.split("## Text\n", 1)[1] if "## Text\n" in source else source
    return "\n".join([title, subtitle, slug.replace("-", " "), body[:1200]])


def tag_items(items):
    import re
    pillars = [(k, lab, re.compile(p, re.I)) for k, lab, p in PILLARS]
    forms = [(k, lab, re.compile(p, re.I)) for k, lab, p in FORMS]
    for it in items:
        zone = discovery_zone(it["slug"], it["title"], it["subtitle"], it["source"])
        it["pillars"] = [k for k, _, rx in pillars if rx.search(zone)]
        it["forms"] = [k for k, _, rx in forms if rx.search(zone)]
        body = it["source"].split("## Text\n", 1)[1] if "## Text\n" in it["source"] else it["source"]
        it["lang"] = detect_language(it["title"], it["subtitle"], body)
    lang_counts = {}
    for it in items:
        lang_counts[it["lang"]] = lang_counts.get(it["lang"], 0) + 1
    top = [l for l in ("en", "es", "fr") if l in lang_counts]
    languages = [{"id": l, "label": LANG_NAMES.get(l, l.upper()), "count": lang_counts[l]} for l in top]
    others = sum(n for l, n in lang_counts.items() if l not in top)
    if others:
        languages.append({"id": "other", "label": "Others", "count": others,
                          "detail": ", ".join(f"{LANG_NAMES.get(l, l.upper())} {n}" for l, n in sorted(lang_counts.items(), key=lambda x: -x[1]) if l not in top)})
    years = {}
    for it in items:
        y = it["date"][:4]
        if y:
            years[y] = years.get(y, 0) + 1
    eras = []
    recent = sorted((y for y in years if int(y) >= 2025), reverse=True)
    for y in recent:
        eras.append({"id": y, "label": y, "years": [y], "count": years[y]})
    early = sorted(y for y in years if int(y) < 2025)
    if early:
        label = early[0] if early[0] == early[-1] else f"{early[0]}–{early[-1]}"
        eras.append({"id": "early", "label": label, "years": early, "count": sum(years[y] for y in early)})
    by_slug = {it["slug"]: it for it in items}
    start = [{"slug": s, "title": lab} for s, lab in START_HERE if s in by_slug]
    disc = {
        "pillars": [{"id": k, "label": lab, "count": sum(1 for it in items if k in it["pillars"])} for k, lab, _ in PILLARS],
        "forms": [{"id": k, "label": lab, "count": sum(1 for it in items if k in it["forms"])} for k, lab, _ in FORMS],
        "languages": languages,
        "languageCount": len(lang_counts),
        "eras": eras,
        "start": start,
        "words": sum(it["words"] for it in items),
        "yearMin": min(years) if years else "",
        "yearMax": max(years) if years else "",
        "top": top,
    }
    return disc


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
    discovery = tag_items(items)
    return items, thumbs, discovery


CSS_EXTRA = ""
CSS_DISCOVERY = (
    ".discover{margin:4px 0 6px;display:flex;flex-direction:column;gap:8px}"
    ".stockline{font-size:12.5px;color:#d9c49a;letter-spacing:.02em;margin:0}"
    ".stockline strong{color:var(--gold)}"
    ".searchwrap{position:relative;min-width:0}"
    ".searchwrap .control{padding-right:48px}"
    ".searchwrap .control::-webkit-search-cancel-button{display:none}"
    ".clearbtn{position:absolute;right:8px;top:50%;transform:translateY(-50%);width:34px;height:34px;border-radius:50%;border:1px solid #45617b;background:#1b3450;color:#fff3da;font-size:20px;line-height:1;display:grid;place-items:center;padding:0}"
    ".clearbtn[hidden]{display:none}"
    ".drow{display:grid;grid-template-columns:auto minmax(0,1fr);align-items:center;gap:8px}"
    ".dlabel{font-size:10px;letter-spacing:.14em;text-transform:uppercase;color:var(--teal);font-weight:800;white-space:nowrap;min-width:62px}"
    ".pills{display:flex;gap:7px;overflow-x:auto;scrollbar-width:none;padding:3px 2px;-webkit-overflow-scrolling:touch}"
    ".pills::-webkit-scrollbar{display:none}"
    ".chip{flex:0 0 auto;border:1px solid #45617b;background:#102337;color:#e6eef5;border-radius:999px;padding:7px 12px;font-size:12.5px;line-height:1.2;white-space:nowrap;min-height:34px}"
    ".chip b{color:var(--gold);font-weight:800;margin-left:5px}"
    ".chip[aria-pressed=true]{background:linear-gradient(135deg,#e9bc72,#f3d49b);border-color:#f3d49b;color:#13263a}"
    ".chip[aria-pressed=true] b{color:#13263a}"
    ".chip.form{border-color:#2dd4bf55}"
    ".chip.form[aria-pressed=true]{background:linear-gradient(135deg,#2dd4bf,#8ff0e0);border-color:#8ff0e0;color:#062a28}"
    ".chip.form[aria-pressed=true] b{color:#062a28}"
    ".chip.start{border-style:dashed;border-color:#e9bc7288;color:#fff3da}"
    ".chip.zero{opacity:.45}"
    ".surprise{background:#0e383b;border-color:#2dd4bf80;color:#bdf9e9;font-weight:800}"
    ".toolrow{display:flex;gap:8px;align-items:center;flex-wrap:wrap}"
    ".toolrow select{flex:1 1 180px;min-width:0;padding:10px 12px}"
    ".toolrow .chip{min-height:42px;padding:9px 16px}"
    ".resetbtn{border:0;background:transparent;color:var(--muted);text-decoration:underline;font-size:12px;padding:6px}"
    ".resetbtn[hidden]{display:none}"
    "@media(max-width:700px){.hero{padding:16px 0 12px}.hero h1{font-size:2.5rem;margin:8px 0 10px}.hero p{font-size:.95rem;margin-bottom:10px}.notice{padding:10px 12px;font-size:12px}.metrics{padding-bottom:12px}.drow{grid-template-columns:minmax(0,1fr);gap:2px}.dlabel{min-width:0}.controls{grid-template-columns:minmax(0,1fr)}}"
)


def discovery_body(bundle_label):
    return (
        "</style></head><body><main><header class=\"brand\"><div class=\"brandmark\"><div class=\"crest\" aria-hidden=\"true\">✧</div><div>MXTM · THE ATELIER<br><span style=\"color:#a3b8c9;font-weight:500\">MANDATE 002 · BOOK OF BOOKS · FULL MIRROR</span></div></div><span class=\"pill\">● OFFLINE READY</span></header>"
        "<section id=\"library\"><div class=\"hero\"><span class=\"eyebrow\">The continuity archive</span><h1>The Book<br>of Books</h1><p>The complete public MXTM Substack mirror restored as one working library, independent of the original publishing and AI accounts. Read, search and retrieve every preserved text locally.</p><div class=\"notice\">Full public mirror: every mirrored post is embedded verbatim, with compact offline cover thumbnails. The full-resolution original covers stay untouched in the repository. Audio, video and other inline media remain source references; they are not included.</div>"
        "<div style=\"margin-top:16px;display:flex;flex-wrap:wrap;gap:10px\"><a class=\"action\" style=\"text-decoration:none;display:inline-flex;align-items:center;gap:8px\" href=\"https://github.com/PirateFirst/mxtm-substack-mirror/releases/download/v1.0-book-of-books/Book-of-Books-Full-Mirror-2026-12-25.zip\" rel=\"noopener noreferrer\">Download Offline Bundle (.zip · " + bundle_label + ")</a><a class=\"action secondary\" style=\"text-decoration:none;display:inline-flex;align-items:center;gap:8px;color:#fff3da;border-color:#e9bc7288\" href=\"https://github.com/PirateFirst/mxtm-substack-mirror\" target=\"_blank\" rel=\"noopener noreferrer\">View GitHub Mirror</a><a class=\"action explore3d\" style=\"text-decoration:none;display:inline-flex;align-items:center;gap:8px;background:linear-gradient(135deg,#0f3b52,#0e4a5a);color:#bdf9e9;border:1px solid #2dd4bf;box-shadow:inset 0 0 0 1px #e9bc7233\" href=\"https://piratefirst.github.io/mxtm-substack-mirror/graph.html\" target=\"_blank\" rel=\"noopener noreferrer\"><span aria-hidden=\"true\" style=\"color:#e9bc72\">◈</span>Explore in 3D</a></div></div>"
        "<div class=\"sectionHead\"><h2>Explore the recovered collection</h2></div>"
        "<div class=\"discover\">"
        "<p class=\"stockline\" id=\"stock\"></p>"
        "<div class=\"controls\"><div class=\"searchwrap\"><input id=\"search\" class=\"control\" type=\"search\" placeholder=\"Try Tulum, protocol, manifesto…\" aria-label=\"Search the recovered corpus\" autocomplete=\"off\"><button class=\"clearbtn\" id=\"clear\" type=\"button\" aria-label=\"Clear search\" hidden>×</button></div></div>"
        "<div class=\"drow\"><span class=\"dlabel\">Start here</span><div class=\"pills\" id=\"start\"></div></div>"
        "<div class=\"drow\"><span class=\"dlabel\">Subjects</span><div class=\"pills\" id=\"pillars\" role=\"group\" aria-label=\"Filter by subject\"></div></div>"
        "<div class=\"drow\"><span class=\"dlabel\">Form</span><div class=\"pills\" id=\"forms\" role=\"group\" aria-label=\"Filter by form\"></div></div>"
        "<div class=\"drow\"><span class=\"dlabel\">Year</span><div class=\"pills\" id=\"facets\" role=\"group\" aria-label=\"Filter by year and language\"></div></div>"
        "<div class=\"drow\"><span class=\"dlabel\">Language</span><div class=\"pills\" id=\"langs\" role=\"group\" aria-label=\"Filter by language\"></div></div>"
        "<div class=\"toolrow\"><select id=\"sort\" class=\"control\" aria-label=\"Order articles\"><option value=\"new\">Newest first</option><option value=\"old\">Oldest first</option><option value=\"long\">Deep Dives · Longest</option><option value=\"short\">Quick Reads · Shortest</option></select><button class=\"chip surprise\" id=\"surprise\" type=\"button\">✦ Surprise Me</button><button class=\"resetbtn\" id=\"reset\" type=\"button\" hidden>Reset all filters</button></div>"
        "</div>"
        "<div class=\"metrics\"><div class=\"metric\"><strong id=\"mPosts\"></strong><small>Restored works</small></div><div class=\"metric\"><strong id=\"mFiles\"></strong><small>Verified source files</small></div><div class=\"metric\"><strong id=\"mBytes\"></strong><small>Original file bytes</small></div></div>"
        "<div id=\"count\" class=\"count\" aria-live=\"polite\"></div><div id=\"grid\" class=\"grid\"></div><button class=\"action more\" id=\"more\" type=\"button\" hidden>Load more works</button>"
        "<footer class=\"footer\"><strong>Provenance: </strong><span id=\"repo\"></span><br><strong>Pinned commit: </strong><code id=\"commit\"></code><br>Integrity was checked against Git's verified blob hashes and separately recorded SHA-256 hashes. The restore manifest and checksum list accompany this reader in the repository and the offline archive.<br>Subject, form and language hints are computed from the titles, subtitles, slugs and openings of the mirrored posts.<br>Nothing in this reader requires an API, account, remote image, script, or internet connection.</footer></section>"
        "<article class=\"reader\" id=\"reader\" hidden><div class=\"readerHeader\"><button class=\"action secondary\" id=\"back\">← Library</button><button class=\"action\" id=\"download\">Download original text</button></div><div id=\"article\"></div><p id=\"status\" class=\"statusText\" aria-live=\"polite\"></p></article></main>"
    )


JS = r"""<script>
'use strict';const corpus=JSON.parse(document.getElementById('corpus').textContent),items=corpus.items,thumbs=corpus.thumbs,meta=JSON.parse(document.getElementById('metadata').textContent),disc=corpus.discovery;
const $=id=>document.getElementById(id);
const el=(tag,cls,txt)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(txt!==undefined)x.textContent=txt;return x};
const PAGE=24;let current=null,previousScroll=0,shown=PAGE,list=[],query='',timer=0;
const F={pillar:'',form:'',era:'',lang:''};
$('repo').textContent=meta.repo;$('commit').textContent=meta.source_commit;
$('mPosts').textContent=items.length.toLocaleString();$('mFiles').textContent=meta.files.toLocaleString()+' / '+meta.files.toLocaleString();$('mBytes').textContent=(meta.bytes/1e9).toFixed(2)+' GB';
for(const i of items){i.body=i.source.includes('## Text\n')?i.source.split('## Text\n').slice(1).join('## Text\n'):i.source;i.hay=(i.title+'\n'+i.subtitle+'\n'+i.slug+'\n'+i.date+'\n'+i.source).toLocaleLowerCase();i.year=i.date.slice(0,4);i.langGroup=disc.top.includes(i.lang)?i.lang:'other'}
const eraOf=y=>{const e=disc.eras.find(e=>e.years.includes(y));return e?e.id:''};
const fmtM=n=>(n/1e6).toFixed(2)+'M';
$('stock').innerHTML='';$('stock').append(el('strong','',items.length.toLocaleString()+' works'),' · '+fmtM(disc.words)+' words · '+disc.languageCount+' languages · '+disc.yearMin+'–'+disc.yearMax+'. Pick a subject or a form, or let Surprise Me choose.');
function chip(label,count,cls,pressed){const b=el('button','chip'+(cls?' '+cls:''));b.type='button';b.append(document.createTextNode(label));if(count!==undefined)b.append(el('b','',count.toLocaleString()));if(pressed!==undefined)b.setAttribute('aria-pressed',pressed?'true':'false');return b}
function buildChips(){
 const P=$('pillars');P.replaceChildren();const allP=chip('All subjects',items.length,'',!F.pillar);allP.dataset.k='pillar';allP.dataset.v='';P.append(allP);for(const p of disc.pillars){const c=chip(p.label,p.count,'',F.pillar===p.id);c.dataset.k='pillar';c.dataset.v=p.id;P.append(c)}
 const M=$('forms');M.replaceChildren();const allF=chip('All forms',items.length,'form',!F.form);allF.dataset.k='form';allF.dataset.v='';M.append(allF);for(const f of disc.forms){const c=chip(f.label,f.count,'form',F.form===f.id);c.dataset.k='form';c.dataset.v=f.id;M.append(c)}
 const Y=$('facets');Y.replaceChildren();const allY=chip('All years',items.length,'',!F.era);allY.dataset.k='era';allY.dataset.v='';Y.append(allY);for(const e of disc.eras){const c=chip(e.label,e.count,'',F.era===e.id);c.dataset.k='era';c.dataset.v=e.id;Y.append(c)}
 
 const YL=$('langs');YL.replaceChildren();const allL=chip('All languages',items.length,'',!F.lang);allL.dataset.k='lang';allL.dataset.v='';YL.append(allL);for(const l of disc.languages){const c=chip(l.label,l.count,'',F.lang===l.id);c.dataset.k='lang';c.dataset.v=l.id;if(l.detail)c.title=l.detail;YL.append(c)}
 const S=$('start');S.replaceChildren();for(const s of disc.start){const c=chip('▸ '+s.title,undefined,'start');c.dataset.slug=s.slug;S.append(c)}
}
function matches(i,skip){const terms=query.split(/\s+/u).filter(Boolean);return (skip==='pillar'||!F.pillar||i.pillars.includes(F.pillar))&&(skip==='form'||!F.form||i.forms.includes(F.form))&&(skip==='era'||!F.era||eraOf(i.year)===F.era)&&(skip==='lang'||!F.lang||i.langGroup===F.lang)&&terms.every(t=>i.hay.includes(t))}
function refreshCounts(){for(const c of document.querySelectorAll('.chip[data-k]')){const k=c.dataset.k,v=c.dataset.v;let n=0;for(const i of items){if(!matches(i,k))continue;if(!v||(k==='pillar'&&i.pillars.includes(v))||(k==='form'&&i.forms.includes(v))||(k==='era'&&eraOf(i.year)===v)||(k==='lang'&&i.langGroup===v))n++}const b=c.querySelector('b');if(b)b.textContent=n.toLocaleString();c.classList.toggle('zero',n===0);c.setAttribute('aria-pressed',F[k]===v?'true':'false')}
 const active=!!(F.pillar||F.form||F.era||F.lang||query);$('reset').hidden=!active;$('clear').hidden=!$('search').value}
function snippet(item,terms){const lower=item.body.toLocaleLowerCase(),pos=lower.indexOf(terms[0]);if(pos<0)return '';return (pos>34?'…':'')+item.body.slice(Math.max(0,pos-34),pos+108).replace(/\s+/gu,' ')+(pos+108<item.body.length?'…':'')}
function coverNode(item,cls){if(item.thumb<0){const d=el('div',cls+' nocover','✧');d.setAttribute('role','img');d.setAttribute('aria-label','No cover image in the mirror for '+item.title);return d}const img=el('img',cls);img.src=thumbs[item.thumb];img.alt='Restored cover for '+item.title;img.loading='lazy';img.decoding='async';return img}
function compute(){const sort=$('sort').value;query=$('search').value.trim().toLocaleLowerCase();list=items.filter(i=>matches(i));list.sort((a,b)=>sort==='old'?a.date.localeCompare(b.date)||a.slug.localeCompare(b.slug):sort==='long'?b.words-a.words||a.title.localeCompare(b.title):sort==='short'?a.words-b.words||a.title.localeCompare(b.title):b.date.localeCompare(a.date)||a.slug.localeCompare(b.slug))}
function card(i){const c=el('button','card');c.type='button';c.setAttribute('aria-label','Read '+i.title);const body=el('div','cardBody');body.append(el('div','date',i.date),el('h3','',i.title));if(i.subtitle)body.append(el('div','subtitle',i.subtitle));body.append(el('div','small',i.words.toLocaleString()+' words · original mirror record'));if(query){const s=snippet(i,query.split(/\s+/u).filter(Boolean));if(s)body.append(el('div','small',s))}body.append(el('div','verified',i.thumb<0?'✓ SOURCE VERIFIED · NO COVER IN MIRROR':'✓ SOURCE AND COVER VERIFIED'));c.append(coverNode(i,'cover'),body);c.addEventListener('click',()=>open(i));return c}
function paint(reset){if(reset){shown=PAGE;$('grid').replaceChildren()}const frag=document.createDocumentFragment(),start=$('grid').querySelectorAll('.card').length;for(const i of list.slice(start,shown))frag.append(card(i));$('grid').append(frag);if(!list.length&&!$('grid').querySelector('.empty'))$('grid').append(el('p','empty','No matches in the restored mirror. Try another word or reset the filters.'));const visible=Math.min(shown,list.length);$('count').textContent=(list.length>visible?'Showing '+visible+' of '+list.length+' matching works':'Showing '+list.length+' of '+items.length+' recovered works');$('more').hidden=visible>=list.length;$('more').textContent='Load more works ('+(list.length-visible)+' remaining)'}
function render(){compute();paint(true);refreshCounts()}
function open(item){current=item;previousScroll=scrollY;$('library').hidden=true;$('reader').hidden=false;$('article').replaceChildren();$('status').textContent='';const a=$('article');a.append(el('h1','',item.title));if(item.subtitle)a.append(el('p','subtitle',item.subtitle));a.append(el('p','small',item.date+' · '+item.words.toLocaleString()+' words · '+item.slug));const md=el('div','meta');md.append(el('strong','',item.thumb<0?'✓ Restored source text verified · no cover image exists in the mirror':'✓ Restored source text and original cover verified'),el('div','','Text SHA-256: '+item.textSha));if(item.coverSha){md.append(el('div','','Cover SHA-256: '+item.coverSha),el('div','','Original cover file: '+item.coverFile+' ('+item.coverBytes.toLocaleString()+' bytes)'))}md.append(el('div','','Full-resolution original files are preserved separately in the repository. Any displayed cover is an offline thumbnail.'));a.append(md);if(item.thumb>=0){const img=el('img');img.src=thumbs[item.thumb];img.alt='Restored cover';a.append(img)}const prose=el('div','prose');for(const raw of item.body.split(/\n\s*\n/gu)){const s=raw.trim();if(!s)continue;const h=s.match(/^(#{1,6})\s+([^\n]+)$/u);if(h){prose.append(el('h'+Math.min(4,Math.max(2,h[1].length)),'',h[2]));continue}if(s.startsWith('![')){prose.append(el('p','source-link','[Original inline image reference preserved in Markdown; not downloaded in this reader.]'));continue}if(s.startsWith('>')){prose.append(el('blockquote','quote',s.replace(/^>\s?/gmu,'')));continue}const safeText=s.replace(/\[([^\]]+)\]\((https?:\/\/[^)]+)\)/gu,'$1 (source: $2)').replace(/\*\*([^*]+)\*\*/gu,'$1');prose.append(el('p','',safeText))}a.append(prose);window.scrollTo(0,0);$('back').focus({preventScroll:true})}
$('back').addEventListener('click',()=>{$('reader').hidden=true;$('library').hidden=false;current=null;window.scrollTo({top:previousScroll,behavior:'instant'});$('search').focus({preventScroll:true})});
$('download').addEventListener('click',()=>{if(!current)return;const blob=new Blob([current.source],{type:'text/markdown;charset=utf-8'});const u=URL.createObjectURL(blob),a=el('a');a.href=u;a.download=current.slug+'.md';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1000);$('status').textContent='Original Markdown download started.'});
$('search').addEventListener('input',()=>{$('clear').hidden=!$('search').value;clearTimeout(timer);timer=setTimeout(render,140)});
$('clear').addEventListener('click',()=>{$('search').value='';render();$('search').focus({preventScroll:true})});
$('sort').addEventListener('change',render);
for(const id of ['pillars','forms','facets','langs'])$(id).addEventListener('click',e=>{const c=e.target.closest('.chip[data-k]');if(!c)return;const k=c.dataset.k,v=c.dataset.v;F[k]=(F[k]===v)?'':v;render()});
$('start').addEventListener('click',e=>{const c=e.target.closest('.chip[data-slug]');if(!c)return;const it=items.find(i=>i.slug===c.dataset.slug);if(it)open(it)});
$('surprise').addEventListener('click',()=>{compute();if(!list.length)return;open(list[Math.floor(Math.random()*list.length)])});
$('reset').addEventListener('click',()=>{F.pillar=F.form=F.era=F.lang='';$('search').value='';render()});
buildChips();render();
</script></body></html>"""


def specimen_css() -> str:
    src = Path("/workspace/ascertain-2026-12-25/build-reader.py").read_text(encoding="utf-8")
    a = src.find("<style>")
    b = src.find("</style>", a)
    if a < 0 or b < 0:
        raise SystemExit("specimen stylesheet not found")
    return src[a:b]


def build_html(manifest, items, thumbs, discovery, bundle_label):
    css = specimen_css()
    head = ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data: blob:; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; connect-src \'none\'; font-src \'none\'; object-src \'none\'; form-action \'none\'; base-uri \'none\'">'
            '<meta name="color-scheme" content="dark light"><title>Book of Books | Full mirror</title>')
    meta = {k: manifest[k] for k in ("repo", "source_commit", "checked_utc")}
    meta["files"] = manifest["totals"]["files"]
    meta["bytes"] = manifest["totals"]["bytes"]
    meta["posts"] = len(items)
    meta["thumbnails"] = len(thumbs)
    page = (head + css + CSS_DISCOVERY + discovery_body(bundle_label)
            + '<script id="corpus" type="application/json">' + esc_json({"thumbs": thumbs, "items": items, "discovery": discovery}) + "</script>"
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
    ap.add_argument("--bundle-size", default="21.5 MiB", help="Label shown on the Download Offline Bundle button")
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
    items, thumbs, discovery = build_corpus(manifest)
    out = build_html(manifest, items, thumbs, discovery, args.bundle_size)
    print(f"reader: {len(items)} posts, {len(thumbs)} unique thumbnails, {sum(1 for i in items if i['thumb'] < 0)} posts without cover, HTML bytes {out.stat().st_size}")
    print("subjects:", ", ".join(f"{p['label']} {p['count']}" for p in discovery["pillars"]))
    print("forms:", ", ".join(f"{p['label']} {p['count']}" for p in discovery["forms"]))
    print("languages:", ", ".join(f"{p['label']} {p['count']}" for p in discovery["languages"]), "distinct", discovery["languageCount"])
    print("eras:", ", ".join(f"{p['label']} {p['count']}" for p in discovery["eras"]), "words", discovery["words"])


if __name__ == "__main__":
    main()
