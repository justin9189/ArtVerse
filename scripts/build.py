#!/usr/bin/env python3
"""Build Justin's ArtVerse into _site/ for GitHub Pages.

Reads:
  site.json                 site name, tagline, bio, links, accent colour, featured works
  art/<Collection>/         every folder is one collection
  art/<Collection>/_info.json
                            optional: display name, description, cover, order,
                            sequence (display order of files) and per-work titles
  art/                      images placed directly here are "uncategorized"
  studio.html               the password-protected Studio page
  studio-key.json           the Studio's encrypted access key (created by the Studio)

Writes _site/ with index.html, studio/, web-sized images in _site/img/ and og.jpg,
the picture shown when someone shares a link to the site.
"""
import colorsys
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

try:  # lets iPhone/iPad .heic photos work too
    from pillow_heif import register_heif_opener
    register_heif_opener()
except Exception:
    pass

Image.MAX_IMAGE_PIXELS = 400_000_000  # big Procreate canvases are fine

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "art"
OUT = ROOT / "_site"
IMG = OUT / "img"
PICTURE = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".tif", ".tiff"}
GIF = {".gif"}
VIDEO = {".mp4", ".webm"}
SUPPORTED = PICTURE | GIF | VIDEO
FULL_SIZE = 2400   # longest edge of the image shown in the viewer
THUMB_SIZE = 1000  # longest edge of the image shown in the grid
PREFIX = re.compile(r"^(\d+)[\s._-]+")
CAMERA = re.compile(r"^(img|image|dsc|photo|screenshot|untitled|artwork|procreate|untitled artwork)?[\s_-]*\d*$", re.I)

warnings = []


def warn(msg):
    warnings.append(msg)
    print("WARNING:", msg)


def h8(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]


def split_prefix(name):
    """'03 Moonlit Fox' -> ('Moonlit Fox', 3)."""
    m = PREFIX.match(name)
    num = int(m.group(1)) if m else None
    return PREFIX.sub("", name).strip(), num


def load_json(path):
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception as e:
        warn(f"{path.relative_to(ROOT)} is not valid JSON and was ignored ({e})")
        return {}


def added_date(path):
    """Date the file was first committed, falling back to its modified time."""
    try:
        out = subprocess.run(
            ["git", "log", "--diff-filter=A", "--follow", "--format=%cI", "--", str(path.relative_to(ROOT))],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        ).stdout.split()
        if out:
            return out[-1]
    except Exception:
        pass
    return datetime.datetime.fromtimestamp(path.stat().st_mtime, datetime.timezone.utc).isoformat()


def title_from(stem):
    base, num = split_prefix(stem)
    base = re.sub(r"[_-]+", " ", base).strip()
    if not base or CAMERA.match(base):
        base = "Untitled"
    return base, num


def save_webp(im, size, dest, quality):
    copy = im.copy()
    copy.thumbnail((size, size), Image.LANCZOS)
    copy.save(dest, "WEBP", quality=quality, method=5)
    return copy.size


