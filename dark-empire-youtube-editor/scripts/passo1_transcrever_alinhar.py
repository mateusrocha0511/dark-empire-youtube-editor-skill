"""Passo 1 (100% Portátil): Converte o áudio para WAV 16kHz, transcreve com faster-whisper (GPU ou CPU)
e alinha palavra por palavra com o arquivo de título + roteiro (.txt).

Uso:
  python passo1_transcrever_alinhar.py --pasta "C:\caminho\da\pasta" [--idioma pt]
"""
import argparse, difflib, glob, json, os, re, subprocess, sys, time, unicodedata
from pathlib import Path

UNITS_PT = ("zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis "
            "dezessete dezoito dezenove").split()
TENS_PT = {2: "vinte", 3: "trinta", 4: "quarenta", 5: "cinquenta", 6: "sessenta", 7: "setenta", 8: "oitenta", 9: "noventa"}
HUND_PT = {1: "cento", 2: "duzentos", 3: "trezentos", 4: "quatrocentos", 5: "quinhentos", 6: "seiscentos",
           7: "setecentos", 8: "oitocentos", 9: "novecentos"}

def num_words_pt(n):
    if n < 20:
        return [UNITS_PT[n]]
    if n < 100:
        t, r = divmod(n, 10)
        return [TENS_PT[t]] + (["e"] + num_words_pt(r) if r else [])
    if n < 1000:
        h, r = divmod(n, 100)
        if h == 1 and r == 0:
            return ["cem"]
        return [HUND_PT[h]] + (["e"] + num_words_pt(r) if r else [])
    if n < 10 ** 6:
        m, r = divmod(n, 1000)
        cabeca = ["mil"] if m == 1 else num_words_pt(m) + ["mil"]
        if not r:
            return cabeca
        liga = ["e"] if (r < 100 or r % 100 == 0) else []
        return cabeca + liga + num_words_pt(r)
    for div, sing, plur in ((10 ** 9, "bilhão", "bilhões"), (10 ** 6, "milhão", "milhões")):
        if n >= div:
            q, r = divmod(n, div)
            cabeca = num_words_pt(q) + [sing if q == 1 else plur]
            return cabeca + (["e"] + num_words_pt(r) if r else [])
    return [str(n)]

def register_cuda_dlls():
    try:
        import nvidia
        for b in sorted(glob.glob(os.path.join(list(nvidia.__path__)[0], "*", "bin"))):
            if any(f.lower().endswith(".dll") for f in os.listdir(b)):
                os.environ["PATH"] = b + os.pathsep + os.environ.get("PATH", "")
                if hasattr(os, "add_dll_directory"):
                    os.add_dll_directory(b)
    except Exception:
        pass

def has_nvidia():
    import shutil
    exe = shutil.which("nvidia-smi")
    if not exe:
        return False
    try:
        r = subprocess.run([exe, "--query-gpu=name", "--format=csv,noheader"], capture_output=True, text=True, timeout=15)
        return r.returncode == 0 and bool(r.stdout.strip())
    except Exception:
        return False

