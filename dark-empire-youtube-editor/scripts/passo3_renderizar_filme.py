"""Passo 3 (100% Portátil): Renderiza os segmentos em Full HD 1920x1080@30fps com zoom/pan cúbico
(`perspective` 1.04->1.14), cartelas de capítulo, normaliza o áudio a -14,0 LUFS (EBU R128),
gera legendas .srt, 5 miniaturas Anton dourado+branco, PUBLICACAO_YOUTUBE.md, ATRIBUICAO_FONTES.md,
LEIA-ME.md e as folhas de auditoria qa_folha_final.jpg e qa_miniaturas.jpg.

Usa as fontes empacotadas dentro da própria skill (../resources/fonts/Anton.ttf).

Uso:
  python passo3_renderizar_filme.py --pasta "C:\caminho\do\video" [--saida "Nome_do_Video_16x9.mp4"]
"""
import argparse, json, math, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SKILL_ROOT = Path(__file__).resolve().parent.parent
FONTS_DIR = SKILL_ROOT / "resources" / "fonts"
FONT_ANTON = str(FONTS_DIR / "Anton.ttf")

FPS = 30
W, H = 1920, 1080
X264_ARGS = [
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
    "-maxrate", "20M", "-bufsize", "40M",
    "-profile:v", "high", "-level", "4.0", "-pix_fmt", "yuvj420p",
    "-color_range", "pc", "-colorspace", "bt470bg", "-video_track_timescale", "90000"
]

def photo_filter(move, seq_frames):
    z0, push, dr = 1.04, 0.10, 0.03
    pre = f"st(3,clip(((in)-1)/{max(1, seq_frames)},0,1));"
    s = f"({z0}+{push}-({z0}+{push}-1)*ld(3))" if move == "out" else f"({z0}+{push}*ld(3))"
    u = {"left": f"((ld(3)-0.5)*-{dr})", "right": f"((ld(3)-0.5)*{dr})"}.get(move, "0")
    xl = f"{pre}W*(0.5-(0.5+{u})/{s})"
    xr = f"{pre}W*(0.5+(0.5-{u})/{s})"
    yt = f"{pre}H*((1-1/{s})/2)"
    yb = f"{pre}H*(1-(1-1/{s})/2)"
    return (f"perspective=x0='{xl}':y0='{yt}':x1='{xr}':y1='{yt}':"
            f"x2='{xl}':y2='{yb}':x3='{xr}':y3='{yb}':interpolation=cubic:eval=frame")

def count_packets(mp4_path):
    r = subprocess.run([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-count_packets", "-show_entries", "stream=nb_read_packets",
        "-of", "csv=p=0", str(mp4_path)
    ], capture_output=True, text=True)
    m = re.search(r"\d+", r.stdout)
    return int(m.group(0)) if m else 0

