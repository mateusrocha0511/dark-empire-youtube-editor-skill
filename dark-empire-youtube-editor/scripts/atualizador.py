"""Gerenciador de Atualizações Remotas da Skill (dark-empire-youtube-editor).

Permite:
1. No PC Principal (Dono): `python atualizador.py publicar --notas "..."`
   Incrementa a versão em version.json, empacota os arquivos da skill e faz push para o GitHub (ou pasta sincronizada).
2. No Outro Computador (Cliente): `python atualizador.py verificar` / `python atualizador.py atualizar`
   Consulta o manifesto remoto (GitHub / URL configurada em version.json). Se houver versão mais nova,
   avisa que há atualização disponível e atualiza automaticamente `%USERPROFILE%\.gemini\config\skills\dark-empire-youtube-editor`.
"""
import argparse, io, json, os, re, shutil, subprocess, sys, time, urllib.request, zipfile
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = SKILL_DIR.parent if (SKILL_DIR.parent / ".git").exists() else SKILL_DIR
GLOBAL_SKILL_DIR = Path.home() / ".gemini" / "config" / "skills" / "dark-empire-youtube-editor"
VER_FILE = SKILL_DIR / "version.json"

def parse_ver(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or "0.0.0")))

def load_local_version():
    if VER_FILE.exists():
        try:
            return json.loads(VER_FILE.read_text("utf-8"))
        except Exception:
            pass
    return {"version": "1.0.0", "update_url": ""}

def check_remote(auto_apply=False):
    local = load_local_version()
    url = (local.get("update_url") or os.environ.get("DARK_EMPIRE_SKILL_UPDATE_URL") or "").strip()
    if not url:
        return {"ok": True, "disponivel": False, "local": local.get("version", "1.0.0"), "motivo": "URL remota ainda não configurada"}
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "DarkEmpireSkillUpdater/1.0", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            rem = json.loads(resp.read().decode("utf-8"))
        v_loc = local.get("version", "1.0.0")
        v_rem = rem.get("version", "1.0.0")
        disp = parse_ver(v_rem) > parse_ver(v_loc)
        if disp:
            print(f"\n======================================================================", flush=True)
            print(f"  [ATUALIZAÇÃO DISPONÍVEL] Nova versão {v_rem} encontrada! (Atual: {v_loc})", flush=True)
            print(f"  Novidades: {rem.get('notes', 'Melhorias na skill')}", flush=True)
            print(f"======================================================================\n", flush=True)
            if auto_apply:
                apply_update(rem)
        else:
            print(f"[atualizador] Skill já está na versão mais recente ({v_loc}).", flush=True)
        return {"ok": True, "disponivel": disp, "local": v_loc, "remota": v_rem, "info": rem}
    except Exception as e:
        return {"ok": False, "disponivel": False, "local": local.get("version", "1.0.0"), "motivo": str(e)}

def apply_update(rem_info):
    zip_url = rem_info.get("zip_url")
    if not zip_url and (SKILL_DIR / ".git").exists():
        print("[atualizador] Baixando atualização via Git Pull...", flush=True)
        subprocess.run(["git", "-C", str(SKILL_DIR), "pull", "--ff-only"], check=False)
        if SKILL_DIR != GLOBAL_SKILL_DIR:
            GLOBAL_SKILL_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copytree(SKILL_DIR, GLOBAL_SKILL_DIR, dirs_exist_ok=True)
        print(f"[atualizador] Atualizado com sucesso para a versão {rem_info.get('version')}!", flush=True)
        return

    if not zip_url:
        print("[atualizador] Para aplicar automaticamente, execute ATUALIZAR_SKILL.bat.", flush=True)
        return

    print(f"[atualizador] Baixando pacote da versão {rem_info.get('version')}...", flush=True)
    req = urllib.request.Request(zip_url, headers={"User-Agent": "DarkEmpireSkillUpdater/1.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    zf = zipfile.ZipFile(io.BytesIO(data))
    GLOBAL_SKILL_DIR.mkdir(parents=True, exist_ok=True)
    for member in zf.namelist():
        if member.endswith("/") or "dark-empire-youtube-editor/" not in member:
            continue
        rel = member.split("dark-empire-youtube-editor/", 1)[-1]
        if not rel:
            continue
        dst = GLOBAL_SKILL_DIR / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(zf.read(member))
    print(f"[atualizador] Skill atualizada com sucesso em {GLOBAL_SKILL_DIR} (versão {rem_info.get('version')})!", flush=True)

def bump_version(notes):
    local = load_local_version()
    parts = [int(x) for x in re.findall(r"\d+", local.get("version", "1.0.0"))]
    while len(parts) < 3:
        parts.append(0)
    parts[2] += 1
    new_v = f"{parts[0]}.{parts[1]}.{parts[2]}"
    local["version"] = new_v
    local["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    if notes:
        local["notes"] = notes
    VER_FILE.write_text(json.dumps(local, ensure_ascii=False, indent=2), "utf-8")
    if GLOBAL_SKILL_DIR.exists() and GLOBAL_SKILL_DIR != SKILL_DIR:
        shutil.copytree(SKILL_DIR, GLOBAL_SKILL_DIR, dirs_exist_ok=True)
    print(f"[publicar] Nova versão gravada: {new_v} — {local.get('notes')}", flush=True)
    return local

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("acao", choices=["verificar", "atualizar", "publicar"])
    ap.add_argument("--notas", default="Melhorias e ajustes na edição Dark Empire 16:9")
    args = ap.parse_args()

    if args.acao == "verificar":
        check_remote(auto_apply=False)
    elif args.acao == "atualizar":
        res = check_remote(auto_apply=True)
        if not res.get("disponivel") and (GLOBAL_SKILL_DIR / ".git").exists():
            subprocess.run(["git", "-C", str(GLOBAL_SKILL_DIR), "pull", "--ff-only"])
    elif args.acao == "publicar":
        bump_version(args.notas)
        repo = SKILL_DIR.parent if (SKILL_DIR.parent / ".git").exists() else SKILL_DIR
        if (repo / ".git").exists():
            subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(repo), "commit", "-m", f"Release: {args.notas}"], check=False)
            subprocess.run(["git", "-C", str(repo), "push"], check=True)

if __name__ == "__main__":
    main()
