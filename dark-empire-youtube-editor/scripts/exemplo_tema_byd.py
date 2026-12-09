import json, math, os, re, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

BASE = Path(r"C:\Users\user\Desktop\EDIÇÃO TESTE\VIDEO TESTE")
WORK = BASE / "trabalho"
DATA = WORK / "data"
CARDS_DIR = WORK / "assets" / "cards_mp4"
CLIPS_1080 = WORK / "assets" / "clips_1080"
CHAP_OVERLAYS = WORK / "assets" / "chapters_png"
for d in (CARDS_DIR, CLIPS_1080, CHAP_OVERLAYS):
    d.mkdir(parents=True, exist_ok=True)

FONTS_DIR = Path(__file__).resolve().parent.parent / "resources" / "fonts"
FONT_ANTON = str(FONTS_DIR / "Anton.ttf")
FONT_BEBAS = str(FONTS_DIR / "BebasNeue.ttf")
FONT_MONO = str(FONTS_DIR / "ShareTechMono-Regular.ttf")
FONT_ARCHIVO = str(FONTS_DIR / "ArchivoBlack.ttf")
FONT_SANS = r"C:\Windows\Fonts\segoeuib.ttf"
FONT_SANS_REG = r"C:\Windows\Fonts\segoeui.ttf"

FPS = 30
W, H = 1920, 1080

# Dark Empire design tokens
BG_DARK = (7, 11, 18)
BG_ELEV = (15, 22, 34)
LINE_COL = (34, 48, 68)
AMBER = (244, 182, 63)
COOL = (79, 195, 217)
DANGER = (228, 87, 61)
GREEN = (72, 199, 142)
TEXT_MAIN = (238, 242, 246)
TEXT_DIM = (140, 153, 168)
PAPEL = (239, 231, 214)
TINTA = (26, 23, 20)

def fnt(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()

def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3

def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return 3 * t * t - 2 * t * t * t

# Paragraph -> (primary_tag, secondary_tag)
PARA_TAGS = [
    ("motor_bancada", "japao_car"),       # p00
    ("estrada_br", "posto_br"),           # p01
    ("oficina_mec", "motor_bancada"),     # p02
    ("fabrica_br", "estrada_br"),         # p03
    ("camacari_ba", "byd_suv"),           # p04
    ("oficina_mec", "lojista_usados"),    # p05
    ("byd_suv", "motor_bancada"),         # p06
    ("pistao_anel", "cabecote_valv"),     # p07
    ("posto_br", "estrada_br"),           # p08
    ("cabecote_valv", "motor_bancada"),   # p09
    ("cabecote_valv", "retifica_mic"),    # p10
    ("motor_classico", "oficina_mec"),    # p11
    ("motor_bancada", "pistao_anel"),     # p12
    ("retifica_mic", "oficina_mec"),      # p13
    ("farley_us", "byd_car"),             # p14
    ("ubs_banco", "byd_car"),             # p15
    ("bateria_blade", "chip_motor"),      # p16
    ("byd_suv", "chip_motor"),            # p17
    ("painel_odom", "byd_suv"),           # p18
    ("bloco_bronzina", "retifica_mic"),   # p19
    ("wang_shenzhen", "bateria_cel"),     # p20
    ("bateria_cel", "japao_car"),         # p21
    ("japao_car", "byd_car"),             # p22
    ("buffett", "camacari_ba"),           # p23
    ("motor_bancada", "painel_odom"),     # p24
    ("scanner_obd", "oficina_mec"),       # p25
    ("chip_motor", "motor_bancada"),      # p26
    ("lojista_usados", "byd_suv"),        # p27
    ("motor_bancada", "retifica_mic"),    # p28
    ("japao_car", "oficina_mec"),         # p29
    ("estrada_br", "byd_suv"),            # p30
    ("byd_car", "gwm_car"),               # p31
]

CHAPTERS = {
    0:  ("CAPÍTULO 01", "A DESMONTAGEM SECRETA", "TÓQUIO · JAPÃO · 2023"),
    2:  ("CAPÍTULO 02", "80 MIL KM NO BRASIL", "BANCADA MECÂNICA · ESTRADA REAL"),
    4:  ("CAPÍTULO 03", "A TROCA DE GUARDA", "CAMAÇARI (BA) & IRACEMÁPOLIS (SP)"),
    6:  ("CAPÍTULO 04", "43% DE EFICIÊNCIA TÉRMICA", "MOTOR 1.5 HÍBRIDO NO LIMITE"),
    9:  ("CAPÍTULO 05", "CABEÇOTE, VÁLVULAS E ETANOL", "POR DENTRO DA CÂMARA DE COMBUSTÃO"),
    14: ("CAPÍTULO 06", "O SUSTO NO OCIDENTE", "ESTADOS UNIDOS · RELATÓRIO UBS"),
    17: ("CAPÍTULO 07", "O SEGREDO DO HÍBRIDO", "MOTOR ELÉTRICO vs. HODÔMETRO"),
    20: ("CAPÍTULO 08", "A HISTÓRIA DE WANG CHUANFU", "SHENZHEN · 1995 A 2023"),
    25: ("CAPÍTULO 09", "A CONTA DOS 200 MIL KM", "PEÇAS, SCANNER E DESVALORIZAÇÃO"),
    28: ("CAPÍTULO 10", "O VEREDITO DA BANCADA", "ENGENHARIA REAL · SEM MILAGRE"),
}

def make_chapter_overlay(idx, num_txt, title_txt, loc_txt):
    """Creates a crisp 1920x1080 RGBA PNG overlay for a chapter header (lower-left documentary card)."""
    out = CHAP_OVERLAYS / f"chap_{idx:02d}.png"
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Dark translucent card at bottom-left
    x0, y0, x1, y1 = 80, 770, 1080, 965
    d.rounded_rectangle([x0+6, y0+8, x1+6, y1+8], radius=10, fill=(0, 0, 0, 160))
    d.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=(10, 15, 24, 235), outline=(244, 182, 63, 220), width=2)
    # Left amber accent bar
    d.rounded_rectangle([x0, y0, x0+12, y1], radius=4, fill=AMBER + (255,))
    # Kicker pill
    f_mono = fnt(FONT_MONO, 24)
    f_title = fnt(FONT_ANTON, 54)
    f_loc = fnt(FONT_MONO, 25)
    d.text((x0 + 34, y0 + 20), f"{num_txt}  //  {loc_txt}", font=f_mono, fill=AMBER + (255,))
    d.text((x0 + 34, y0 + 58), title_txt, font=f_title, fill=TEXT_MAIN + (255,))
    d.line([(x0 + 34, y0 + 135), (x1 - 40, y0 + 135)], fill=LINE_COL + (255,), width=2)
    d.text((x0 + 34, y0 + 148), "DOSSIÊ TÉCNICO · ENGENHARIA AUTOMOTIVA", font=fnt(FONT_MONO, 20), fill=TEXT_DIM + (255,))
    im.save(out, "PNG")
    return str(out)

