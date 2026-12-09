"""Passo 2 (100% Portátil): Coleta EXCLUSIVAMENTE fotografias reais do Wikimedia Commons e vídeos
reais do YouTube (PROIBIDO Pexels e Pixabay).

Funciona em qualquer PC:
- Se houver chave da YouTube Data API v3 (em ~/.youtube_api_key ou variável YOUTUBE_API_KEY), busca via API;
- Caso contrário, busca diretamente via `python -m yt_dlp "ytsearch10:..."` sem precisar de chave!

Uso:
  python passo2_baixar_midia_real.py --pasta "C:\caminho\do\video" --plano "C:\caminho\do\video\trabalho\plano_buscas.json"
"""
import argparse, hashlib, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import requests
from PIL import Image, ImageFile

ImageFile.LOAD_TRUNCATED_IMAGES = True
Image.MAX_IMAGE_PIXELS = 400_000_000

UA = "DarkEmpirePortableEditor/1.0 (documentary-editor@example.com)"
SESSION = requests.Session()
SESSION.headers["User-Agent"] = UA
COMMONS_API = "https://commons.wikimedia.org/w/api.php"

NC_ND = re.compile(r"(\bNC\b|\bND\b|non-?commercial|no ?deriv)", re.I)
OK_LIC = re.compile(r"^(public domain|pd\b|pd-|cc0|cc[- ]by(-sa)?[- ]\d)", re.I)
BAD_TITLE = re.compile(
    r"(scale model|miniature|\blego\b|diecast|model kit|\btoys?\b|diorama|render|3d model|\bcgi\b|"
    r"clip ?art|infographic|\bchart\b|world map|\blogo\b|poster|coat of arms|flag of|"
    r"cartoon|comic|caricature|painting|drawing of|illustration|icon|diagram|schematic|"
    r"video ?game|gameplay|simulator|forza|gran turismo|bus\b|autobus|omnibus|k9\b|e6\b|forklift|airphibian)", re.I
)
BAN_YT = re.compile(r"(shorts|#shorts|gameplay|forza|assetto|beamng|gta|minecraft|roblox|podcast|live|react|meme|cartoon)", re.I)
strip_html = lambda s: re.sub(r"<[^>]+>", "", s or "").strip()

def ext_val(em, key):
    if isinstance(em, list):
        em = next((x for x in em if isinstance(x, dict)), {})
    if not isinstance(em, dict):
        return ""
    v = em.get(key)
    if isinstance(v, list):
        v = v[0] if v else None
    if isinstance(v, dict):
        v = v.get("value")
    return strip_html(v if isinstance(v, str) else None)

def cover_1080(im, fx=0.5, fy=0.5, W=1920, H=1080):
    s = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    x = min(max(0, round(im.width * fx - W / 2)), im.width - W)
    y = min(max(0, round(im.height * fy - H / 2)), im.height - H)
    return im.crop((x, y, x + W, y + H))

def search_commons(tag, queries, person_tags, max_per_q=14):
    found = []
    for q in queries:
        is_cat = q.startswith("Category:")
        params = {
            "action": "query", "prop": "imageinfo", "iiprop": "url|size|extmetadata",
            "iiurlwidth": 1920,
            "iiextmetadatafilter": "LicenseShortName|UsageTerms|Artist|Credit|ImageDescription",
            "format": "json", "formatversion": 2
        }
        if is_cat:
            params.update({"generator": "categorymembers", "gcmtitle": q, "gcmtype": "file", "gcmlimit": max_per_q})
        else:
            params.update({"generator": "search", "gsrnamespace": 6, "gsrlimit": max_per_q, "gsrsearch": f"{q} filetype:bitmap"})
        for attempt in range(3):
            try:
                r = SESSION.post(COMMONS_API, data=params, timeout=45)
                if r.status_code in (429, 502, 503):
                    time.sleep(3 * (attempt + 1)); continue
                if not r.ok:
                    break
                for p in (r.json().get("query") or {}).get("pages", []):
                    t = p.get("title", "")
                    if BAD_TITLE.search(t):
                        continue
                    ii = (p.get("imageinfo") or [None])[0]
                    if not ii:
                        continue
                    w, h = ii.get("width", 0), ii.get("height", 0)
                    if tag in person_tags:
                        if w < 800 or h < 800:
                            continue
                    else:
                        if w < 1200 or w < 1.2 * h:
                            continue
                    em = ii.get("extmetadata", {})
                    lic = ext_val(em, "LicenseShortName")
                    if NC_ND.search(lic + " " + ext_val(em, "UsageTerms")) or not OK_LIC.search(lic):
                        continue
                    found.append({
                        "title": t, "tag": tag, "query": q,
                        "url": ii.get("thumburl") or ii["url"],
                        "descurl": ii.get("descriptionurl"),
                        "width": w, "height": h, "license": lic,
                        "artist": ext_val(em, "Artist"),
                        "credit": ext_val(em, "Credit") or "Wikimedia Commons",
                        "desc": ext_val(em, "ImageDescription")[:250],
                        "portrait": w < 1.25 * h,
                        "source": "commons"
                    })
                break
            except Exception:
                time.sleep(2)
        time.sleep(0.2)
    return found