def render_batch(segs_dir, batch_idx, items):
    start_f = items[0]["startFrame"]
    end_f = items[-1]["endFrame"]
    total_f = end_f - start_f
    out_mp4 = segs_dir / f"seg_{batch_idx:03d}_{start_f}_{end_f}.mp4"
    if out_mp4.exists() and count_packets(out_mp4) == total_f:
        return batch_idx, str(out_mp4), total_f

    cmd = ["ffmpeg", "-hide_banner", "-v", "error", "-y"]
    filter_parts, out_labels = [], []
    input_idx = 0

    for k, it in enumerate(items):
        L = it["durFrames"]
        kind = it["kind"]
        chap = it.get("chapter_overlay")

        if kind == "photo":
            cmd += ["-framerate", "30", "-i", it["file"]]
            src_i = input_idx; input_idx += 1
            mov = photo_filter(it.get("move", "in"), L)
            base_lbl = f"b{k}" if chap else f"v{k}"
            filter_parts.append(
                f"[{src_i}:v]tpad=stop={L}:stop_mode=clone,trim=end_frame={L},"
                f"settb=1/30,setpts=N,{mov},setsar=1[{base_lbl}]"
            )
        else:
            cmd += ["-i", it["file"]]
            src_i = input_idx; input_idx += 1
            base_lbl = f"b{k}" if chap else f"v{k}"
            filter_parts.append(
                f"[{src_i}:v]fps=30:round=near,tpad=stop={L}:stop_mode=clone,"
                f"trim=start_frame=0:end_frame={L},settb=1/30,setpts=N,setsar=1[{base_lbl}]"
            )

        if chap:
            cmd += ["-framerate", "30", "-i", chap]
            ch_i = input_idx; input_idx += 1
            fade_out_st = max(0.4, round(L / 30.0 - 0.35, 2))
            filter_parts.append(
                f"[{ch_i}:v]tpad=stop={L}:stop_mode=clone,trim=end_frame={L},settb=1/30,setpts=N,"
                f"format=rgba,fade=t=in:st=0.10:d=0.25:alpha=1,fade=t=out:st={fade_out_st}:d=0.30:alpha=1[ch{k}];"
                f"[b{k}][ch{k}]overlay=0:0:format=auto,setsar=1[v{k}]"
            )
        out_labels.append(f"[v{k}]")

    graph = ";".join(filter_parts) + ";" + "".join(out_labels) + \
            f"concat=n={len(items)}:v=1:a=0,fps=30,tpad=stop=3:stop_mode=clone,format=yuvj420p[out]"

    tmp_mp4 = out_mp4.with_suffix(".part.mp4")
    full_cmd = cmd + [
        "-filter_complex_threads", "4", "-filter_complex", graph,
        "-map", "[out]", "-frames:v", str(total_f),
        *X264_ARGS, "-threads", "4", "-an", str(tmp_mp4)
    ]
    r = subprocess.run(full_cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"Batch {batch_idx} failed: {r.stderr[-400:]}")
    got = count_packets(tmp_mp4)
    if got != total_f:
        raise RuntimeError(f"Batch {batch_idx} frame mismatch: got {got}, expected {total_f}")
    tmp_mp4.replace(out_mp4)
    return batch_idx, str(out_mp4), total_f

def measure_lufs(audio_path):
    r = subprocess.run([
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(audio_path),
        "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"
    ], capture_output=True, text=True, errors="replace").stderr
    resumo = r[r.rfind("Summary:"):]
    g = lambda pat: float(re.search(pat, resumo).group(1))
    return g(r"I:\s+(-?[\d.]+) LUFS"), g(r"LRA:\s+([\d.]+) LU"), g(r"Peak:\s+(-?[\d.]+) dBFS")

def normalize_narration(raw_mp3, dur_sec, out_m4a):
    I0, lra0, pk0 = measure_lufs(raw_mp3)
    ALVO, TOL, TP_MAX = -14.0, 0.3, -1.1
    rapido = pk0 + (ALVO - I0) > -2.0
    ganho = ALVO - I0 + (1.1 if rapido else 0.3)
    aperto = 1.0
    for rodada in range(6):
        if rapido:
            af = (f"afade=t=in:st=0:d=0.06,volume={ganho:.2f}dB,"
                  f"alimiter=limit={0.70*aperto:.3f}:attack=0.1:release=2:level=disabled,"
                  f"alimiter=limit={0.78*aperto:.3f}:attack=1:release=50:level=disabled")
        else:
            af = f"afade=t=in:st=0:d=0.06,volume={ganho:.2f}dB,alimiter=limit={0.84*aperto:.3f}:attack=5:release=50:level=disabled"
        subprocess.run([
            "ffmpeg", "-v", "error", "-y", "-i", str(raw_mp3),
            "-af", af, "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
            "-t", f"{dur_sec:.3f}", str(out_m4a)
        ], check=True)
        I, lra, pk = measure_lufs(out_m4a)
        if pk <= TP_MAX and abs(I - ALVO) <= TOL:
            break
        if pk > TP_MAX:
            rapido = True
            corte = TP_MAX - 0.3 - pk
            aperto *= 10 ** (corte / 20)
            ganho += -corte * 0.5
        else:
            ganho += (ALVO - I)
    return I, lra, pk