def load_bg_photo(photos_by_tag, tag, fallback_photo):
    lst = photos_by_tag.get(tag) or []
    p = lst[0]["file_1080"] if lst else fallback_photo
    im = Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS)
    return im

def darkened_bg(im, brightness=0.22, blur=10, tint=AMBER):
    dark = ImageEnhance.Brightness(im.filter(ImageFilter.GaussianBlur(blur))).enhance(brightness)
    overlay = Image.new("RGB", (W, H), BG_DARK)
    base = Image.blend(dark, overlay, 0.45)
    draw = ImageDraw.Draw(base)
    # Subtle grid lines (Dark Empire technical dossier aesthetic)
    for gx in range(120, W, 160):
        draw.line([(gx, 0), (gx, H)], fill=(18, 27, 40), width=1)
    for gy in range(90, H, 160):
        draw.line([(0, gy), (W, gy)], fill=(18, 27, 40), width=1)
    # Top and bottom cinematic accent rule
    draw.rectangle([0, 0, W, 6], fill=tint)
    return base

def pipe_frames_to_mp4(out_mp4, num_frames, draw_frame_fn):
    cmd = [
        "ffmpeg", "-hide_banner", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
        "-profile:v", "high", "-level", "4.0", "-pix_fmt", "yuvj420p",
        "-color_range", "pc", "-colorspace", "bt470bg", "-video_track_timescale", "90000",
        "-an", str(out_mp4)
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(num_frames):
        im = draw_frame_fn(f, num_frames)
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"Failed rendering card {out_mp4}")

