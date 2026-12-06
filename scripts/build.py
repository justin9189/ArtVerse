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

Writes _site/ with index.html, studio/ and web-sized images in _site/img/.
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
from pathlib import Path

from PIL import Image, ImageOps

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


def dominant_color(im):
    """A vivid, readable colour that stands for the picture, as '#rrggbb' (or None for grey art)."""
    try:
        sm = im.convert("RGB")
        sm.thumbnail((64, 64), Image.LANCZOS)
        raw = sm.tobytes()
        total = len(raw) // 3
        bins = {}
        for i in range(0, len(raw), 3):
            r, g, b = raw[i], raw[i + 1], raw[i + 2]
            hh, ss, vv = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if vv < .14:
                continue
            wgt = (ss ** 1.6) * (.25 + vv)
            acc = bins.setdefault(int(hh * 18) % 18, [0.0, 0.0, 0.0, 0.0])
            acc[0] += wgt
            acc[1] += r * wgt
            acc[2] += g * wgt
            acc[3] += b * wgt
        if not bins:
            return None
        best = max(bins.values(), key=lambda a: a[0])
        if best[0] / max(total, 1) < .012:
            return None
        r, g, b = (best[k] / best[0] / 255 for k in (1, 2, 3))
        hh, ss, vv = colorsys.rgb_to_hsv(r, g, b)
        if ss < .12:
            return None
        ss = min(.78, max(.34, ss))
        vv = min(.98, max(.84, vv))
        r, g, b = colorsys.hsv_to_rgb(hh, ss, vv)
        return "#%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255))
    except Exception:
        return None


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
    try:
        if ext in VIDEO:
            shutil.copy2(f, IMG / (wid + ext))
            work.update(kind="video", src=f"img/{wid}{ext}")
        elif ext in GIF:
            shutil.copy2(f, IMG / (wid + ".gif"))
            with Image.open(f) as im:
                work["w"], work["h"] = im.size
                work["color"] = dominant_color(im)
            work["src"] = f"img/{wid}.gif"
        else:
            with Image.open(f) as im:
                im = ImageOps.exif_transpose(im)
                alpha = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
                im = im.convert("RGBA" if alpha else "RGB")
                work["color"] = dominant_color(im)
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

    public_site = {k: site[k] for k in ("name", "tagline", "bio", "email", "links", "accent") if k in site}
    data = {"site": public_site, "series": [clean(s) for s in series],
            "works": [clean(w) for w in works], "featured": featured}

    page = inject(ROOT / "index.html", '<script id="app-data" type="application/json">{}</script>', data)
    name = site.get("name") or "Justin’s ArtVerse"
    page = re.sub(r"<title>.*?</title>", lambda m: f"<title>{esc(name)}</title>", page, count=1, flags=re.S)
    if site.get("description"):
        page = re.sub(r'<meta name="description" content="[^"]*">',
                      lambda m: f'<meta name="description" content="{esc(site["description"])}">', page, count=1)
    (OUT / "index.html").write_text(page, encoding="utf-8")
    (OUT / ".nojekyll").write_text("")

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
