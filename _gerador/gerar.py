#!/usr/bin/env python3
"""Mídia kit vivo HAPU: lê o casting na planilha (aba DADOS INFLUS + PROJETOS), busca os números
no Instagram (API da Meta) e gera uma página por influ ATIVO em <raiz do repositório>/<slug>/index.html.

Uso: META_TOKEN=... python3 _gerador/gerar.py --planilha DASH.xlsx [--offline] [--so pedroottoni]
- A chave da Meta vem da variável META_TOKEN (nunca grave a chave neste repositório, ele é público).
- ajustes.json: exclusões, destaques, cases extras e números do TikTok (atualizados 1x por mês).
- --offline usa os dados já baixados em _gerador/dados/ (não versionado)."""
import json, os, re, sys, base64, html, datetime, unicodedata, urllib.request, urllib.parse

AQUI = os.path.dirname(os.path.abspath(__file__))
HAPU_IG = "17841461332664596"
CAMPOS = ("business_discovery.username({u}){{username,name,biography,profile_picture_url,followers_count,media_count,"
          "media.limit(60){{caption,thumbnail_url,media_url,permalink,timestamp,media_type,like_count,comments_count,view_count}}}}")
RAIZ = os.path.dirname(AQUI)
ARGS = sys.argv[1:]
OFFLINE = "--offline" in ARGS
def arg(nome):
    return ARGS[ARGS.index(nome) + 1] if nome in ARGS else None
os.makedirs(f"{AQUI}/dados", exist_ok=True)

def token():
    return os.environ["META_TOKEN"].strip()

def busca(u):
    q = urllib.parse.urlencode({"fields": CAMPOS.format(u=u), "access_token": token()})
    with urllib.request.urlopen(f"https://graph.facebook.com/v25.0/{HAPU_IG}?{q}", timeout=60) as r:
        return json.load(r)["business_discovery"]

def imagem(url):
    """Baixa a imagem e devolve data URI; se o ambiente não alcança o CDN, devolve None."""
    if not url: return None
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            raw = r.read()
        from PIL import Image; import io
        im = Image.open(io.BytesIO(raw)).convert("RGB"); im.thumbnail((540, 960))
        buf = io.BytesIO(); im.save(buf, "JPEG", quality=80)
        return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return None

def br(n):
    n = int(n or 0)
    if n >= 1_000_000: return f"{n/1_000_000:.1f}".replace(".", ",") + " mi"
    if n >= 10_000: return f"{round(n/1000)} mil"
    if n >= 1000: return f"{n/1000:.1f}".replace(".", ",") + " mil"
    return str(n)

def e(s): return html.escape(str(s or ""), quote=True)

def fontes():
    out = []
    for w in (400, 700, 800):
        with open(f"{AQUI}/assets/aileron-latin-{w}-normal.woff2", "rb") as f:
            b = base64.b64encode(f.read()).decode()
        out.append(f"@font-face{{font-family:Aileron;font-weight:{w};font-display:swap;src:url(data:font/woff2;base64,{b}) format('woff2')}}")
    return "".join(out)

def logo():
    with open(f"{AQUI}/assets/logotipo_cinza.png", "rb") as f:
        return "data:image/png;base64," + base64.b64encode(f.read()).decode()