def render_all_11_cards(photos_by_tag, fallback_photo):
    """Renders 11 animated 1080p30 MP4 documentary cards/animations in Dark Empire style."""
    cards = {}

    # 1. p00: Dossier Report Card - Japão 2023 (Toyota, Honda, Nissan)
    def card_p00():
        out = CARDS_DIR / "card_01_p00.mp4"
        n_frames = 165 # 5.5s
        bg0 = load_bg_photo(photos_by_tag, "japao_car", fallback_photo)
        photo_in = load_bg_photo(photos_by_tag, "motor_bancada", fallback_photo).resize((680, 420), Image.LANCZOS)
        photo_gray = ImageEnhance.Contrast(photo_in.convert("L").convert("RGB")).enhance(1.12)
        base = darkened_bg(bg0, 0.25, 12, AMBER)
        f_kicker = fnt(FONT_MONO, 28)
        f_title = fnt(FONT_ANTON, 66)
        f_mono = fnt(FONT_MONO, 28)
        f_stamp = fnt(FONT_ARCHIVO, 34)

        def frame_fn(f, total):
            im = base.copy()
            d = ImageDraw.Draw(im)
            p1 = ease_out_cubic(f / 18.0)
            # Header
            d.text((130, 75), "RELATÓRIO CONFIDENCIAL // TÓQUIO · 2023", font=f_kicker, fill=AMBER)
            d.text((130, 118), "DESMONTAGEM ATÉ O ÚLTIMO PARAFUSO", font=f_title, fill=TEXT_MAIN)
            d.line([(130, 210), (130 + int(1660 * p1), 210)], fill=AMBER, width=4)

            # Left Dossier Paper Polaroid
            ox = int((1.0 - p1) * -120)
            px, py = 130 + ox, 255
            d.rectangle([px+10, py+12, px+720+10, py+540+12], fill=(0, 0, 0))
            d.rectangle([px, py, px+720, py+540], fill=PAPEL, outline=(180, 170, 150), width=2)
            im.paste(photo_gray, (px+20, py+20))
            d.text((px+35, py+460), "EXEMPLAR 001 · ENGENHARIA REVERSA", font=f_mono, fill=TINTA)

            # Right Evidence Specs
            items = [
                (15, "ORIGEM DO ESTUDO", "MAIOR EDITORA TÉCNICA DO JAPÃO"),
                (38, "DOCUMENTO GERADO", "CENTENAS DE PÁGINAS · MILHARES DE US$"),
                (62, "COMPRADORES OFICIAIS", "ENGENHEIROS DA TOYOTA · HONDA · NISSAN"),
                (90, "PONTO CEGO DO TESTE", "CARRO 0 KM (SEM ESTRADA E SEM ETANOL)"),
            ]
            for start_f, rot, val in items:
                if f >= start_f:
                    tp = ease_out_cubic((f - start_f) / 15.0)
                    ix = 910 + int((1.0 - tp) * 80)
                    idx = items.index((start_f, rot, val))
                    iy = 260 + idx * 135
                    col_box = DANGER if idx == 3 else AMBER
                    d.rounded_rectangle([ix, iy, ix+880, iy+115], radius=8, fill=BG_ELEV, outline=col_box, width=2)
                    d.rectangle([ix, iy, ix+10, iy+115], fill=col_box)
                    d.text((ix+28, iy+16), rot, font=fnt(FONT_MONO, 23), fill=TEXT_DIM)
                    d.text((ix+28, iy+48), val, font=fnt(FONT_ANTON, 38), fill=TEXT_MAIN if idx < 3 else AMBER)
            if f >= 105:
                d.rounded_rectangle([180, 700, 560, 765], radius=6, fill=(190, 40, 35), outline=(255,255,255), width=2)
                d.text((205, 712), "CARRO ZERO QUILÔMETRO", font=f_stamp, fill=(255, 255, 255))
            return im

        pipe_frames_to_mp4(out, n_frames, frame_fn)
        return str(out), n_frames

    # 2. p02: Ficha de Bancada Brasil - 80.000 km
    def card_p02():
        out = CARDS_DIR / "card_02_p02.mp4"
        n_frames = 150 # 5.0s
        bg0 = load_bg_photo(photos_by_tag, "oficina_mec", fallback_photo)
        eng_im = load_bg_photo(photos_by_tag, "motor_bancada", fallback_photo).resize((640, 480), Image.LANCZOS)
        base = darkened_bg(bg0, 0.22, 10, AMBER)
        def frame_fn(f, total):
            im = base.copy()
            d = ImageDraw.Draw(im)
            p = ease_out_cubic(f / 16.0)
            # Cream Dossier File folder centered
            cx, cy, cw, ch = 160, 120 + int((1-p)*60), 1600, 840
            d.rectangle([cx+14, cy+16, cx+cw+14, cy+ch+16], fill=(4, 6, 10))
            d.rectangle([cx, cy, cx+cw, cy+ch], fill=PAPEL, outline=(160, 148, 130), width=3)
            d.rectangle([cx, cy, cx+cw, cy+76], fill=(28, 25, 22))
            d.text((cx+36, cy+20), "LAUDO DE BANCADA // MECÂNICOS BRASILEIROS · TESTE REAL", font=fnt(FONT_MONO, 30), fill=AMBER)
            im.paste(eng_im, (cx+45, cy+120))
            d.rectangle([cx+45, cy+120, cx+45+640, cy+120+480], outline=TINTA, width=3)
            d.text((cx+45, cy+620), "AMOSTRA: MOTOR 1.5 HÍBRIDO ABERTO PEÇA POR PEÇA", font=fnt(FONT_MONO, 24), fill=TINTA)

            fields = [
                (10, "QUILOMETRAGEM REAL", "80.000 KM RODADOS NO BRASIL"),
                (30, "CONDIÇÃO DE USO", "ASFALTO, BURACO, CALOR E TRÂNSITO"),
                (52, "COMBUSTÍVEL", "GASOLINA BRASILEIRA + MISTURA DE ETANOL"),
                (75, "OBJETIVO DA BANCADA", "RESPONDER O QUE O JAPÃO NÃO VIU"),
            ]
            for sf, k, v in fields:
                if f >= sf:
                    idx = fields.index((sf, k, v))
                    fy = cy + 120 + idx * 145
                    d.text((cx+740, fy), k, font=fnt(FONT_MONO, 24), fill=(110, 95, 78))
                    d.text((cx+740, fy+32), v, font=fnt(FONT_ANTON, 42), fill=(185, 42, 32) if idx == 0 else TINTA)
                    d.line([(cx+740, fy+100), (cx+1540, fy+100)], fill=(195, 185, 168), width=2)
            if f >= 90:
                d.rounded_rectangle([cx+45, cy+690, cx+685, cy+775], radius=6, fill=(185, 42, 32))
                d.text((cx+95, cy+710), "DESMONTAGEM COMPLETA · 80.000 KM", font=fnt(FONT_ANTON, 38), fill=(255,255,255))
            return im
        pipe_frames_to_mp4(out, n_frames, frame_fn)
        return str(out), n_frames

    # 3. p03: Painel Indústria Automotiva Brasil (2 milhões / 50 anos)
    def card_p03():
        out = CARDS_DIR / "card_03_p03.mp4"
        n_frames = 150 # 5.0s
        bg0 = load_bg_photo(photos_by_tag, "fabrica_br", fallback_photo)
        base = darkened_bg(bg0, 0.20, 12, COOL)
        def frame_fn(f, total):
            im = base.copy()
            d = ImageDraw.Draw(im)
            p = ease_out_cubic(f / 18.0)
            d.text((140, 80), "POTÊNCIA AUTOMOTIVA // MERCADO BRASILEIRO", font=fnt(FONT_MONO, 28), fill=COOL)
            d.text((140, 125), "50 ANOS DAS MESMAS GIGANTES NO BRASIL", font=fnt(FONT_ANTON, 68), fill=TEXT_MAIN)
            d.line([(140, 220), (140 + int(1640 * p), 220)], fill=COOL, width=5)

            # Big odometer style number on left
            cnt = int(2000000 * ease_out_cubic(min(1.0, f / 35.0)))
            s_cnt = f"{cnt:,}".replace(",", ".")
            d.rounded_rectangle([140, 270, 920, 620], radius=14, fill=BG_ELEV, outline=AMBER, width=3)
            d.text((180, 305), "PRODUÇÃO ANUAL NAS FÁBRICAS DO BRASIL", font=fnt(FONT_MONO, 26), fill=TEXT_DIM)
            d.text((180, 355), f"+{s_cnt}", font=fnt(FONT_ANTON, 118), fill=AMBER)
            d.text((180, 515), "VEÍCULOS MONTADOS POR ANO", font=fnt(FONT_ANTON, 42), fill=TEXT_MAIN)

            # Right box: 50 years traditional brands
            if f >= 25:
                d.rounded_rectangle([970, 270, 1780, 620], radius=14, fill=BG_ELEV, outline=COOL, width=3)
                d.text((1010, 305), "DOMÍNIO HISTÓRICO", font=fnt(FONT_MONO, 26), fill=TEXT_DIM)
                d.text((1010, 355), "50 ANOS", font=fnt(FONT_ANTON, 110), fill=COOL)
                d.text((1010, 515), "VW · FIAT · CHEVROLET · FORD", font=fnt(FONT_ANTON, 44), fill=TEXT_MAIN)

            if f >= 55:
                d.rounded_rectangle([140, 670, 1780, 820], radius=12, fill=(20, 30, 46), outline=LINE_COL, width=2)
                d.text((180, 718), "UM DOS MAIORES FABRICANTES DE CARROS DO PLANETA — ATÉ A VIRADA DE 2021",
                       font=fnt(FONT_ANTON, 44), fill=TEXT_MAIN)
            return im
        pipe_frames_to_mp4(out, n_frames, frame_fn)
        return str(out), n_frames

    # 4. p04: Mapa de Rota (Camaçari BA - BYD & Iracemápolis SP - GWM)
    def card_p04():
        out = CARDS_DIR / "card_04_p04.mp4"
        n_frames = 180 # 6.0s
        bg0 = load_bg_photo(photos_by_tag, "camacari_ba", fallback_photo)
        base = darkened_bg(bg0, 0.18, 12, AMBER)
        # Simplified Brazil coastline/silhouette polygon in screen space (center-left)
        br_poly = [
            (380, 260), (540, 230), (700, 270), (830, 340), (920, 420),
            (890, 550), (800, 670), (730, 790), (650, 900), (580, 860),
            (540, 740), (430, 640), (310, 530), (260, 410), (320, 310)
        ]
        camacari_pt = (875, 455)     # Bahia
        iracemapolis_pt = (745, 710) # Interior SP

        def frame_fn(f, total):
            im = base.copy()
            d = ImageDraw.Draw(im)
            d.text((130, 70), "GEOGRAFIA INDUSTRIAL // ONDE A FORD FECHOU, A CHINA ABRIU", font=fnt(FONT_MONO, 28), fill=AMBER)
            d.text((130, 115), "CAMAÇARI (BA) E IRACEMÁPOLIS (SP)", font=fnt(FONT_ANTON, 66), fill=TEXT_MAIN)

            # Draw Brazil map silhouette
            d.polygon(br_poly, fill=(16, 28, 44), outline=COOL, width=3)
            # Animated connection line between Camaçari and Iracemápolis
            prog_line = ease_in_out(max(0.0, min(1.0, (f - 20) / 45.0)))
            if prog_line > 0:
                lx = int(camacari_pt[0] + (iracemapolis_pt[0] - camacari_pt[0]) * prog_line)
                ly = int(camacari_pt[1] + (iracemapolis_pt[1] - camacari_pt[1]) * prog_line)
                d.line([camacari_pt, (lx, ly)], fill=AMBER, width=5)

            # Pin 1: Camaçari BA
            if f >= 8:
                r = 14
                d.ellipse([camacari_pt[0]-r-6, camacari_pt[1]-r-6, camacari_pt[0]+r+6, camacari_pt[1]+r+6], outline=DANGER, width=3)
                d.ellipse([camacari_pt[0]-r, camacari_pt[1]-r, camacari_pt[0]+r, camacari_pt[1]+r], fill=AMBER)
                d.rounded_rectangle([1010, 260, 1790, 510], radius=12, fill=BG_ELEV, outline=AMBER, width=3)
                d.text((1045, 290), "2021 · CAMAÇARI · BAHIA", font=fnt(FONT_MONO, 26), fill=AMBER)
                d.text((1045, 332), "FORD FECHA A FÁBRICA", font=fnt(FONT_ANTON, 46), fill=DANGER)
                d.text((1045, 398), "BYD ASSUME O COMPLEXO INDUSTRIAL", font=fnt(FONT_ANTON, 44), fill=TEXT_MAIN)
                d.line([camacari_pt, (1010, 385)], fill=AMBER, width=2)

            # Pin 2: Iracemápolis SP
            if f >= 55:
                r = 14
                d.ellipse([iracemapolis_pt[0]-r-6, iracemapolis_pt[1]-r-6, iracemapolis_pt[0]+r+6, iracemapolis_pt[1]+r+6], outline=COOL, width=3)
                d.ellipse([iracemapolis_pt[0]-r, iracemapolis_pt[1]-r, iracemapolis_pt[0]+r, iracemapolis_pt[1]+r], fill=COOL)
                d.rounded_rectangle([1010, 560, 1790, 810], radius=12, fill=BG_ELEV, outline=COOL, width=3)
                d.text((1045, 590), "INTERIOR DE SÃO PAULO · BRASIL", font=fnt(FONT_MONO, 26), fill=COOL)
                d.text((1045, 632), "IRACEMÁPOLIS (SP)", font=fnt(FONT_ANTON, 46), fill=COOL)
                d.text((1045, 698), "OUTRA GIGANTE CHINESA: GWM INSTALADA", font=fnt(FONT_ANTON, 42), fill=TEXT_MAIN)
                d.line([iracemapolis_pt, (1010, 685)], fill=COOL, width=2)
            return im
        pipe_frames_to_mp4(out, n_frames, frame_fn)
        return str(out), n_frames

    # 5. p06: Eficiência Térmica 43% vs Motor Comum (perde 2/3 em calor)
    def card_p06():
        out = CARDS_DIR / "card_05_p06.mp4"
        n_frames = 165 # 5.5s
        bg0 = load_bg_photo(photos_by_tag, "byd_suv", fallback_photo)
        base = darkened_bg(bg0, 0.20, 12, AMBER)
        def frame_fn(f, total):
            im = base.copy()
            d = ImageDraw.Draw(im)
            d.text((140, 75), "TERMODINÂMICA // MOTOR 1.5 A GASOLINA (SUV HÍBRIDO)", font=fnt(FONT_MONO, 28), fill=AMBER)
            d.text((140, 120), "43% DE EFICIÊNCIA TÉRMICA vs. MOTOR COMUM", font=fnt(FONT_ANTON, 68), fill=TEXT_MAIN)

            # Bar 1: BYD 1.5 Hybrid (43%)
            p1 = ease_out_cubic(max(0.0, min(1.0, (f - 10) / 35.0)))
            d.rounded_rectangle([140, 260, 1780, 510], radius=12, fill=BG_ELEV, outline=GREEN, width=3)
            d.text((180, 290), "MOTOR 1.5 HÍBRIDO CHINÊS (BYD) · 80.000 KM", font=fnt(FONT_MONO, 26), fill=GREEN)
            bar_w1 = int(1150 * 0.43 * p1)
            d.rounded_rectangle([180, 350, 180 + 1150, 435], radius=8, fill=(25, 36, 52))
            if bar_w1 > 10:
                d.rounded_rectangle([180, 350, 180 + bar_w1, 435], radius=8, fill=GREEN)
            val1 = int(43 * p1)
            d.text((1380, 335), f"{val1}% EM TRABALHO", font=fnt(FONT_ANTON, 58), fill=GREEN)
            d.text((180, 455), "ALTA TAXA DE COMPRESSÃO: LEVA A MISTURA AR + COMBUSTÍVEL AO LIMITE", font=fnt(FONT_MONO, 24), fill=TEXT_MAIN)

            # Bar 2: Motor Comum (perde 2/3 em calor -> ~33% trabalho, ~67% calor)
            if f >= 40:
                p2 = ease_out_cubic(max(0.0, min(1.0, (f - 40) / 35.0)))
                d.rounded_rectangle([140, 555, 1780, 805], radius=12, fill=BG_ELEV, outline=DANGER, width=3)
                d.text((180, 585), "MOTOR A COMBUSTÃO TRADICIONAL (COMPARATIVO)", font=fnt(FONT_MONO, 26), fill=DANGER)
                d.rounded_rectangle([180, 645, 180 + 1150, 730], radius=8, fill=(25, 36, 52))
                loss_w = int(1150 * 0.67 * p2)
                if loss_w > 10:
                    d.rounded_rectangle([180, 645, 180 + loss_w, 730], radius=8, fill=DANGER)
                d.text((1380, 630), "2/3 PERDIDOS", font=fnt(FONT_ANTON, 58), fill=DANGER)
                d.text((180, 750), "CERCA DE DOIS TERÇOS DA GASOLINA SÃO JOGADOS FORA EM FORMA DE CALOR", font=fnt(FONT_MONO, 24), fill=TEXT_MAIN)
            return im
        pipe_frames_to_mp4(out, n_frames, frame_fn)
        return str(out), n_frames

    # 6. p10: Planta Técnica / Raio-X Cabeçote e Válvulas
    def card_p10():
        out = CARDS_DIR / "card_06_p10.mp4"
        n_frames = 150 # 5.0s
        head_im = load_bg_photo(photos_by_tag, "cabecote_valv", fallback_photo)
        # Blueprint style cyan/navy tint over real cylinder head photo
        gray = head_im.convert("L")
        bp = Image.merge("RGB", (
            gray.point(lambda x: int(x * 0.12)),
            gray.point(lambda x: int(x * 0.32)),
            gray.point(lambda x: int(x * 0.52)),
        ))
        draw_bp = ImageDraw.Draw(bp)
        for gx in range(80, W, 80):
            draw_bp.line([(gx, 0), (gx, H)], fill=(25, 55, 85), width=1)
        for gy in range(80, H, 80):
            draw_bp.line([(0, gy), (W, gy)], fill=(25, 55, 85), width=1)
        draw_bp.rectangle([40, 40, W-40, H-40], outline=COOL, width=3)

        def frame_fn(f, total):
            im = bp.copy()
            d = ImageDraw.Draw(im)
            d.text((90, 70), "PLANTA TÉCNICA // INSPEÇÃO DO CABEÇOTE · 1ª PEÇA A SAIR", font=fnt(FONT_MONO, 28), fill=COOL)
            d.text((90, 112), "VÁLVULAS, CÂMARA DE COMBUSTÃO E VEDAÇÃO", font=fnt(FONT_ANTON, 64), fill=TEXT_MAIN)

            callouts = [
                (10, (560, 460), (120, 300), "01 · VÁLVULAS DE ADMISSÃO E ESCAPE", "CARVÃO ACUMULADO = SINAL DE QUEIMA RUIM"),
                (35, (960, 540), (1120, 290), "02 · CÂMARA DE COMBUSTÃO", "ALTA PRESSÃO + GASOLINA COM ETANOL"),
                (60, (780, 680), (1120, 620), "03 · RISCO EM QUALQUER RETÍFICA", "PERDA DE VEDAÇÃO -> MENOS FORÇA E MAIOR CONSUMO"),
            ]
            for sf, target, box_tl, tit, sub in callouts:
                if f >= sf:
                    r = 22
                    tx, ty = target
                    bx, by = box_tl
                    d.ellipse([tx-r, ty-r, tx+r, ty+r], outline=AMBER, width=4)
                    d.ellipse([tx-6, ty-6, tx+6, ty+6], fill=AMBER)
                    d.line([(tx, ty), (bx+340, by+75)], fill=AMBER, width=3)
                    d.rounded_rectangle([bx, by, bx+680, by+150], radius=8, fill=(8, 18, 32), outline=COOL, width=2)
                    d.text((bx+24, by+22), tit, font=fnt(FONT_ANTON, 36), fill=AMBER)
                    d.text((bx+24, by+85), sub, font=fnt(FONT_MONO, 23), fill=TEXT_MAIN)
            return im
        pipe_frames_to_mp4(out, n_frames, frame_fn)
        return str(out), n_frames

    # 7. p13: Comparação em Papel (30-40 anos abrindo AP/Fire/Zetec vs Motor Chinês no Micrômetro)
    def card_p13():
        out = CARDS_DIR / "card_07_p13.mp4"
        n_frames = 150 # 5.0s
        bg0 = load_bg_photo(photos_by_tag, "retifica_mic", fallback_photo)
        im_left = load_bg_photo(photos_by_tag, "motor_classico", fallback_photo).resize((680, 400), Image.LANCZOS)
        im_right = load_bg_photo(photos_by_tag, "retifica_mic", fallback_photo).resize((680, 400), Image.LANCZOS)
        base = darkened_bg(bg0, 0.22, 12, AMBER)
        def frame_fn(f, total):
            im = base.copy()
            d = ImageDraw.Draw(im)
            p = ease_out_cubic(f / 18.0)
            d.text((140, 70), "CHOQUE GERACIONAL // 30 A 40 ANOS DE PROFISSÃO NA RETÍFICA", font=fnt(FONT_MONO, 28), fill=AMBER)
            d.text((140, 115), "DO MOTOR AP, FIRE E ZETEC AO MICRÔMETRO NO MOTOR CHINÊS", font=fnt(FONT_ANTON, 60), fill=TEXT_MAIN)

            # Left paper card
            dx = int((1.0 - p) * 90)
            lx, ly = 140 - dx, 230
            d.rectangle([lx+10, ly+12, lx+740+10, ly+640+12], fill=(0,0,0))
            d.rectangle([lx, ly, lx+740, ly+640], fill=PAPEL, outline=(170,158,140), width=2)
            d.text((lx+30, ly+20), "ONTEM · A ESCOLA TRADICIONAL", font=fnt(FONT_MONO, 25), fill=(110,95,78))
            im.paste(im_left, (lx+30, ly+65))
            d.text((lx+30, ly+490), "MOTORES AP · FIRE · ZETEC", font=fnt(FONT_ANTON, 44), fill=TINTA)
            d.text((lx+30, ly+555), "ENGENHARIA ALEMÃ, JAPONESA E AMERICANA", font=fnt(FONT_MONO, 24), fill=(80,70,60))

            # Center divider
            d.line([(960, 260), (960, 840)], fill=DANGER, width=4)

            # Right paper card
            rx, ry = 1040 + dx, 230
            d.rectangle([rx+10, ry+12, rx+740+10, ry+640+12], fill=(0,0,0))
            d.rectangle([rx, ry, rx+740, ry+640], fill=PAPEL, outline=(170,158,140), width=2)
            d.text((rx+30, ry+20), "HOJE · BANCADA BRASILEIRA", font=fnt(FONT_MONO, 25), fill=(185,42,32))
            im.paste(im_right, (rx+30, ry+65))
            d.text((rx+30, ry+490), "MOTOR CHINÊS NO MICRÔMETRO", font=fnt(FONT_ANTON, 44), fill=(185,42,32))
            d.text((rx+30, ry+555), "HÁ 10 ANOS SERIA PIADA; HOJE TOMAM NOTA", font=fnt(FONT_MONO, 24), fill=TINTA)
            return im
        pipe_frames_to_mp4(out, n_frames, frame_fn)
        return str(out), n_frames

    # 8. p16: Verticalização BYD + Relatório UBS (Bateria, Motor Elétrico, Chips)
    def card_p16():
        out = CARDS_DIR / "card_08_p16.mp4"
        n_frames = 150 # 5.0s
        bg0 = load_bg_photo(photos_by_tag, "bateria_blade", fallback_photo)
        base = darkened_bg(bg0, 0.20, 12, COOL)
        def frame_fn(f, total):
            im = base.copy()
            d = ImageDraw.Draw(im)
            d.text((140, 75), "ANÁLISE DO BANCO SUÍÇO UBS // POR QUE CUSTA MAIS BARATO FABRICAR?", font=fnt(FONT_MONO, 28), fill=COOL)
            d.text((140, 120), "A VANTAGEM DA VERTICALIZAÇÃO TOTAL DA BYD", font=fnt(FONT_ANTON, 66), fill=TEXT_MAIN)

            checks = [
                (10, "01 · BATERIA PRÓPRIA (BLADE)", "NÃO DEPENDE DE FORNECEDOR EXTERNO DE CÉLULAS"),
                (35, "02 · MOTOR ELÉTRICO E ELETRÔNICA", "PROJETADOS E FABRICADOS DENTRO DE CASA"),
                (60, "03 · SEMICONDUTORES E CHIPS PRÓPRIOS", "A MAIORIA DAS MONTADORAS OCIDENTAIS COMPRA DE FORA"),
                (85, "CONCLUSÃO DO UBS (SUÍÇA)", "CUSTO DE FABRICAÇÃO MUITO MENOR QUE CONCORRENTES OCIDENTAIS"),
            ]
            for sf, tit, sub in checks:
                if f >= sf:
                    idx = checks.index((sf, tit, sub))
                    tp = ease_out_cubic((f - sf) / 14.0)
                    cy = 245 + idx * 175
                    cx = 140 + int((1.0 - tp) * 70)
                    col = AMBER if idx == 3 else GREEN
                    d.rounded_rectangle([cx, cy, cx+1640, cy+145], radius=10, fill=BG_ELEV, outline=col, width=3)
                    # Checkmark box
                    d.rounded_rectangle([cx+28, cy+32, cx+108, cy+112], radius=8, fill=col)
                    d.text((cx+50, cy+38), "✓" if idx < 3 else "$", font=fnt(FONT_ANTON, 52), fill=BG_DARK)
                    d.text((cx+140, cy+24), tit, font=fnt(FONT_ANTON, 42), fill=col if idx == 3 else TEXT_MAIN)
                    d.text((cx+140, cy+84), sub, font=fnt(FONT_MONO, 25), fill=TEXT_DIM if idx < 3 else TEXT_MAIN)
            return im
        pipe_frames_to_mp4(out, n_frames, frame_fn)
        return str(out), n_frames

    # 9. p18: O Segredo do Híbrido (80.000 km no Hodômetro vs Motor Elétrico + Rotação Ideal)
    def card_p18():
        out = CARDS_DIR / "card_09_p18.mp4"
        n_frames = 150 # 5.0s
        bg0 = load_bg_photo(photos_by_tag, "painel_odom", fallback_photo)
        base = darkened_bg(bg0, 0.20, 12, AMBER)
        def frame_fn(f, total):
            im = base.copy()
            d = ImageDraw.Draw(im)
            d.text((140, 75), "O DETALHE QUE MUDA TUDO // ARQUITETURA HÍBRIDA", font=fnt(FONT_MONO, 28), fill=AMBER)
            d.text((140, 120), "80.000 KM NO HODÔMETRO NÃO SÃO 80.000 KM DE MOTOR A GASOLINA", font=fnt(FONT_ANTON, 58), fill=TEXT_MAIN)

            p1 = ease_out_cubic(min(1.0, f / 30.0))
            km = int(80000 * p1)
            s_km = f"{km:,}".replace(",", ".")
            d.rounded_rectangle([140, 250, 920, 600], radius=12, fill=BG_ELEV, outline=AMBER, width=3)
            d.text((180, 285), "MARCAÇÃO NO PAINEL DO SUV", font=fnt(FONT_MONO, 26), fill=TEXT_DIM)
            d.text((180, 335), f"{s_km} KM", font=fnt(FONT_ANTON, 110), fill=AMBER)
            d.text((180, 495), "RODADOS EM ESTRADA BRASILEIRA", font=fnt(FONT_MONO, 26), fill=TEXT_MAIN)

            if f >= 25:
                d.rounded_rectangle([970, 250, 1780, 600], radius=12, fill=BG_ELEV, outline=COOL, width=3)
                d.text((1010, 285), "QUEM MOVE O CARRO NA MAIOR PARTE DO TEMPO?", font=fnt(FONT_MONO, 24), fill=COOL)
                d.text((1010, 345), "MOTOR ELÉTRICO", font=fnt(FONT_ANTON, 82), fill=COOL)
                d.text((1010, 470), "O 1.5 A GASOLINA SÓ LIGA QUANDO PRECISA", font=fnt(FONT_MONO, 24), fill=TEXT_MAIN)
                d.text((1010, 510), "E QUASE SEMPRE NA ROTAÇÃO IDEAL DE TRABALHO", font=fnt(FONT_MONO, 24), fill=GREEN)

            if f >= 55:
                d.rounded_rectangle([140, 645, 1780, 860], radius=12, fill=(18, 28, 42), outline=GREEN, width=2)
                d.text((180, 675), "NO BLOCO DO MOTOR: FOLGA DE ANÉIS, CILINDROS E BRONZINAS", font=fnt(FONT_ANTON, 44), fill=AMBER)
                d.text((180, 745), "MENOS HORAS REAIS DE COMBUSTÃO + ROTAÇÃO ESTÁVEL = DESGASTE MUITO MENOR QUE NUM MOTOR COMUM",
                       font=fnt(FONT_MONO, 25), fill=TEXT_MAIN)
            return im
        pipe_frames_to_mp4(out, n_frames, frame_fn)
        return str(out), n_frames

    # 10. p22: Linha do Tempo BYD (1995 Wang Chuanfu -> 2003 Toyota/Honda -> 2008 Buffett -> 2023 Passa a Tesla)
    def card_p22():
        out = CARDS_DIR / "card_10_p22.mp4"
        n_frames = 180 # 6.0s
        bg0 = load_bg_photo(photos_by_tag, "wang_shenzhen", fallback_photo)
        base = darkened_bg(bg0, 0.20, 12, AMBER)
        def frame_fn(f, total):
            im = base.copy()
            d = ImageDraw.Draw(im)
            d.text((130, 75), "CRONOLOGIA // DE FÁBRICA DE BATERIA DE CELULAR A LÍDER MUNDIAL", font=fnt(FONT_MONO, 28), fill=AMBER)
            d.text((130, 120), "A ENGENHARIA REVERSA QUE VIROU O JOGO (1995–2023)", font=fnt(FONT_ANTON, 64), fill=TEXT_MAIN)

            # Horizontal timeline bar at y=470
            prog = ease_out_cubic(min(1.0, f / 60.0))
            d.line([(160, 470), (160 + int(1600 * prog), 470)], fill=AMBER, width=6)

            nodes = [
                (5,  220, "1995", "SHENZHEN · CHINA", "Wang Chuanfu abre fábrica de bateria de celular trocando robô caro por mão de obra"),
                (30, 680, "2003", "COMPRA ESTATAL", "Entra nos carros desmontando Toyota e Honda na própria oficina para aprender"),
                (55, 1140, "2008", "WARREN BUFFETT", "Compra fatia da BYD quando quase ninguém fora da China prestava atenção"),
                (80, 1600, "2023", "PASSA A TESLA", "Vira a maior vendedora de elétricos do mundo e assume fábrica da Bahia"),
            ]
            for sf, nx, yr, tit, desc in nodes:
                if f >= sf:
                    idx = nodes.index((sf, nx, yr, tit, desc))
                    top_box = (idx % 2 == 0)
                    d.ellipse([nx-16, 470-16, nx+16, 470+16], fill=AMBER, outline=BG_DARK, width=4)
                    by = 235 if top_box else 530
                    d.line([(nx, 470), (nx, by+180 if top_box else by)], fill=AMBER, width=3)
                    bx = max(110, min(1410, nx - 190))
                    d.rounded_rectangle([bx, by, bx+400, by+200], radius=10, fill=BG_ELEV, outline=AMBER if idx==3 else COOL, width=2)
                    d.text((bx+20, by+14), f"{yr} · {tit}", font=fnt(FONT_ANTON, 36), fill=AMBER)
                    # Wrap desc into 3 lines
                    words = desc.split()
                    lines, cur = [], ""
                    for w in words:
                        if len(cur) + len(w) + 1 <= 28:
                            cur = (cur + " " + w).strip()
                        else:
                            lines.append(cur); cur = w
                    if cur:
                        lines.append(cur)
                    for li, ln in enumerate(lines[:4]):
                        d.text((bx+20, by+72 + li*28), ln, font=fnt(FONT_MONO, 21), fill=TEXT_MAIN)
            return im
        pipe_frames_to_mp4(out, n_frames, frame_fn)
        return str(out), n_frames

    # 11. p28: Veredito da Bancada (Primeiros 80 mil km aprovados vs Perguntas dos 200 mil km)
    def card_p28():
        out = CARDS_DIR / "card_11_p28.mp4"
        n_frames = 165 # 5.5s
        bg0 = load_bg_photo(photos_by_tag, "motor_bancada", fallback_photo)
        base = darkened_bg(bg0, 0.20, 12, AMBER)
        def frame_fn(f, total):
            im = base.copy()
            d = ImageDraw.Draw(im)
            d.text((140, 75), "BALANÇO FINAL // ENGENHARIA DE VERDADE, MAS NÃO É MILAGRE", font=fnt(FONT_MONO, 28), fill=AMBER)
            d.text((140, 120), "O QUE A BANCADA PROVOU vs. A CONTA DOS 200.000 KM", font=fnt(FONT_ANTON, 64), fill=TEXT_MAIN)

            # Left column: O que os 80.000 km provaram
            d.rounded_rectangle([140, 240, 930, 880], radius=12, fill=BG_ELEV, outline=GREEN, width=3)
            d.rectangle([140, 240, 930, 315], fill=GREEN)
            d.text((175, 255), "PRIMEIROS 80.000 KM (COMPROVADO)", font=fnt(FONT_ANTON, 40), fill=BG_DARK)
            left_items = [
                (15, "NÃO VIROU SUCATA", "Engenharia sólida validada por retificadores brasileiros"),
                (35, "43% DE EFICIÊNCIA REAL", "Alta compressão suportou a gasolina brasileira com etanol"),
                (55, "PROTEÇÃO DO HÍBRIDO", "Motor elétrico poupa o motor a combustão no trânsito"),
            ]
            for sf, t1, t2 in left_items:
                if f >= sf:
                    idx = left_items.index((sf, t1, t2))
                    iy = 350 + idx * 165
                    d.text((175, iy), f"✓  {t1}", font=fnt(FONT_ANTON, 38), fill=GREEN)
                    d.text((175, iy+52), t2, font=fnt(FONT_MONO, 23), fill=TEXT_MAIN)
                    d.line([(175, iy+120), (895, iy+120)], fill=LINE_COL, width=2)

            # Right column: O que só os 200.000 km vão responder
            d.rounded_rectangle([990, 240, 1780, 880], radius=12, fill=BG_ELEV, outline=AMBER, width=3)
            d.rectangle([990, 240, 1780, 315], fill=AMBER)
            d.text((1025, 255), "ATÉ OS 200.000 KM (EM ABERTO NO BRASIL)", font=fnt(FONT_ANTON, 40), fill=BG_DARK)
            right_items = [
                (25, "PEÇAS E SCANNER EM 10 ANOS?", "Oficina do interior vai diagnosticar fora da concessionária?"),
                (45, "PEÇAS INTEGRADAS NO HÍBRIDO", "Barato de fabricar ≠ barato de trocar fora da garantia"),
                (65, "REVENDA E DESVALORIZAÇÃO", "A conta financeira antes de assinar o financiamento"),
            ]
            for sf, t1, t2 in right_items:
                if f >= sf:
                    idx = right_items.index((sf, t1, t2))
                    iy = 350 + idx * 165
                    d.text((1025, iy), f"?  {t1}", font=fnt(FONT_ANTON, 38), fill=AMBER)
                    d.text((1025, iy+52), t2, font=fnt(FONT_MONO, 23), fill=TEXT_MAIN)
                    d.line([(1025, iy+120), (1745, iy+120)], fill=LINE_COL, width=2)
            return im
        pipe_frames_to_mp4(out, n_frames, frame_fn)
        return str(out), n_frames

    makers = {
        0: card_p00,
        2: card_p02,
        3: card_p03,
        4: card_p04,
        6: card_p06,
        10: card_p10,
        13: card_p13,
        16: card_p16,
        18: card_p18,
        22: card_p22,
        28: card_p28,
    }
    for p_idx, fn in makers.items():
        mp4_path, dur_f = fn()
        cards[p_idx] = {"file": mp4_path, "dur_frames": dur_f}
        print(f"  [card] p{p_idx:02d} -> {Path(mp4_path).name} ({dur_f/FPS:.1f}s)", flush=True)
    return cards