def get_yt_api_key():
    if os.environ.get("YOUTUBE_API_KEY"):
        return os.environ["YOUTUBE_API_KEY"].strip()
    for p in [
        Path.home() / ".youtube_api_key",
        Path(r"C:\Users\user\Desktop\CLAUDE CODE ALTA PRODUÇÃO\yt milionario teste\data\youtube_api_key.txt")
    ]:
        if p.exists():
            return p.read_text("utf-8").strip()
    return None

def iso_dur(s):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    d, h, mi, se = (int(x or 0) for x in m.groups()) if m else (0, 0, 0, 0)
    return d * 86400 + h * 3600 + mi * 60 + se

def search_youtube_candidates(yt_queries):
    api_key = get_yt_api_key()
    picked, seen_ids = [], set()
    for tag, q in yt_queries:
        got = False
        if api_key:
            try:
                r = requests.get("https://www.googleapis.com/youtube/v3/search", timeout=30, params={
                    "part": "snippet", "q": q, "type": "video", "maxResults": 10,
                    "videoDefinition": "high", "safeSearch": "none", "key": api_key
                })
                if r.ok:
                    vids = [it["id"]["videoId"] for it in r.json().get("items", []) if it.get("id", {}).get("videoId")]
                    if vids:
                        vr = requests.get("https://www.googleapis.com/youtube/v3/videos", timeout=30, params={
                            "part": "snippet,contentDetails", "id": ",".join(vids), "key": api_key
                        })
                        if vr.ok:
                            for it in vr.json().get("items", []):
                                vid = it["id"]
                                if vid in seen_ids:
                                    continue
                                sn = it.get("snippet", {})
                                title = sn.get("title", "")
                                ch = sn.get("channelTitle", "")
                                dur = iso_dur(it.get("contentDetails", {}).get("duration"))
                                if BAN_YT.search(title) or not (45 <= dur <= 1800):
                                    continue
                                seen_ids.add(vid)
                                picked.append({"id": vid, "tag": tag, "query": q, "title": title, "channel": ch, "duration": dur,
                                               "url": f"https://www.youtube.com/watch?v={vid}"})
                                got = True
                                break
            except Exception:
                pass
        if not got:
            # Portable fallback using yt-dlp ytsearch without API key
            try:
                p = subprocess.run([sys.executable, "-m", "yt_dlp", f"ytsearch8:{q}", "--flat-playlist", "--no-warnings", "-j"],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
                for line in p.stdout.splitlines():
                    try:
                        j = json.loads(line)
                    except Exception:
                        continue
                    vid = j.get("id")
                    title = j.get("title") or ""
                    ch = j.get("channel") or j.get("uploader") or "YouTube"
                    dur = int(j.get("duration") or 0)
                    if not vid or vid in seen_ids or BAN_YT.search(title) or not (45 <= dur <= 1800):
                        continue
                    seen_ids.add(vid)
                    picked.append({"id": vid, "tag": tag, "query": q, "title": title, "channel": ch, "duration": dur,
                                   "url": f"https://www.youtube.com/watch?v={vid}"})
                    break
            except Exception:
                pass
    return picked

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta", required=True)
    ap.add_argument("--plano", required=True, help="JSON com commons_queries, youtube_queries e person_tags")
    args = ap.parse_args()

    base = Path(args.pasta).resolve()
    work = base / "trabalho"
    data = work / "data"
    photos_raw = work / "assets" / "photos_raw"
    photos_1080 = work / "assets" / "photos_1080"
    yt_slices_dir = work / "assets" / "yt_slices"
    clips_1080 = work / "assets" / "clips_1080"
    for d in (data, photos_raw, photos_1080, yt_slices_dir, clips_1080):
        d.mkdir(parents=True, exist_ok=True)

    plano = json.loads(Path(args.plano).read_text("utf-8"))
    commons_queries = plano["commons_queries"]
    yt_queries = plano["youtube_queries"]
    person_tags = set(plano.get("person_tags", []))

    print("[1/3] Buscando fotografias reais no Wikimedia Commons (0 Pexels, 0 Pixabay)...", flush=True)
    all_photo_cands, seen_titles = [], set()
    for tag, qs in commons_queries.items():
        items = search_commons(tag, qs, person_tags)
        tag_list = []
        for it in items:
            if it["title"] not in seen_titles:
                seen_titles.add(it["title"])
                tag_list.append(it)
                if len(tag_list) >= 15:
                    break
        all_photo_cands.extend(tag_list)
        print(f"  tag '{tag}': {len(tag_list)} fotos do Commons", flush=True)

    def dl_photo(item):
        cid = "p_" + item["tag"] + "_" + hashlib.md5(item["title"].encode("utf-8")).hexdigest()[:8]
        dst = photos_1080 / f"{cid}.jpg"
        if dst.exists() and dst.stat().st_size > 20000:
            item["id"] = cid; item["file_1080"] = str(dst); return item
        raw_p = photos_raw / f"{cid}.raw"
        for attempt in range(3):
            try:
                r = requests.get(item["url"], headers={"User-Agent": UA}, timeout=45)
                if r.status_code == 429:
                    time.sleep(4 * (attempt + 1)); continue
                if not r.ok or len(r.content) < 15000:
                    return None
                raw_p.write_bytes(r.content)
                im = Image.open(raw_p).convert("RGB")
                if im.width < 800 or im.height < 500:
                    return None
                fy = 0.28 if item.get("portrait") else 0.5
                cover_1080(im, 0.5, fy, 1920, 1080).save(dst, "JPEG", quality=92)
                raw_p.unlink(missing_ok=True)
                item["id"] = cid; item["file_1080"] = str(dst); return item
            except Exception:
                time.sleep(2)
        return None

    print(f"[2/3] Baixando e recortando {len(all_photo_cands)} fotos do Commons em 1920x1080...", flush=True)
    ready_photos = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        for res in ex.map(dl_photo, all_photo_cands):
            if res:
                ready_photos.append(res)

    print("[3/3] Buscando e baixando janelas de vídeos reais do YouTube...", flush=True)
    yt_vids = search_youtube_candidates(yt_queries)
    FMT = ("bestvideo[height<=1080][height>=720][ext=mp4]/bestvideo[height<=1080][height>=720]/"
           "best[height<=1080][height>=720][ext=mp4]/best[height<=1080]")
    ready_clips = []
    for idx, v in enumerate(yt_vids, 1):
        vid, dur = v["id"], v["duration"]
        wins = sorted({max(10, min(dur - 12, int(dur * p))) for p in (0.22, 0.42, 0.62, 0.78)})
        secoes = []
        for s in wins:
            secoes += ["--download-sections", f"*{s}-{s + 5}"]
        out_tpl = str(yt_slices_dir / f"{vid}_%(section_start)d.%(ext)s")
        existing = list(yt_slices_dir.glob(f"{vid}_*.*"))
        if not existing:
            cmd = [
                sys.executable, "-m", "yt_dlp",
                "--extractor-args", "youtube:player_client=mweb,web_safari,default",
                "--no-playlist", "--no-progress", "--no-warnings",
                "--force-keyframes-at-cuts", *secoes,
                "-f", FMT, "--no-part", "-o", out_tpl, v["url"]
            ]
            print(f"  [yt-dl {idx}/{len(yt_vids)}] {vid} ({v['tag']}): {v['title'][:55]}...", flush=True)
            subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
            existing = list(yt_slices_dir.glob(f"{vid}_*.*"))
            time.sleep(3)
        for sl_idx, sl_file in enumerate(sorted(existing)):
            cid = f"v_yt_{v['tag']}_{vid}_{sl_idx}"
            out_1080 = clips_1080 / f"{cid}.mp4"
            if not (out_1080.exists() and out_1080.stat().st_size > 50_000):
                vf = "fps=30,scale=2112:1188:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,format=yuvj420p"
                subprocess.run([
                    "ffmpeg", "-hide_banner", "-v", "error", "-y",
                    "-ss", "0.2", "-t", "4.20", "-i", str(sl_file),
                    "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-an", str(out_1080)
                ])
            if out_1080.exists() and out_1080.stat().st_size > 50_000:
                ready_clips.append({
                    "id": cid, "tag": v["tag"], "kind": "video", "file": str(out_1080), "dur_frames": 120,
                    "author": v["channel"], "title": v["title"], "license": "YouTube Standard",
                    "source": "youtube", "page": v["url"]
                })

    (data / "media_library.json").write_text(json.dumps({"photos": ready_photos, "videos": ready_clips}, ensure_ascii=False, indent=1), "utf-8")
    print(f"[MÍDIA REAL PRONTA] {len(ready_photos)} fotos do Wikimedia Commons + {len(ready_clips)} clipes do YouTube!", flush=True)

if __name__ == "__main__":
    main()