def transcribe_audio(wav_path, out_json, lang="pt"):
    if out_json.exists() and out_json.stat().st_size > 1000:
        print(f"[transcribe] Reutilizando transcrição existente: {out_json}", flush=True)
        return json.loads(out_json.read_text("utf-8"))
    register_cuda_dlls()
    try:
        import av
        orig_open = av.open
        def safe_open(*a, **k):
            try:
                return orig_open(*a, **k)
            except TypeError:
                k.pop("metadata_errors", None)
                return orig_open(*a, **k)
        av.open = safe_open
    except Exception:
        pass

    from faster_whisper import WhisperModel
    cfgs = [("large-v3", "cuda", "int8_float16"), ("medium", "cuda", "int8_float16"), ("small", "cpu", "int8")] if has_nvidia() else [("small", "cpu", "int8")]
    for model_name, device, compute in cfgs:
        try:
            cpu = device == "cpu"
            print(f"[transcribe] Iniciando faster-whisper ({model_name}, {device}, {compute})...", flush=True)
            model = WhisperModel(model_name, device=device, compute_type=compute, cpu_threads=(os.cpu_count() or 4) if cpu else 0)
            segs, info = model.transcribe(str(wav_path), language=lang, word_timestamps=True, beam_size=1 if cpu else 5, vad_filter=False, condition_on_previous_text=False)
            out, t0 = [], time.time()
            for s in segs:
                out.append({
                    "start": s.start, "end": s.end, "text": s.text,
                    "words": [{"w": w.word, "s": w.start, "e": w.end, "p": w.probability} for w in (s.words or [])]
                })
                print(f"  [transcribe] {s.end:7.1f}s / {info.duration:.0f}s ({time.time()-t0:.0f}s)", flush=True)
            res = {"model": model_name, "device": device, "duration": info.duration, "segments": out}
            out_json.write_text(json.dumps(res, ensure_ascii=False), "utf-8")
            return res
        except Exception as e:
            print(f"[transcribe] Falhou {model_name}/{device}: {e}", flush=True)
    raise RuntimeError("Não foi possível transcrever o áudio com faster-whisper.")