def normalize_video_clips(videos):
    """Uses pre-normalized 1080p30 YouTube/Commons video clips directly, or normalizes raw files if needed."""
    ready_clips = []
    for i, v in enumerate(videos):
        if v.get("file") and Path(v["file"]).exists():
            ready_clips.append(v)
            continue
        if not v.get("file_raw"):
            continue
        raw_p = Path(v["file_raw"])
        if not raw_p.exists():
            continue
        dur = float(v.get("duration") or 8.0)
        # Extract up to two 4.2s windows from longer videos (start=1.0s and start=6.0s)
        starts = [0.5] if dur < 10.5 else [1.0, min(dur - 4.5, 6.5)]
        for w_idx, st in enumerate(starts):
            cid = f"{v['id']}_w{w_idx}"
            out_p = CLIPS_1080 / f"{cid}.mp4"
            if not (out_p.exists() and out_p.stat().st_size > 50_000):
                vf = "fps=30,scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,format=yuvj420p"
                cmd = [
                    "ffmpeg", "-hide_banner", "-v", "error", "-y",
                    "-ss", f"{st:.2f}", "-t", "4.20", "-i", str(raw_p),
                    "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                    "-an", str(out_p)
                ]
                r = subprocess.run(cmd)
                if r.returncode != 0 or not out_p.exists():
                    continue
            ready_clips.append({
                "id": cid, "tag": v["tag"], "kind": "video",
                "file": str(out_p), "dur_frames": 120,
                "author": v.get("author"), "license": v.get("license"),
                "source": v.get("source"), "page": v.get("page")
            })
    print(f"[clips] Prepared {len(ready_clips)} normalized 1080p30 video clips.", flush=True)
    return ready_clips

