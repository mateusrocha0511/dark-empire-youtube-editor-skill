"""Analisador Dinâmico de Roteiro e Vídeo (Anti-Conteúdo Repetitivo / Genérico).

Lê `trabalho/data/master_transcript.json` e `source_meta.json`, analisa:
- Duração total do vídeo e ritmo de fala (palavras/minuto, duração por parágrafo);
- Entidades, números, anos, porcentagens, comparações e locais reais citados no roteiro;
- Presença ou ausência de CTA/pergunta no roteiro;
- Histórico dos últimos perfis visuais usados (`~/.dark_empire_historico.json`) para NUNCA repetir
  o mesmo layout de chamadas, paleta, estilo de capítulo ou modelo de miniatura em vídeos seguidos.

Gera `trabalho/data/perfil_dinamico.json` com as chamadas personalizadas para ESTE vídeo.
"""
import argparse, hashlib, json, re, time
from pathlib import Path

HISTORICO_FILE = Path.home() / ".dark_empire_historico.json"

THEMES = [
    {
        "id": "dossie_ambar",
        "nome": "Dossiê Técnico Âmbar",
        "bg_dark": [7, 11, 18],
        "bg_elev": [15, 22, 34],
        "accent": [244, 182, 63],
        "secondary": [79, 195, 217],
        "danger": [228, 87, 61],
        "chapter_style": "left_bar",
        "thumb_style": "top_left_gold",
    },
    {
        "id": "investigacao_carmesim",
        "nome": "Investigação Industrial Carmesim",
        "bg_dark": [14, 10, 12],
        "bg_elev": [26, 18, 22],
        "accent": [235, 87, 87],
        "secondary": [242, 201, 76],
        "danger": [255, 120, 70],
        "chapter_style": "top_pill",
        "thumb_style": "bottom_banner",
    },
    {
        "id": "engenharia_ciano",
        "nome": "Blueprint Engenharia Ciano",
        "bg_dark": [6, 15, 24],
        "bg_elev": [12, 27, 42],
        "accent": [56, 189, 248],
        "secondary": [250, 204, 21],
        "danger": [244, 63, 94],
        "chapter_style": "blueprint_tag",
        "thumb_style": "top_right_impact",
    },
    {
        "id": "arquivo_editorial",
        "nome": "Arquivo Editorial Creme & Grafite",
        "bg_dark": [16, 16, 15],
        "bg_elev": [28, 27, 25],
        "accent": [217, 179, 108],
        "secondary": [134, 197, 156],
        "danger": [209, 73, 59],
        "chapter_style": "editorial_stamp",
        "thumb_style": "left_vertical_bar",
    },
]

# Padrões para detectar que tipo de conteúdo existe em cada parágrafo
RE_NUM = re.compile(r"\b\d+(?:[.,]\d+)?%?\b|\b(mil|milh[õo]es|bilh[õo]es|por cento|anos?|km|horas?)\b", re.I)
RE_COMP = re.compile(r"\b(contra|versus|vs\.?|enquanto|comparar|diferen[çc]a|mais barato|mais caro|maior|menor|supera|ultrapassou)\b", re.I)
RE_LOC = re.compile(r"\b(em|no|na|de)\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]+(?:\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ][a-záéíóúâêôãõç]+)?")
RE_HIST = re.compile(r"\b(19\d\d|20[0-2]\d|décadas?|anos atrás|fundou|em \d{4})\b", re.I)
RE_TECH = re.compile(r"\b(motor|bateria|chip|válvula|cilindro|pistão|software|sistema|processo|fábrica|eficiência|pressão)\b", re.I)
RE_CTA = re.compile(r"\b(comenta|comentários|inscreva|compartilh|o que você acha|conta aqui|deixe seu)\b", re.I)

def load_history():
    if HISTORICO_FILE.exists():
        try:
            return json.loads(HISTORICO_FILE.read_text("utf-8"))
        except Exception:
            pass
    return {"ultimos_temas": [], "ultimos_videos": []}

def save_history(hist, theme_id, title):
    hist["ultimos_temas"] = ([theme_id] + [t for t in hist.get("ultimos_temas", []) if t != theme_id])[:4]
    hist["ultimos_videos"] = ([{"titulo": title, "tema": theme_id, "em": time.strftime("%Y-%m-%d %H:%M")}]
                              + hist.get("ultimos_videos", []))[:15]
    try:
        HISTORICO_FILE.write_text(json.dumps(hist, ensure_ascii=False, indent=2), "utf-8")
    except Exception:
        pass

def pick_theme(hist, title):
    last_themes = hist.get("ultimos_temas", [])
    # Evita repetir o tema mais recente (e tenta pegar um dos menos usados recentemente)
    candidates = [t for t in THEMES if not last_themes or t["id"] != last_themes[0]]
    seed = int(hashlib.md5(title.encode("utf-8")).hexdigest()[:8], 16)
    # Desempate determinístico porém diferente a cada vídeo
    for offset in range(len(candidates)):
        chosen = candidates[(seed + offset) % len(candidates)]
        if chosen["id"] not in last_themes[:2]:
            return chosen
    return candidates[seed % len(candidates)]