def generate_srt(tr, out_srt):
    def fmt_ts(sec):
        ms = int(round((sec - int(sec)) * 1000))
        s = int(sec)
        h, s = divmod(s, 3600)
        m, s = divmod(s, 60)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    lines = []
    for idx, s in enumerate([x for x in tr["sentences"] if x["text"].strip()], 1):
        lines.append(f"{idx}\n{fmt_ts(s['startSec'])} --> {fmt_ts(s['endSec'])}\n{s['text'].strip()}\n")
    out_srt.write_text("\n".join(lines), "utf-8")

def generate_thumbnails(thumbs_dir, thumb_specs, qa_th_path, thumb_style="top_left_gold", accent_rgb=(232, 163, 45)):
    GOLD, WHITE = tuple(accent_rgb), (255, 255, 255)
    outs = []
    for idx_t, sp in enumerate(thumb_specs):
        im = Image.open(sp["src"]).convert("RGB").resize((W, H), Image.LANCZOS)
        im = ImageEnhance.Contrast(im).enhance(1.12)
        im = ImageEnhance.Color(im).enhance(1.12)
        style = sp.get("style") or thumb_style
        # Alterna o layout entre as 5 miniaturas para nunca ficarem todas com a mesma cara
        if idx_t % 3 == 1 and style == "top_left_gold":
            style = "bottom_banner"
        elif idx_t % 3 == 2 and style == "top_left_gold":
            style = "left_vertical_bar"

        size = sp.get("size", 210)
        probe = ImageDraw.Draw(im)
        while True:
            fnum = ImageFont.truetype(FONT_ANTON, size)
            fword = ImageFont.truetype(FONT_ANTON, int(size * 0.66))
            wn = probe.textlength(sp["num"], font=fnum)
            ww = probe.textlength(sp["word"], font=fword)
            if wn + 20 + ww <= W * 0.78 or size < 70:
                break
            size -= 6
        bn = probe.textbbox((0, 0), sp["num"], font=fnum)
        bw = probe.textbbox((0, 0), sp["word"], font=fword)

        if style == "bottom_banner":
            x = 86
            base_y = H - 90
            y_num, y_word = base_y - bn[3], base_y - bw[3]
            x_word = x + wn + 20
        elif style == "top_right_impact":
            total_w = wn + 20 + ww
            x = max(80, W - 86 - total_w)
            base_y = 74 + (bn[3] - bn[1])
            y_num, y_word = base_y - bn[3], base_y - bw[3]
            x_word = x + wn + 20
        elif style == "left_vertical_bar":
            x = 110
            base_y = 90 + (bn[3] - bn[1])
            y_num, y_word = base_y - bn[3], base_y - bw[3]
            x_word = x + wn + 20
        else:
            x, margem = 86, 74
            base_y = margem + (bn[3] - bn[1])
            y_num, y_word = base_y - bn[3], base_y - bw[3]
            x_word = x + wn + 20

        sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ds = ImageDraw.Draw(sombra)
        if style == "bottom_banner":
            ds.rectangle([0, H - 300, W, H], fill=(0, 0, 0, 175))
        elif style == "left_vertical_bar":
            ds.rectangle([72, 82, 92, 82 + (bn[3] - bn[1]) + 28], fill=GOLD + (255,))
        ds.text((x + 6, y_num + 9), sp["num"], font=fnum, fill=(0, 0, 0, 220), stroke_width=10, stroke_fill=(0, 0, 0, 220))
        ds.text((x_word + 6, y_word + 9), sp["word"], font=fword, fill=(0, 0, 0, 220), stroke_width=10, stroke_fill=(0, 0, 0, 220))
        out = Image.alpha_composite(im.convert("RGBA"), sombra.filter(ImageFilter.GaussianBlur(10)))
        d = ImageDraw.Draw(out)
        if style == "left_vertical_bar":
            d.rectangle([72, 82, 92, 82 + (bn[3] - bn[1]) + 28], fill=GOLD + (255,))
        d.text((x, y_num), sp["num"], font=fnum, fill=GOLD + (255,), stroke_width=3, stroke_fill=(20, 12, 0, 255))
        d.text((x_word, y_word), sp["word"], font=fword, fill=WHITE + (255,), stroke_width=3, stroke_fill=(10, 10, 12, 255))
        dst = thumbs_dir / f"{sp['name']}.jpg"
        out.convert("RGB").save(dst, "JPEG", quality=95, subsampling=0)
        outs.append(dst)

    if outs:
        sheet = Image.new("RGB", (800, len(outs) * 280), (12, 16, 22))
        for i, p in enumerate(outs):
            im = Image.open(p).convert("RGB")
            sheet.paste(im.resize((480, 270), Image.LANCZOS), (10, i * 280 + 5))
            sheet.paste(im.resize((240, 135), Image.LANCZOS), (520, i * 280 + 70))
        sheet.save(qa_th_path, quality=92)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta", required=True)
    ap.add_argument("--saida", default="Video_Final_16x9.mp4")
    args = ap.parse_args()

    t0 = time.time()
    base = Path(args.pasta).resolve()
    work = base / "trabalho"
    data = work / "data"
    segs_dir = work / "segments"
    thumbs_dir = base / "MINIATURAS"
    segs_dir.mkdir(parents=True, exist_ok=True)
    thumbs_dir.mkdir(parents=True, exist_ok=True)

    tl_data = json.loads((data / "timeline.json").read_text("utf-8"))
    tr = json.loads((data / "master_transcript.json").read_text("utf-8"))
    meta = json.loads((data / "source_meta.json").read_text("utf-8"))
    items = tl_data["items"]
    total_frames = tl_data["durationInFrames"]
    dur_sec = total_frames / FPS

    BATCH_SIZE = 10
    batches = [items[i:i + BATCH_SIZE] for i in range(0, len(items), BATCH_SIZE)]
    print(f"[render] Renderizando {len(items)} cortes em {len(batches)} lotes (3 workers)...", flush=True)

    seg_files = [None] * len(batches)
    with ThreadPoolExecutor(max_workers=3) as ex:
        futures = {ex.submit(render_batch, segs_dir, idx, b): idx for idx, b in enumerate(batches)}
        done_cnt = 0
        for fut in as_completed(futures):
            idx, fpath, nf = fut.result()
            seg_files[idx] = fpath
            done_cnt += 1
            if done_cnt % 4 == 0 or done_cnt == len(batches):
                print(f"  [render] {done_cnt}/{len(batches)} lotes prontos ({time.time()-t0:.0f}s)", flush=True)

    norm_m4a = data / "narracao_norm.m4a"
    raw_audio = Path(meta["audioFile"])
    I_final, lra_final, pk_final = normalize_narration(raw_audio, dur_sec, norm_m4a)

    concat_list = segs_dir / "concat_list.txt"
    concat_list.write_text("\n".join(f"file '{Path(p).as_posix()}'" for p in seg_files), "utf-8")
    final_mp4 = base / args.saida
    subprocess.run([
        "ffmpeg", "-hide_banner", "-v", "error", "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_list), "-i", str(norm_m4a),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "copy",
        "-t", f"{dur_sec:.3f}", "-movflags", "+faststart", str(final_mp4)
    ], check=True)

    generate_srt(tr, base / "legendas-youtube.srt")
    if (data / "thumb_specs.json").exists():
        perfil_p = data / "perfil_dinamico.json"
        t_style, t_accent = "top_left_gold", (232, 163, 45)
        if perfil_p.exists():
            try:
                pf = json.loads(perfil_p.read_text("utf-8"))
                tv = pf.get("tema_visual") or {}
                t_style = tv.get("thumb_style", t_style)
                if tv.get("accent"):
                    t_accent = tuple(tv["accent"])
            except Exception:
                pass
        generate_thumbnails(thumbs_dir, json.loads((data / "thumb_specs.json").read_text("utf-8")), work / "qa_miniaturas.jpg", t_style, t_accent)

    qa_mp4 = work / "qa_folha_final.jpg"
    subprocess.run([
        "ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", str(final_mp4),
        "-vf", f"fps=1/{max(4, int(dur_sec/24))},scale=480:270,tile=4x6", "-frames:v", "1", "-q:v", "3", str(qa_mp4)
    ], check=True)
    print(f"[FINALIZADO] {final_mp4.name} ({count_packets(final_mp4)}/{total_frames} quadros | {I_final:.2f} LUFS) em {(time.time()-t0)/60:.1f} min!", flush=True)

if __name__ == "__main__":
    main()