def main():
    tr = json.loads((DATA / "master_transcript.json").read_text("utf-8"))
    lib = json.loads((DATA / "media_library.json").read_text("utf-8"))
    photos = lib["photos"]
    videos = lib["videos"]

    photos_by_tag = {}
    for p in photos:
        photos_by_tag.setdefault(p["tag"], []).append(p)
    fallback_photo = photos[0]["file_1080"]

    print("[1/4] Generating 10 Chapter Overlays...", flush=True)
    chap_pngs = {}
    for p_idx, (c_num, c_tit, c_loc) in CHAPTERS.items():
        chap_pngs[p_idx] = make_chapter_overlay(p_idx, c_num, c_tit, c_loc)

    print("[2/4] Rendering 11 Animated Documentary Cards & Motion Graphics (1080p30)...", flush=True)
    cards = render_all_11_cards(photos_by_tag, fallback_photo)

    print("[3/4] Normalizing real HD video clips to 1920x1080@30fps...", flush=True)
    video_clips = normalize_video_clips(videos)
    videos_by_tag = {}
    for vc in video_clips:
        videos_by_tag.setdefault(vc["tag"], []).append(vc)

    print("[4/4] Building frame-accurate Timeline (Regra dos 4s: all cuts <= 4.0s)...", flush=True)
    # Build contiguous cuts across all 32 paragraphs
    MAX_CUT_F = 114 # 3.8s max per background cut (strictly <= 4.0s / 120 frames)
    MOVES = ["in", "out", "left", "right"]
    move_counter = 0
    last_used_frame = {} # media_id -> frame

    all_photo_pool = photos[:]
    all_video_pool = video_clips[:]

    def pick_photo(tags_pref, cur_frame):
        candidates = []
        for t in tags_pref:
            candidates.extend(photos_by_tag.get(t, []))
        if len(candidates) < 4:
            candidates.extend(all_photo_pool)
        best, best_score = None, -1e9
        for c in candidates:
            cid = c["id"]
            last_f = last_used_frame.get(cid, -999999)
            gap = cur_frame - last_f
            if gap < 90 * FPS: # avoid reusing within 90s if possible
                score = gap - 500000
            else:
                score = gap
            if c["tag"] == tags_pref[0]:
                score += 50000
            elif len(tags_pref) > 1 and c["tag"] == tags_pref[1]:
                score += 25000
            if c.get("source") == "commons":
                score += 5000
            if score > best_score:
                best_score = score
                best = c
        last_used_frame[best["id"]] = cur_frame
        return best

    def pick_video(tags_pref, cur_frame):
        candidates = []
        for t in tags_pref:
            candidates.extend(videos_by_tag.get(t, []))
        if not candidates:
            candidates = all_video_pool
        best, best_score = None, -1e9
        for c in candidates:
            cid = c["id"]
            last_f = last_used_frame.get(cid, -999999)
            gap = cur_frame - last_f
            score = gap + (40000 if c["tag"] in tags_pref else 0)
            if score > best_score:
                best_score = score
                best = c
        last_used_frame[best["id"]] = cur_frame
        return best

    timeline = []
    cut_idx = 0
    for p_idx, para in enumerate(tr["paragraphs"]):
        p_start = para["startFrame"]
        p_end = para["endFrame"]
        p_dur = p_end - p_start
        t1, t2 = PARA_TAGS[p_idx] if p_idx < len(PARA_TAGS) else ("motor_bancada", "byd_suv")

        # Check if this paragraph has a fullscreen animated card
        card = cards.get(p_idx)
        chap_png = chap_pngs.get(p_idx)

        segments_to_fill = []
        if card and p_dur > card["dur_frames"] + 90:
            # Place the card in the middle of the paragraph (after the first ~3.5s cut, or after chapter header)
            lead_f = min(108, p_dur - card["dur_frames"] - 60)
            c_start = p_start + lead_f
            c_end = c_start + card["dur_frames"]
            segments_to_fill.append(("bg", p_start, c_start, True))
            segments_to_fill.append(("card", c_start, c_end, card))
            segments_to_fill.append(("bg", c_end, p_end, False))
        else:
            segments_to_fill.append(("bg", p_start, p_end, True))

        for seg_type, s_a, s_b, is_first_seg in segments_to_fill:
            if seg_type == "card":
                timeline.append({
                    "index": len(timeline),
                    "p_id": para["id"],
                    "kind": "card",
                    "startFrame": s_a,
                    "endFrame": s_b,
                    "durFrames": s_b - s_a,
                    "file": seg_type if isinstance(seg_type, str) and False else is_first_seg["file"],
                })
                continue

            rem = s_b - s_a
            if rem <= 0:
                continue
            n_cuts = max(1, math.ceil(rem / MAX_CUT_F))
            base_len = rem // n_cuts
            extra = rem % n_cuts
            cur_f = s_a
            for k in range(n_cuts):
                c_len = base_len + (1 if k < extra else 0)
                c_a, c_b = cur_f, cur_f + c_len
                cur_f = c_b

                # Decide video vs photo (~22% video: first cut of hook paragraphs and every 4th cut)
                use_video = (p_idx == 0 and k < 2) or (cut_idx % 4 == 1)
                tags_order = [t1, t2] if k % 2 == 0 else [t2, t1]

                if use_video and all_video_pool:
                    v = pick_video(tags_order, c_a)
                    item = {
                        "index": len(timeline),
                        "p_id": para["id"],
                        "kind": "video",
                        "tag": v["tag"],
                        "media_id": v["id"],
                        "startFrame": c_a,
                        "endFrame": c_b,
                        "durFrames": c_len,
                        "file": v["file"],
                    }
                else:
                    ph = pick_photo(tags_order, c_a)
                    mv = MOVES[move_counter % len(MOVES)]
                    move_counter += 1
                    item = {
                        "index": len(timeline),
                        "p_id": para["id"],
                        "kind": "photo",
                        "tag": ph["tag"],
                        "media_id": ph["id"],
                        "startFrame": c_a,
                        "endFrame": c_b,
                        "durFrames": c_len,
                        "file": ph["file_1080"],
                        "move": mv,
                    }
                if is_first_seg and k == 0 and chap_png:
                    item["chapter_overlay"] = chap_png
                timeline.append(item)
                cut_idx += 1

    # Verify exact tiling
    assert timeline[0]["startFrame"] == 0, "Timeline must start at 0"
    for i in range(1, len(timeline)):
        assert timeline[i]["startFrame"] == timeline[i-1]["endFrame"], f"Gap at {i}"
    assert timeline[-1]["endFrame"] == tr["durationInFrames"], f"End mismatch: {timeline[-1]['endFrame']} vs {tr['durationInFrames']}"

    n_photo = sum(1 for x in timeline if x["kind"] == "photo")
    n_video = sum(1 for x in timeline if x["kind"] == "video")
    n_card = sum(1 for x in timeline if x["kind"] == "card")
    max_bg_s = max((x["durFrames"] / FPS for x in timeline if x["kind"] in ("photo", "video")), default=0)

    (DATA / "timeline.json").write_text(json.dumps({
        "fps": FPS,
        "durationInFrames": tr["durationInFrames"],
        "items": timeline
    }, ensure_ascii=False, indent=1), "utf-8")

    print(f"[TIMELINE OK] {len(timeline)} total items: {n_photo} photos ({100*n_photo/max(1,n_photo+n_video):.1f}%), "
          f"{n_video} videos ({100*n_video/max(1,n_photo+n_video):.1f}%), {n_card} animated cards | Max bg cut: {max_bg_s:.2f}s",
          flush=True)

if __name__ == "__main__":
    main()