def palette_of(im, n=3):
    """Up to n vivid colours that stand for the picture, strongest first, as '#rrggbb'.
    An empty list means the piece is graphite / black-and-white."""
    try:
        sm = im.convert("RGB")
        sm.thumbnail((220, 220), Image.BOX)
        hsv = sm.convert("HSV").tobytes()
        rgb = sm.tobytes()
        total = len(hsv) // 3
        bins = [0.0] * 36
        acc = [[0.0, 0.0, 0.0, 0.0] for _ in range(36)]
        coloured = 0
        for i in range(0, len(hsv), 3):
            h, s, v = hsv[i], hsv[i + 1], hsv[i + 2]
            if s < 22 or v < 90:
                continue
            coloured += 1
            wgt = (s / 255) ** 1.3
            k = h * 36 // 256
            bins[k] += wgt
            a = acc[k]
            a[0] += wgt; a[1] += rgb[i] * wgt; a[2] += rgb[i + 1] * wgt; a[3] += rgb[i + 2] * wgt
        if coloured / max(total, 1) < .012:
            return []
        smooth = [bins[k - 1] * .5 + bins[k] + bins[(k + 1) % 36] * .5 for k in range(36)]
        out, used = [], []
        top = max(smooth)
        for k in sorted(range(36), key=lambda k: -smooth[k]):
            if len(out) >= n or smooth[k] < top * .18:
                break
            if any(min(abs(k - u), 36 - abs(k - u)) < 4 for u in used):
                continue
            ws = [acc[(k + d) % 36] for d in (-1, 0, 1)]
            w = sum(a[0] for a in ws)
            if not w:
                continue
            r, g, b = (sum(a[j] for a in ws) / w / 255 for j in (1, 2, 3))
            hh, ss, vv = colorsys.rgb_to_hsv(r, g, b)
            ss = min(.78, max(.38, ss * 1.25))
            vv = min(.98, max(.84, vv))
            r, g, b = colorsys.hsv_to_rgb(hh, ss, vv)
            out.append("#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255)))
            used.append(k)
        return out
    except Exception:
        return []


def process(f, meta, series_id, medium):
    rel = f.relative_to(ART).as_posix()
    wid = "w" + h8(rel)
    ext = f.suffix.lower()
    title, num = title_from(f.stem)
    date = added_date(f)
    work = {
        "id": wid,
        "title": str(meta.get("title") or title),
        "series": series_id or "",
        "year": str(meta.get("year") or date[:4]),
        "medium": str(meta.get("medium") or medium),
        "desc": str(meta.get("description", "")),
        "_num": num, "_date": date, "_file": f.name,
    }
    if meta.get("wide"):
        work["wide"] = True
    song = str(meta.get("song") or "").strip()
    if song:
        work["song"] = song
        link = str(meta.get("songUrl") or "").strip()
        if link:
            work["songUrl"] = link
        if str(meta.get("songId") or "").strip().isdigit():
            work["_songId"] = str(meta["songId"]).strip()
    try:
        if ext in VIDEO:
            shutil.copy2(f, IMG / (wid + ext))
            work.update(kind="video", src=f"img/{wid}{ext}")
        elif ext in GIF:
            shutil.copy2(f, IMG / (wid + ".gif"))
            with Image.open(f) as im:
                work["w"], work["h"] = im.size
                pal = palette_of(im)
                work["color"] = pal[0] if pal else None
                work["palette"] = pal
            work["src"] = f"img/{wid}.gif"
        else:
            with Image.open(f) as im:
                im = ImageOps.exif_transpose(im)
                alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
                im = im.convert("RGBA" if alpha else "RGB")
                pal = palette_of(im)
                work["color"] = pal[0] if pal else None
                work["palette"] = pal
                work["w"], work["h"] = save_webp(im, FULL_SIZE, IMG / f"{wid}.webp", 88)
                save_webp(im, THUMB_SIZE, IMG / f"{wid}-t.webp", 82)
            work["src"] = f"img/{wid}.webp"
            work["thumb"] = f"img/{wid}-t.webp"
    except Exception as e:
        warn(f"could not read art/{rel} ({e}); it was skipped")
        return None
    print(f"  ok  {rel}")
    return work


def collect(folder, info, series_id, medium):
    files = []
    for p in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
        if not p.is_file() or p.name.startswith((".", "_")):
            continue
        if p.suffix.lower() in SUPPORTED:
            files.append(p)
        elif p.suffix.lower() not in {".md", ".json", ".txt"}:
            warn(f"art/{p.relative_to(ART).as_posix()} is not a supported image or video and was skipped")
    per_work = info.get("works") or {}
    items = [w for w in (process(p, per_work.get(p.name) or {}, series_id, medium) for p in files) if w]
    # Display order: the Studio's "sequence" first, then numbered files (01-, 02-), then newest first.
    seq = {name: i for i, name in enumerate(info.get("sequence") or [])}
    items.sort(key=lambda w: w["_file"].lower())
    items.sort(key=lambda w: w["_date"], reverse=True)
    items.sort(key=lambda w: (w["_num"] is None, w["_num"] or 0))
    items.sort(key=lambda w: seq.get(w["_file"], 10**6))
    for i, w in enumerate(items):
        w["rank"] = i
    return items


def repo_name():
    env = os.environ.get("GITHUB_REPOSITORY")
    if env:
        return env
    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.strip()
        m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$", url)
        if m:
            return m.group(1)
    except Exception:
        pass
    return ""


def branch_name():
    if os.environ.get("GITHUB_REF_NAME"):
        return os.environ["GITHUB_REF_NAME"]
    try:
        b = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.strip()
        if b and b != "HEAD":
            return b
    except Exception:
        pass
    return "main"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def inject(template_path, marker, payload):
    page = template_path.read_text(encoding="utf-8")
    if marker not in page:
        sys.exit(f"{template_path.name} is missing its data block; restore it from the original file.")
    blob = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    return page.replace(marker, marker.replace("{}", blob))

FONTS = Path(__file__).resolve().parent / "fonts"


def font(name, size, weight=None):
    try:
        f = ImageFont.truetype(str(FONTS / name), size)
        if weight is not None:
            try:
                f.set_variation_by_axes([weight])
            except Exception:
                pass
        return f
    except Exception:
        return ImageFont.load_default(size)


def hex_rgb(v, fallback=(200, 179, 126)):
    try:
        v = v.lstrip("#")
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return fallback


def site_url(site):
    """The public address of the site, used for link previews."""
    if site.get("url"):
        return str(site["url"]).rstrip("/") + "/"
    cname = ROOT / "CNAME"
    if cname.exists():
        host = cname.read_text(encoding="utf-8").strip()
        if host:
            return f"https://{host}/"
    repo = repo_name()
    if "/" in repo:
        owner, name = repo.split("/", 1)
        if name.lower() == f"{owner.lower()}.github.io":
            return f"https://{owner.lower()}.github.io/"
        return f"https://{owner.lower()}.github.io/{name}/"
    return ""


def share_image(site, works, series, featured, dest):
    """A 1200x630 card in the ArtVerse style for link previews."""
    S = 2
    W, H = 1200 * S, 630 * S
    accent = hex_rgb(site.get("accent") or "#C8B37E")
    lead = next((w for fid in featured for w in works if w["id"] == fid and w.get("thumb")), None) \
        or next((w for w in works if w.get("thumb")), None)
    glow = hex_rgb(lead["color"]) if lead and lead.get("color") else accent

    im = Image.new("RGB", (W, H), (6, 7, 10))
    haze = Image.new("RGB", (W, H), (6, 7, 10))
    d = ImageDraw.Draw(haze)
    cx, cy, R = int(W * .745), H // 2, int(H * .37)
    d.ellipse([cx - R * 1.7, cy - R * 1.7, cx + R * 1.7, cy + R * 1.7], fill=tuple(int(c * .32) for c in glow))
    d.ellipse([-W * .2, H * .7, W * .35, H * 1.4], fill=tuple(int(c * .12) for c in glow))
    im = haze.filter(ImageFilter.GaussianBlur(160 * S // 2))
    d = ImageDraw.Draw(im)

    rnd = random.Random(7)
    for _ in range(420):
        x, y = rnd.random() * W, rnd.random() * H
        r = rnd.choice([.6, .8, 1, 1, 1.3, 1.8]) * S
        a = rnd.uniform(.25, .9)
        d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(int(233 * a) for _ in range(3)))

    ink, mute, line = (233, 228, 216), (148, 145, 138), (70, 70, 72)
    for rr, wdt in ((R + 46 * S, 1), (R + 112 * S, 1)):
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=line, width=wdt * S)
    import math
    for a in range(0, 360, 2):
        big, mid = a % 30 == 0, a % 10 == 0
        r1, r2 = R + 18 * S, R + (40 if big else 32 if mid else 26) * S
        t = math.radians(a - 90)
        col = ink if big else mute
        d.line([cx + math.cos(t) * r1, cy + math.sin(t) * r1, cx + math.cos(t) * r2, cy + math.sin(t) * r2],
               fill=col, width=4 if big else 2)
    dot = R + 112 * S
    d.ellipse([cx - 6 * S, cy - dot - 6 * S, cx + 6 * S, cy - dot + 6 * S], fill=accent)

    disc = Image.new("RGB", (2 * R, 2 * R), (12, 14, 19))
    if lead:
        try:
            with Image.open(OUT / lead["thumb"]) as art:
                art = ImageOps.fit(art.convert("RGB"), (2 * R, 2 * R), Image.LANCZOS)
                disc.paste(art)
        except Exception:
            pass
    mask = Image.new("L", (2 * R, 2 * R), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, 2 * R - 1, 2 * R - 1], fill=255)
    vign = Image.new("L", (2 * R, 2 * R), 0)
    ImageDraw.Draw(vign).ellipse([R * .12, R * .12, R * 1.88, R * 1.88], fill=255)
    vign = vign.filter(ImageFilter.GaussianBlur(R // 5))
    disc = Image.composite(disc, Image.new("RGB", disc.size, (6, 7, 10)), Image.eval(vign, lambda v: 150 + v * 105 // 255))
    im.paste(disc, (cx - R, cy - R), mask)
    d = ImageDraw.Draw(im)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=(80, 80, 82), width=S)

    name = (site.get("name") or "Justin’s ArtVerse").split()
    big = name.pop() if len(name) > 1 else name[0]
    kicker = " ".join(name) if name and name[0] != big else ""
    left = 72 * S
    size = 168 * S
    fbig = font("Cormorant.ttf", size, 300)
    while fbig.getlength(big) > W * .46 and size > 60 * S:
        size -= 6 * S
        fbig = font("Cormorant.ttf", size, 300)
    y = 210 * S
    if kicker:
        fk = font("Cormorant-Italic.ttf", 56 * S, 300)
        d.text((left + 6 * S, y), kicker, font=fk, fill=mute)
        y += 50 * S
    d.text((left - 4 * S, y), big, font=fbig, fill=ink)
    base = y + size * 1.02
    d.line([left, base + 24 * S, left + 460 * S, base + 24 * S], fill=line, width=S)
    small = font("Jost.ttf", 23 * S, 300)
    tag = (site.get("tagline") or "").split("\n")[0].strip()
    if tag:
        d.text((left, base + 50 * S), tag, font=small, fill=mute)
    n_series = len(series)
    count = f"{len(works)} {'work' if len(works) == 1 else 'works'}"
    if n_series:
        count += f"   ·   {n_series} {'collection' if n_series == 1 else 'collections'}"
    d.text((left, H - 74 * S), count.upper(), font=font("Jost.ttf", 17 * S, 400), fill=(110, 108, 104))

    im.resize((1200, 630), Image.LANCZOS).save(dest, "JPEG", quality=88, optimize=True, progressive=True)


def share_meta(site, url, image_version):
    title = esc(site.get("name") or "Justin’s ArtVerse")
    desc = esc(site.get("description") or site.get("tagline") or "")
    tags = [
        '<meta property="og:type" content="website">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:site_name" content="{title}">',
        f'<meta property="og:description" content="{desc}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{title}">',
        f'<meta name="twitter:description" content="{desc}">',
    ]
    if url:
        img = f"{url}og.jpg?v={image_version}"
        tags += [
            f'<meta property="og:url" content="{esc(url)}">',
            f'<meta property="og:image" content="{esc(img)}">',
            '<meta property="og:image:width" content="1200">',
            '<meta property="og:image:height" content="630">',
            f'<meta property="og:image:alt" content="{title}">',
            f'<meta name="twitter:image" content="{esc(img)}">',
            f'<link rel="canonical" href="{esc(url)}">',
        ]
    return "\n".join(tags)


def portrait_image(site):
    """The artist portrait from site.json, resized for the About section."""
    ref = str(site.get("portrait") or "").strip().lstrip("/")
    if not ref:
        return None
    src = (ROOT / ref).resolve()
    if ROOT not in src.parents or not src.is_file():
        warn(f'portrait "{ref}" in site.json was not found')
        return None
    try:
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
            w, h = save_webp(im, 1400, IMG / "portrait.webp", 88)
        tag = hashlib.sha1((IMG / "portrait.webp").read_bytes()).hexdigest()[:8]
        return {"portrait": f"img/portrait.webp?v={tag}", "portraitW": w, "portraitH": h}
    except Exception as e:
        warn(f"could not read the portrait {ref} ({e})")
        return None

# ---------------------------------------------------------------- music
# Song details (cover, artist, album, a 30-second preview) come from Apple's free
# iTunes Search API. Results are kept in .cache/ so each song is looked up once;
# the GitHub workflow saves that folder between builds.
CACHE = ROOT / ".cache"
MUSIC_CACHE = CACHE / "music.json"
COVER_CACHE = CACHE / "covers"
ITUNES = "https://itunes.apple.com"
MAX_LOOKUPS = 60          # new lookups per build; the rest wait for the next build
LOOKUP_GAP = 3.1          # seconds between requests (Apple allows about 20 a minute)
MISS_TTL = 7 * 86400      # retry songs that were not found after a week


def http_get(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": "ArtVerse-build/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def norm(t):
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\(.*?\)|\[.*?\]", " ", t)
    t = re.sub(r"\b(feat|ft|with)\b.*$", " ", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def split_song(text):
    m = re.match(r"^(.+?)\s+[—–-]\s+(.+)$", str(text or "").strip())
    return (m.group(1).strip(), m.group(2).strip()) if m else (str(text or "").strip(), "")


class Music:
    def __init__(self):
        try:
            self.cache = json.loads(MUSIC_CACHE.read_text(encoding="utf-8"))
        except Exception:
            self.cache = {}
        self.lookups = 0
        self.failures = 0
        self.last = 0.0
        self.found = self.missing = self.waiting = 0

    def _json(self, path, params):
        if self.failures >= 3:
            return None
        gap = LOOKUP_GAP - (time.time() - self.last)
        if self.last and gap > 0:
            time.sleep(gap)
        self.last = time.time()
        self.lookups += 1
        try:
            data = json.loads(http_get(f"{ITUNES}/{path}?{urllib.parse.urlencode(params)}").decode("utf-8"))
            self.failures = 0
            return data
        except Exception as e:
            self.failures += 1
            if self.failures == 3:
                warn(f"could not reach the iTunes Search API ({e}); song covers will be added on a later build")
            return None

    @staticmethod
    def _pick(results, title, artist):
        songs = [r for r in results if r.get("kind") == "song" and r.get("trackName")]
        if not songs:
            return None
        nt, na = norm(title), norm(artist)

        def score(r):
            tn, an = norm(r.get("trackName")), norm(r.get("artistName"))
            sc = 0
            if tn == nt:
                sc += 4
            elif nt and (tn.startswith(nt) or nt.startswith(tn)):
                sc += 2
            if na and (na == an or na in an or an in na):
                sc += 5
            return sc
        best = max(songs, key=score)
        if na and score(best) < 5:
            return None          # the artist was named but never matched: better nothing than a wrong cover
        if not na and score(best) < 2:
            return None
        return best

    @staticmethod
    def _shape(r):
        art = str(r.get("artworkUrl100") or "")
        return {
            "title": r.get("trackName") or "",
            "artist": r.get("artistName") or "",
            "album": r.get("collectionName") or "",
            "year": str(r.get("releaseDate") or "")[:4],
            "art": re.sub(r"/\d+x\d+(bb)?\.(jpg|png|webp)$", r"/600x600bb.jpg", art) if art else "",
            "preview": r.get("previewUrl") or "",
            "apple": r.get("trackViewUrl") or "",
        }

    def resolve(self, song, song_id=None):
        key = f"id:{song_id}" if song_id else "q:" + norm(song)
        hit = self.cache.get(key)
        if hit and (hit.get("r") or time.time() - hit.get("t", 0) < MISS_TTL):
            return hit.get("r")
        if self.lookups >= MAX_LOOKUPS:
            self.waiting += 1
            return hit.get("r") if hit else None
        title, artist = split_song(song)
        data = pick = None
        if song_id:
            data = self._json("lookup", {"id": song_id, "entity": "song"})
            pick = next((r for r in (data or {}).get("results", []) if r.get("kind") == "song"), None) if data else None
        if not pick:
            data = self._json("search", {"term": f"{title} {artist}".strip(), "media": "music", "entity": "song", "limit": 15})
            pick = self._pick((data or {}).get("results", []), title, artist) if data else None
        if data is None:
            return hit.get("r") if hit else None
        result = self._shape(pick) if pick else None
        self.cache[key] = {"t": int(time.time()), "r": result}
        return result

    def cover(self, url):
        """Copy the cover into the site so pages never depend on Apple's image servers."""
        if not url:
            return ""
        name = h8(url) + ".jpg"
        cached = COVER_CACHE / name
        if not cached.exists():
            try:
                raw = http_get(url, timeout=15)
                COVER_CACHE.mkdir(parents=True, exist_ok=True)
                from io import BytesIO
                with Image.open(BytesIO(raw)) as im:
                    im = im.convert("RGB")
                    im.thumbnail((600, 600), Image.LANCZOS)
                    im.save(cached, "JPEG", quality=86, optimize=True)
            except Exception:
                return url
        (IMG / "covers").mkdir(exist_ok=True)
        shutil.copy2(cached, IMG / "covers" / name)
        return f"img/covers/{name}"

    def album(self, album_id):
        """All songs on an Apple Music album, from the link a collection uses as its playlist."""
        key = f"album:{album_id}"
        hit = self.cache.get(key)
        if hit and (hit.get("r") or time.time() - hit.get("t", 0) < MISS_TTL):
            return hit.get("r") or []
        if self.lookups >= MAX_LOOKUPS:
            return (hit or {}).get("r") or []
        data = self._json("lookup", {"id": album_id, "entity": "song", "limit": 200})
        if data is None:
            return (hit or {}).get("r") or []
        tracks = [self._shape(r) for r in data.get("results", []) if r.get("kind") == "song"]
        self.cache[key] = {"t": int(time.time()), "r": tracks}
        return tracks

    def from_albums(self, series, works):
        """Pieces named after a song on their collection's album get that song automatically."""
        for s in series:
            m = re.search(r"music\.apple\.com/.*?/album/(?:[^/?#]+/)?(\d+)", s.get("playlist") or "")
            if not m:
                continue
            tracks = {norm(t["title"]): t for t in self.album(m.group(1))}
            for w in works:
                if w.get("series") != s["id"] or w.get("song"):
                    continue
                t = tracks.get(norm(w.get("title")))
                if t:
                    w["song"] = f'{t["title"]} — {t["artist"]}'
                    w["_track"] = t

    def apply(self, works, series=()):
        self.from_albums(series, works)
        for w in works:
            if not w.get("song"):
                continue
            r = w.get("_track") or self.resolve(w["song"], w.get("_songId"))
            if not r:
                self.missing += 1
                continue
            self.found += 1
            w["music"] = {k: v for k, v in {
                "title": r["title"], "artist": r["artist"], "album": r["album"], "year": r["year"],
                "cover": self.cover(r["art"]), "preview": r["preview"], "apple": r["apple"],
            }.items() if v}
        try:
            CACHE.mkdir(exist_ok=True)
            MUSIC_CACHE.write_text(json.dumps(self.cache, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception:
            pass
        if self.found or self.missing:
            msg = f"Songs: {self.found} matched"
            if self.missing:
                msg += f", {self.missing} not found or not looked up yet"
            if self.waiting:
                msg += f" ({self.waiting} will be looked up on the next build)"
            print(msg)


def main():
    site = load_json(ROOT / "site.json")
    medium = site.get("defaultMedium") or "Procreate"
    if OUT.exists():
        shutil.rmtree(OUT)
    IMG.mkdir(parents=True)

    series, works = [], []
    if ART.exists():
        print("art/ (uncategorized)")
        works += collect(ART, load_json(ART / "_info.json"), None, medium)
        folders = sorted((d for d in ART.iterdir() if d.is_dir() and not d.name.startswith((".", "_"))),
                         key=lambda d: d.name.lower())
        for d in folders:
            info = load_json(d / "_info.json")
            name, num = split_prefix(d.name)
            sid = "s" + h8(d.name)
            print(f"art/{d.name}/")
            items = collect(d, info, sid, medium)
            if not items:
                print("  (empty, not shown on the site)")
                continue
            order = info.get("order", num if num is not None else 10_000)
            entry = {
                "id": sid,
                "name": str(info.get("name") or name or d.name),
                "desc": str(info.get("description", "")),
                "story": str(info.get("story") or "").strip() or None,
                "playlist": str(info.get("playlist") or "").strip() or None,
                "_order": order if isinstance(order, (int, float)) else 10_000,
            }
            cover = info.get("cover")
            if cover:
                match = next((w for w in items if w["_file"] == cover), None)
                if match:
                    entry["cover"] = match["id"]
                else:
                    warn(f'cover "{cover}" in art/{d.name}/_info.json was not found in that folder')
            lead = next((w for w in items if w["id"] == entry.get("cover")), items[0])
            if lead.get("color"):
                entry["color"] = lead["color"]
            series.append(entry)
            works += items

    series.sort(key=lambda s: s["name"].lower())
    series.sort(key=lambda s: s["_order"])
    position = {s["id"]: i for i, s in enumerate(series)}
    # "All works": newest first; pieces added together keep their collection order.
    works.sort(key=lambda w: (position.get(w["series"], 10**6), w["rank"]))
    works.sort(key=lambda w: w["_date"][:10], reverse=True)
    Music().apply(works, series)

    featured = []
    for ref in site.get("featured", []) or []:
        ref = str(ref).strip().lstrip("/")
        ref = ref[4:] if ref.startswith("art/") else ref
        fid = "w" + h8(ref)
        if any(w["id"] == fid for w in works):
            featured.append(fid)
        else:
            warn(f'featured image "{ref}" in site.json was not found under art/')

    def clean(d):
        return {k: v for k, v in d.items() if not k.startswith("_") and v is not None}

    public_site = {k: site[k] for k in ("name", "tagline", "bio", "email", "links", "accent", "statement", "location") if k in site}
    tools = site.get("tools")
    if isinstance(tools, str):
        tools = [t.strip() for t in tools.split(",")]
    if isinstance(tools, list):
        public_site["tools"] = [str(t).strip() for t in tools if str(t).strip()]
    timeline = []
    for row in site.get("timeline") or []:
        if isinstance(row, dict) and str(row.get("text") or "").strip():
            timeline.append({"year": str(row.get("year") or "").strip(), "text": str(row["text"]).strip()})
    if timeline:
        public_site["timeline"] = timeline
    portrait = portrait_image(site)
    if portrait:
        public_site.update(portrait)
    data = {"site": public_site, "series": [clean(s) for s in series],
            "works": [clean(w) for w in works], "featured": featured}

    page = inject(ROOT / "index.html", '<script id="app-data" type="application/json">{}</script>', data)
    name = site.get("name") or "Justin’s ArtVerse"
    page = re.sub(r"<title>.*?</title>", lambda m: f"<title>{esc(name)}</title>", page, count=1, flags=re.S)
    if site.get("description"):
        page = re.sub(r'<meta name="description" content="[^"]*">',
                      lambda m: f'<meta name="description" content="{esc(site["description"])}">', page, count=1)
    url = site_url(site)
    version = ""
    try:
        share_image(site, works, series, featured, OUT / "og.jpg")
        version = hashlib.sha1((OUT / "og.jpg").read_bytes()).hexdigest()[:8]
    except Exception as e:
        warn(f"could not draw the link-preview picture ({e})")
    page = page.replace("<!-- share-meta -->", share_meta(site, url if version else "", version), 1)
    (OUT / "index.html").write_text(page, encoding="utf-8")

    nf = ROOT / "404.html"
    if nf.exists():   # the "Lost in space" page GitHub Pages shows for missing addresses
        base = urllib.parse.urlparse(url).path if url else "/"
        base = base if base.endswith("/") else base + "/"
        pool = [w for w in works if w.get("thumb")]
        picks = random.sample(pool, min(3, len(pool)))
        cfg = {"name": site.get("name") or "Justin’s ArtVerse", "base": base, "accent": site.get("accent") or "",
               "hasWorks": bool(works), "picks": [{"id": w["id"], "title": w["title"], "thumb": w["thumb"]} for w in picks]}
        (OUT / "404.html").write_text(inject(nf, '<script id="nf-config" type="application/json">{}</script>', cfg), encoding="utf-8")
    (OUT / ".nojekyll").write_text("")
    cname = ROOT / "CNAME"
    if cname.exists():   # your own domain: GitHub Pages needs this file in the published site
        shutil.copy2(cname, OUT / "CNAME")

    studio = ROOT / "studio.html"
    if studio.exists():
        (OUT / "studio").mkdir()
        cfg = {"repo": repo_name(), "branch": branch_name()}
        (OUT / "studio" / "index.html").write_text(
            inject(studio, '<script id="studio-config" type="application/json">{}</script>', cfg), encoding="utf-8")
        key = ROOT / "studio-key.json"
        if key.exists():
            shutil.copy2(key, OUT / "studio" / "key.json")
        print(f"Studio page ready for {cfg['repo'] or 'an unknown repository'} ({cfg['branch']})")

    print(f"\nBuilt {len(works)} works in {len(series)} collections into _site/")
    if warnings:
        print(f"{len(warnings)} warning(s); see above.")


if __name__ == "__main__":
    main()