def classify_paragraph(p, idx, total_p):
    txt = p["text"]
    dur = (p["endFrame"] - p["startFrame"]) / 30.0
    words = len(txt.split())
    wpm = (words / max(1.0, dur)) * 60.0

    has_num = len(RE_NUM.findall(txt)) >= 2
    has_comp = bool(RE_COMP.search(txt))
    has_loc = len(RE_LOC.findall(txt)) >= 2
    has_hist = bool(RE_HIST.search(txt))
    has_tech = bool(RE_TECH.search(txt))
    has_cta = bool(RE_CTA.search(txt))

    # Fase narrativa dinâmica para variar o ritmo de corte (Regra dos 4s mantida: tudo <= 4.0s)
    if idx == 0:
        fase, cut_target = "gancho", 2.7
    elif idx >= total_p - 2:
        fase, cut_target = "fecho", 3.6
    elif has_comp or (0.55 <= idx / max(1, total_p) <= 0.85 and has_num):
        fase, cut_target = "climax", 2.9
    else:
        fase, cut_target = "exposicao", 3.5

    # Sugestão de tipo de chamada visual apenas se o parágrafo realmente pedir
    suggested_call = None
    if dur >= 10.0:
        if idx == 0:
            suggested_call = "dossie_abertura"
        elif has_loc and idx < total_p - 2:
            suggested_call = "mapa_rota"
        elif has_comp and has_num:
            suggested_call = "barras_comparativas"
        elif has_hist and has_num:
            suggested_call = "linha_do_tempo"
        elif has_tech and not has_num:
            suggested_call = "planta_tecnica"
        elif has_comp:
            suggested_call = "comparacao_papel"
        elif has_num:
            suggested_call = "painel_odometro"
        elif idx >= total_p - 4 and not has_cta:
            suggested_call = "veredito_colunas"

    return {
        "p_id": p["id"],
        "dur_s": round(dur, 2),
        "wpm": round(wpm, 1),
        "fase": fase,
        "cut_target_s": cut_target,
        "has_numbers": has_num,
        "has_comparison": has_comp,
        "has_location": has_loc,
        "has_history": has_hist,
        "has_tech": has_tech,
        "has_cta_in_script": has_cta,
        "suggested_call": suggested_call,
    }

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasta", required=True)
    args = ap.parse_args()

    base = Path(args.pasta).resolve()
    data = base / "trabalho" / "data"
    tr = json.loads((data / "master_transcript.json").read_text("utf-8"))
    paras = tr["paragraphs"]
    dur_total_s = tr["durationInFrames"] / float(tr.get("fps", 30))

    hist = load_history()
    theme = pick_theme(hist, tr["title"])

    # Calcula quantas chamadas/peças animadas realmente cabem no vídeo sem poluir nem repetir
    # (~1 peça a cada 55-75s, adaptando à duração real do vídeo)
    ideal_cards = max(3, min(14, round(dur_total_s / 60.0)))
    ideal_chapters = max(4, min(12, round(dur_total_s / 62.0)))

    analyses = [classify_paragraph(p, i, len(paras)) for i, p in enumerate(paras)]

    # Seleciona as chamadas espaçadas (nunca duas seguidas!) e sem repetir o mesmo tipo em sequência
    selected_calls = []
    last_call_idx = -3
    used_types = []
    for i, a in enumerate(analyses):
        if a["suggested_call"] and (i - last_call_idx >= 2):
            ctype = a["suggested_call"]
            if used_types and used_types[-1] == ctype:
                ctype = "checklist_arquivo" if ctype != "checklist_arquivo" else "ficha_tecnica"
            selected_calls.append({"p_index": i, "p_id": a["p_id"], "tipo": ctype, "dur_s": a["dur_s"]})
            used_types.append(ctype)
            last_call_idx = i
            if len(selected_calls) >= ideal_cards:
                break

    # Verifica se o próprio roteiro já tem CTA no final ou se precisa apenas de chamada visual contextual
    script_has_cta = any(a["has_cta_in_script"] for a in analyses[-3:])

    perfil = {
        "titulo": tr["title"],
        "duracao_s": round(dur_total_s, 2),
        "total_paragrafos": len(paras),
        "tema_visual": theme,
        "meta_pecas_animadas": ideal_cards,
        "meta_capitulos": ideal_chapters,
        "roteiro_ja_tem_cta": script_has_cta,
        "estrategia_anti_repeticao": {
            "paleta_escolhida": theme["id"],
            "estilo_capitulo": theme["chapter_style"],
            "estilo_miniatura": theme["thumb_style"],
            "ritmo_variavel_por_fase": {"gancho": "2.7s", "exposicao": "3.5s", "climax": "2.9s", "fecho": "3.6s"},
            "chamadas_selecionadas": selected_calls,
        },
        "paragrafos": analyses,
    }

    out_path = data / "perfil_dinamico.json"
    out_path.write_text(json.dumps(perfil, ensure_ascii=False, indent=2), "utf-8")
    save_history(hist, theme["id"], tr["title"])

    print(f"[PERFIL DINÂMICO GERADO] {out_path}", flush=True)
    print(f"  Tema visual único deste vídeo: {theme['nome']} ({theme['id']})", flush=True)
    print(f"  Estilo de capítulo: {theme['chapter_style']} | Estilo de miniatura: {theme['thumb_style']}", flush=True)
    print(f"  Duração: {dur_total_s/60:.1f} min -> {ideal_chapters} capítulos, {len(selected_calls)}/{ideal_cards} chamadas visuais contextuais", flush=True)
    for sc in selected_calls:
        print(f"    - {sc['p_id']} -> {sc['tipo']}", flush=True)

if __name__ == "__main__":
    main()