def pagina(cfg, d, hoje):
    import unicodedata
    def norm(t): return unicodedata.normalize("NFKD", (t or "").lower()).encode("ascii", "ignore").decode()
    seg = int(d["followers_count"]); todos = d["media"]["data"]; posts = todos[:12]
    vids = [p for p in todos if p.get("view_count")][:12]
    media_views = sum(int(p["view_count"]) for p in vids) / len(vids) if vids else 0
    eng = sum(int(p.get("like_count", 0)) + int(p.get("comments_count", 0)) for p in posts) / len(posts) / seg * 100 if posts else 0
    curt_ocultas = bool(posts) and sum(1 for p in posts if int(p.get("like_count") or 0) == 0) >= len(posts) / 2
    media_com = sum(int(p.get("comments_count") or 0) for p in posts) / len(posts) if posts else 0
    ult = datetime.datetime.strptime(todos[0]["timestamp"][:10], "%Y-%m-%d") if todos else datetime.datetime.now()
    janela = [p for p in todos if (ult - datetime.datetime.strptime(p["timestamp"][:10], "%Y-%m-%d")).days <= 60]
    if any(p.get("view_count") for p in janela): met, met_lbl = "view_count", "views"
    elif not curt_ocultas: met, met_lbl = "like_count", "curtidas"
    else: met, met_lbl = "comments_count", "comentários"
    alc = lambda p: int(p.get(met) or 0)
    maior = max(janela, key=alc) if janela else None
    foto = cfg.get("_foto") or imagem(d.get("profile_picture_url"))
    iniciais = "".join(w[0] for w in cfg["nome"].split()[:2]).upper()
    av = f'<img src="{foto}" alt="{e(cfg["nome"])}">' if foto else f"<span>{e(iniciais)}</span>"

    def card(p, marca=None):
        thumb = imagem(p.get("thumbnail_url") or p.get("media_url"))
        cap = next((l.strip() for l in (p.get("caption") or "").split("\n") if l.strip()), "")
        cap = " ".join(w for w in cap.split() if not w.startswith("#"))[:90]
        data = datetime.datetime.strptime(p["timestamp"][:10], "%Y-%m-%d").strftime("%d/%m/%y")
        tipo = {"VIDEO": "Reels", "CAROUSEL_ALBUM": "Carrossel", "IMAGE": "Foto"}.get(p["media_type"], "Post")
        fundo = f'<img src="{thumb}" alt="">' if thumb else f'<p class="cap">{e(cap or "Ver no Instagram")}</p>'
        partes = []
        if p.get("view_count"): partes.append(f'<b>{br(p["view_count"])}</b> views')
        if int(p.get("like_count") or 0): partes.append(f'{br(p.get("like_count"))} curtidas')
        partes.append(f'{br(p.get("comments_count"))} coment.')
        num = " · ".join(partes)
        tag = f'<em>{e(marca)}</em>' if marca else ""
        return (f'<a class="post" href="{e(p["permalink"])}" target="_blank" rel="noopener">'
                f'<div class="th">{fundo}{tag}<i>{tipo} · {data}</i></div><div class="nm">{num}</div></a>')

    usados = set()
    top = sorted(janela, key=alc, reverse=True)[:4]; usados |= {p["id"] for p in top}
    cases = []
    for p in todos:
        c = norm(p.get("caption"))
        publi = re.search(r"publi|parceria|#ad\\b|patrocinad|parceiro", c)
        achou = [m for m in cfg.get("marcas", []) if len(m) > 2 and (norm(m) in c or norm(m).replace(" ", "") in c.replace(" ", ""))] if publi else []
        if achou and p["id"] not in {x["id"] for x, _ in cases}:
            cases.append((p, " + ".join(achou)))
        if len(cases) == 4: break
    usados |= {p["id"] for p, _ in cases}
    rec = [p for p in todos if p["id"] not in usados][:4]
    g_top = "".join(card(p) for p in top)
    g_cases = "".join(card(p, m) for p, m in cases)
    g_rec = "".join(card(p) for p in rec)

    marcas = "".join(f"<li>{e(m)}</li>" for m in cfg.get("marcas", []))
    secao_marcas = (f'<section class="w sec"><h2>Marcas que já trabalharam com {e(cfg["nome"].split()[0])}</h2><ul class="mc">{marcas}</ul></section>' if marcas else "")
    dest = "".join(f"<li>{e(x)}</li>" for x in cfg.get("destaques", []))
    pico = br(alc(maior)) if maior else "—"
    pico_lbl = f"{met_lbl} no post de maior alcance (60 dias)"
    tk = ""
    tk_txt = f" TikTok atualizado em {e(cfg.get('tiktok_atualizado', ''))}." if cfg.get("tiktok_seguidores") else ""
    if cfg.get("tiktok_seguidores"):
        tk = (f'<div class="nums tk"><div><b>{br(cfg["tiktok_seguidores"])}</b><span>seguidores no TikTok</span></div>'
              + (f'<div><b>{br(cfg["tiktok_views_medias"])}</b><span>views médias no TikTok</span></div>' if cfg.get("tiktok_views_medias") else "")
              + (f'<div><b>{br(cfg["tiktok_curtidas"])}</b><span>curtidas no perfil do TikTok</span></div>' if cfg.get("tiktok_curtidas") else "")
              + '</div>')

    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(cfg['nome'])} · Mídia kit HAPU</title>