def norm(w):
    w = unicodedata.normalize("NFKD", w.lower())
    w = "".join(c for c in w if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", w)

def expand_pt(tok):
    t = tok.strip().lower()
    out, tail = [], []
    if "%" in t:
        tail.append("por")
    if "$" in t:
        tail.append("reais")
    t = t.replace(",", "").replace("$", "").replace("%", "")
    m = re.fullmatch(r"(\d+)(?:\.(\d+))?", t)
    if not m:
        n = norm(tok)
        return ([n] if n else []) + tail
    whole, dec = int(m.group(1)), m.group(2)
    out += num_words_pt(whole)
    if dec:
        out += ["virgula"] + [num_words_pt(int(d))[0] for d in dec]
    return out + tail

def main():
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import atualizador
        atualizador.check_remote(auto_apply=False)
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta", required=True, help="Pasta onde estão o áudio e o roteiro")
    ap.add_argument("--idioma", default="pt", help="Código do idioma (padrão: pt)")
    args = ap.parse_args()

    base = Path(args.pasta).resolve()
    work = base / "trabalho"
    data = work / "data"
    data.mkdir(parents=True, exist_ok=True)

    # Auto-detect audio and script files
    audios = [p for p in base.iterdir() if p.is_file() and p.suffix.lower() in (".mp3", ".wav", ".m4a") and "verify" not in p.name.lower()]
    txts = [p for p in base.iterdir() if p.is_file() and p.suffix.lower() == ".txt"]
    if not audios or not txts:
        sys.exit(f"[erro] Não encontrei áudio (.mp3/.wav) ou roteiro (.txt) em {base}")
    audio_file = sorted(audios)[0]
    txt_file = sorted(txts)[0]
    print(f"[input] Áudio: {audio_file.name} | Roteiro: {txt_file.name}", flush=True)

    wav16 = data / "audio16k.wav"
    if not wav16.exists():
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(audio_file), "-ac", "1", "-ar", "16000", str(wav16)], check=True)

    raw = transcribe_audio(wav16, data / "whisper_raw.json", args.idioma)
    FPS = 30
    DUR_S = float(raw["duration"])
    DUR_F = round(DUR_S * FPS)

    meta = {"durationInFrames": DUR_F, "durationSec": round(DUR_S, 2), "audioDuration": round(DUR_S, 2), "fps": FPS, "audioFile": str(audio_file)}
    (data / "source_meta.json").write_text(json.dumps(meta, indent=1), "utf-8")

    raw_lines = [l.strip() for l in txt_file.read_text("utf-8").splitlines() if l.strip()]
    titulo = raw_lines[0]
    paras = raw_lines[1:] if len(raw_lines) > 1 else raw_lines

    fr = lambda s: max(0, min(DUR_F, round(s * FPS)))
    words = [w for s in raw.get("segments") or [] for w in (s.get("words") or [])]
    wtok, w_of = [], []
    for wi, w in enumerate(words):
        for t in expand_pt(w["w"]):
            wtok.append(t)
            w_of.append(wi)

    sentences, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.?!]\s*$", w["w"]):
            sentences.append(cur); cur = []
    if cur:
        sentences.append(cur)
    out_s = []
    for i, ws in enumerate(sentences):
        out_s.append({"id": f"s{i + 1:04d}", "text": "".join(w["w"] for w in ws).strip(),
                      "startSec": ws[0]["s"], "endSec": ws[-1]["e"],
                      "words": [{"w": w["w"].strip(), "s": w["s"], "e": w["e"]} for w in ws]})
    for i, s in enumerate(out_s):
        s["startFrame"] = 0 if i == 0 else out_s[i - 1]["endFrame"]
        nxt = out_s[i + 1]["startSec"] if i + 1 < len(out_s) else meta["audioDuration"]
        s["endFrame"] = fr((s["endSec"] + nxt) / 2) if i + 1 < len(out_s) else DUR_F
        s["endFrame"] = max(s["endFrame"], s["startFrame"] + 1)

    ptok, pidx = [], []
    SEP = re.compile("[" + chr(45) + chr(0x2013) + chr(0x2014) + chr(47) + "]")
    for i, p in enumerate(paras):
        for bruto in p.split():
            for t in SEP.split(bruto):
                n = norm(t)
                if n:
                    ptok.append(n); pidx.append(i)

    sm = difflib.SequenceMatcher(None, ptok, wtok, autojunk=False)
    map_s2w = {a + k: b + k for a, b, n in sm.get_matching_blocks() for k in range(n)}

    out_p = []
    for i, p in enumerate(paras):
        ks = [k for k, pi in enumerate(pidx) if pi == i and k in map_s2w]
        if not ks:
            out_p.append({"id": f"p{i:02d}", "text": p, "startSec": None, "endSec": None}); continue
        out_p.append({"id": f"p{i:02d}", "text": p, "startSec": words[w_of[map_s2w[ks[0]]]]["s"],
                      "endSec": words[w_of[map_s2w[ks[-1]]]]["e"], "matched": len(ks),
                      "tokens": sum(1 for pi in pidx if pi == i)})

    for i, p in enumerate(out_p):
        if p.get("startSec") is None:
            ant = next((out_p[k]["endSec"] for k in range(i - 1, -1, -1) if out_p[k].get("endSec") is not None), 0.0)
            prox = next((out_p[k]["startSec"] for k in range(i + 1, len(out_p)) if out_p[k].get("startSec") is not None), DUR_S)
            p["startSec"], p["endSec"] = ant, max(ant, prox)

    for i, p in enumerate(out_p):
        p["startFrame"] = 0 if i == 0 else out_p[i - 1]["endFrame"]
        p["endFrame"] = fr((p["endSec"] + out_p[i + 1]["startSec"]) / 2) if i + 1 < len(out_p) else DUR_F
        if p["endFrame"] <= p["startFrame"]:
            p["endFrame"] = p["startFrame"] + 1

    (data / "master_transcript.json").write_text(json.dumps(
        {"fps": FPS, "durationInFrames": DUR_F, "title": titulo, "sentences": out_s, "paragraphs": out_p},
        ensure_ascii=False, indent=1), "utf-8")

    print(f"[ALINHAMENTO OK] Título: {titulo}")
    print(f"Duração: {DUR_S:.2f}s ({DUR_F} quadros) | Parágrafos: {len(out_p)} | Casamento: {100*len(map_s2w)/max(1,len(ptok)):.1f}%")

if __name__ == "__main__":
    main()