<meta name="claude:search" content="Mídia kit de influenciador do casting da HAPU, com números do Instagram atualizados automaticamente. Mostra seguidores, média de views, engajamento, posts recentes e marcas parceiras. Página simples de apresentação comercial, em azul, preto e branco.">
<style>
{fontes()}
:root{{color-scheme:light dark;--az:#154AFD;--ink:light-dark(#191917,#F4F3F1);--bg:light-dark(#F4F3F1,#121211);--card:light-dark(#fff,#1e1e1c);--mut:light-dark(#5d5d58,#a9a8a3);--ln:light-dark(#E6E5E3,#2c2c2a)}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Aileron,Arial,sans-serif;overflow-x:clip}}
.w{{max-width:1120px;margin:0 auto;padding:0 20px}}
h2{{font-size:13px;font-weight:700;letter-spacing:0;color:var(--mut);margin:0 0 18px;text-transform:none}}
a{{color:inherit}}
@media (prefers-reduced-motion:reduce){{*,*::before,*::after{{animation:none!important;transition:none!important}}}}
</style></head><body>
<style>
.hero{{background:var(--az);color:#fff}}
.top{{display:flex;justify-content:space-between;align-items:center;padding:22px 0}}
.top img{{height:22px;filter:brightness(0) invert(1)}}
.top span{{font-size:13px;opacity:.85}}
.hb{{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:32px;align-items:end;padding:36px 0 56px}}
.hb h1{{font-size:clamp(44px,8vw,88px);line-height:.95;font-weight:800;margin:0 0 14px;letter-spacing:-.02em}}
.hb p{{margin:0;font-size:18px;opacity:.92}}.hb .rs{{margin-top:14px;max-width:58ch;font-size:17px;opacity:1}}
.hb ul{{list-style:none;padding:0;margin:18px 0 0;display:flex;flex-wrap:wrap;gap:8px}}
.hb li{{border:1px solid rgba(255,255,255,.5);border-radius:99px;padding:4px 12px;font-size:14px}}
.hb .rd{{display:flex;gap:16px;margin-top:22px;font-size:15px}}
.av{{width:clamp(140px,22vw,230px);aspect-ratio:1;border-radius:50%;overflow:hidden;background:#0d34c0;display:grid;place-items:center;border:4px solid #fff}}
.av img{{width:100%;height:100%;object-fit:cover}}.av span{{font-size:64px;font-weight:800}}
@media(max-width:640px){{.hb{{grid-template-columns:1fr}}.av{{order:-1}}}}
</style>
<header class="hero"><div class="w">
<div class="top"><img src="{logo()}" alt="HAPU"><span>Casting exclusivo HAPU</span></div>
<div class="hb"><div>
<h1>{e(cfg['nome'])}</h1>
<p>{e(cfg.get('linha'))} · {e(cfg.get('cidade'))}</p>
{f'<p class="rs">{e(cfg["resumo"])}</p>' if cfg.get('resumo') else ''}
<ul>{dest}</ul>
<div class="rd"><a href="https://www.instagram.com/{e(cfg['instagram'])}/" target="_blank" rel="noopener">@{e(cfg['instagram'])} no Instagram</a>{f'<a href="{e(cfg["tiktok"])}" target="_blank" rel="noopener">TikTok</a>' if cfg.get('tiktok') else ''}</div>
</div><div class="av">{av}</div></div>
</div></header>

<style>
.nums{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-bottom:1px solid var(--ln)}}
.nums div{{padding:34px 20px 30px 0}}
.nums b{{display:block;font-size:clamp(30px,4.6vw,48px);font-weight:800;line-height:1;letter-spacing:-.02em}}
.nums span{{font-size:14px;color:var(--mut)}}
.nums div:first-child b{{color:var(--az)}}
.tk{{border-bottom:1px solid var(--ln)}}.tk b{{color:var(--ink)!important}}.tkn{{display:flex;align-items:end}}
.upd{{font-size:13px;color:var(--mut);padding:14px 0 0}}
@media(max-width:720px){{.nums{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}
</style>
<section class="w">
<div class="nums">
<div><b>{br(seg)}</b><span>seguidores no Instagram</span></div>
{f'<div><b>{br(media_views)}</b><span>views médias por Reels (últimos {len(vids)} Reels)</span></div>' if len(vids) >= 3 else f'<div><b>{br(media_com)}</b><span>comentários médios por post</span></div>'}
{f'<div><b>{br(d.get("media_count"))}</b><span>posts publicados</span></div>' if curt_ocultas else f'<div><b>{f"{eng:.1f}".replace(".", ",")}%</b><span>engajamento médio por post</span></div>'}
<div><b>{pico}</b><span>{pico_lbl}</span></div>
</div>
{tk}
<p class="upd">Instagram puxado direto da plataforma, atualizado em {hoje}.{tk_txt}</p>
</section>

<style>
.sec{{padding-top:56px;padding-bottom:8px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px}}
.post{{text-decoration:none;background:var(--card);border-radius:14px;overflow:hidden;display:block}}
.th{{position:relative;aspect-ratio:9/16;background:linear-gradient(160deg,#154AFD,#191917);display:grid;place-items:center}}
.th img{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.th .cap{{color:#fff;font-size:17px;font-weight:700;padding:22px;margin:0;line-height:1.3}}
.th em{{position:absolute;right:10px;top:10px;font-style:normal;font-weight:700;font-size:13px;background:#fff;color:#191917;border-radius:99px;padding:4px 12px}}
.th i{{position:absolute;left:10px;bottom:10px;font-style:normal;font-size:12px;background:rgba(0,0,0,.55);color:#fff;border-radius:99px;padding:3px 10px}}
.nm{{padding:12px 14px;font-size:14px;color:var(--mut)}}.nm b{{color:var(--ink)}}
@media(max-width:600px){{.grid{{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}}.th .cap{{font-size:14px;padding:14px}}.nm{{font-size:12.5px;padding:10px}}}}
</style>
<section class="w sec"><h2>Melhores posts dos últimos 60 dias</h2><div class="grid">{g_top}</div></section>
{f'<section class="w sec"><h2>Publis recentes</h2><div class="grid">{g_cases}</div></section>' if cases else ''}
<section class="w sec"><h2>Mais recentes</h2><div class="grid">{g_rec}</div></section>

<style>
.mc{{list-style:none;padding:0;margin:0;display:flex;flex-wrap:wrap;gap:10px}}
.mc li{{background:var(--card);border-radius:10px;padding:14px 20px;font-weight:700;font-size:17px}}
</style>
{secao_marcas}

<style>
.ft{{background:#191917;color:#F4F3F1;margin-top:64px;padding:48px 0}}
.ft .w{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:20px;align-items:end}}
.ft h3{{font-size:clamp(26px,4vw,40px);margin:0;font-weight:800;line-height:1.05}}
.ft a{{color:#fff;font-size:18px}}.ft p{{margin:6px 0 0;opacity:.7;font-size:14px}}
</style>
<footer class="ft"><div class="w">
<h3>Vamos criar com<br>{e(cfg['nome'])}?</h3>
<div><a href="mailto:{e(cfg['contato'])}">{e(cfg['contato'])}</a><p>Comercial · HAPU · hapucc.com</p></div>
</div></footer>
</body></html>"""

def slug(nome):
    t = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", t)

def handle(url):
    m = re.search(r"instagram\.com/([A-Za-z0-9_.]+)", url or "")
    return m.group(1).strip(".") if m else None

def lista(txt):
    """Separa uma lista de marcas digitada à mão. Ignora links e textos longos."""
    if not txt or "http" in txt or len(txt) > 200: return []
    return [x.strip() for x in re.split(r",|;|\n| e (?=[A-Z])", txt) if x.strip()]

def le_planilha(caminho):
    import openpyxl
    wb = openpyxl.load_workbook(caminho, read_only=True, data_only=True)
    ws = wb["DADOS INFLUS"]; linhas = list(ws.iter_rows(min_row=7, values_only=True)); h = list(linhas[0])
    col = lambda r, k: r[h.index(k)] if k in h else None
    influs = []
    for r in linhas[1:]:
        if col(r, "NOME ARTÍSTICO"):
            influs.append({k: col(r, k) for k in ["NOME ARTÍSTICO", "INSTAGRAM", "TIKTOK", "CIDADE E ESTADO",
                          "NICHOS", "RESUMO (APRESENTAÇÃO)", "CASES", "STATUS NO CASTING"]})
    pj = wb["PROJETOS"]; lp = list(pj.iter_rows(min_row=8, values_only=True)); hp = list(lp[0])
    projetos = {}
    for r in lp[1:]:
        n, m = r[hp.index("Nome do Influenciador")], r[hp.index("Nome da Marca")]
        if n and m and str(n).strip() != "Total":
            projetos.setdefault(str(n).strip(), [])
            for x in re.split(r"\s\+\s|/", str(m)):
                if x.strip(): projetos[str(n).strip()].append(x.strip())
    return influs, projetos

def curto(t, limite=480):
    """Corta o texto de apresentação no fim de uma frase, até ~480 caracteres."""
    if len(t) <= limite: return t
    frases = re.split(r"(?<=[.!?])\s+", t); out = ""
    for f in frases:
        if len(out) + len(f) > limite and out: break
        out += (" " if out else "") + f
    return out

def nichos(txt):
    return [x.strip().capitalize() for x in re.split(r";|,|/", txt or "") if x.strip()][:3]

def main():
    aj = json.load(open(f"{AQUI}/ajustes.json"))
    influs, projetos = le_planilha(arg("--planilha"))
    so = arg("--so"); hoje = datetime.date.today().strftime("%d/%m/%Y")
    relatorio = {"ok": [], "pulados": [], "erros": []}
    for i in influs:
        nome = str(i["NOME ARTÍSTICO"]).strip(); sl = slug(nome); x = aj.get("influs", {}).get(nome, {})
        if so and sl != so: continue
        if nome in aj.get("excluir", []) or i["STATUS NO CASTING"] != "ATIVO":
            relatorio["pulados"].append(f"{nome} (status {i['STATUS NO CASTING']} ou excluído)")
            continue
        ig = handle(i["INSTAGRAM"])
        if not ig:
            relatorio["pulados"].append(f"{nome} (sem Instagram na planilha)"); continue
        marcas = []
        for m in x.get("cases", []) + lista(i["CASES"]) + projetos.get(nome, []):
            if m.lower() not in [y.lower() for y in marcas]: marcas.append(m)
        nch = nichos(i["NICHOS"])
        tk = re.search(r"tiktok\.com/@([A-Za-z0-9_.]+)", i["TIKTOK"] or "")
        cfg = {"slug": sl, "nome": nome, "instagram": ig,
               "tiktok": f"https://www.tiktok.com/@{tk.group(1)}" if tk else None,
               "cidade": (i["CIDADE E ESTADO"] or "").replace(" - ", ", ").replace("- ", ", "),
               "linha": x.get("linha") or " · ".join(nch) or "Criador de conteúdo",
               "resumo": x.get("resumo") or curto((i["RESUMO (APRESENTAÇÃO)"] or "").strip()),
               "destaques": x.get("destaques", []), "marcas": marcas[:12],
               "contato": x.get("contato", aj.get("contato_padrao", "casting@hapucc.com"))}
        for k in ("tiktok_seguidores", "tiktok_curtidas", "tiktok_views_medias", "tiktok_atualizado"):
            if x.get(k): cfg[k] = x[k]
        arq = f"{AQUI}/dados/{sl}.json"
        try:
            d = json.load(open(arq)) if OFFLINE else busca(ig)
            if not OFFLINE: json.dump(d, open(arq, "w"), ensure_ascii=False)
        except Exception as ex:
            msg = getattr(ex, "read", lambda: b"")().decode(errors="ignore")[:200] or str(ex)
            relatorio["erros"].append(f"{nome} (@{ig}): {msg}"); continue
        hapu = [m for m in re.findall(r"[\w.+-]+@hapucc\.com", d.get("biography") or "", re.I)]
        if hapu and not x.get("contato"): cfg["contato"] = hapu[0].lower()
        elif not hapu: relatorio.setdefault("sem_email_hapu_na_bio", []).append(nome)
        os.makedirs(f"{RAIZ}/{sl}", exist_ok=True)
        open(f"{RAIZ}/{sl}/index.html", "w").write(pagina(cfg, d, hoje))
        relatorio["ok"].append(f"{nome} -> /{sl}/ ({d['followers_count']} seguidores)")
    if not so:  # página de quem não está mais ATIVO sai do ar
        ativos = {slug(str(i["NOME ARTÍSTICO"]).strip()) for i in influs
                  if i["STATUS NO CASTING"] == "ATIVO" and str(i["NOME ARTÍSTICO"]).strip() not in aj.get("excluir", [])}
        import shutil
        if len(ativos) < 5: ativos = None  # planilha lida errada: não apaga nada
        for d in sorted(os.listdir(RAIZ)):
            if ativos is None: break
            if d.startswith(("_", ".")) or d in ativos: continue
            if os.path.isfile(os.path.join(RAIZ, d, "index.html")):
                shutil.rmtree(os.path.join(RAIZ, d)); relatorio.setdefault("removidos", []).append(f"/{d}/")
    json.dump(relatorio, open(f"{AQUI}/dados/relatorio.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(relatorio, ensure_ascii=False, indent=1))

if __name__ == "__main__":
    main()
