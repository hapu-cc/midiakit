"""Mantém a seção CASTING do site (hapucc.com/casting) em dia com a planilha.

Rodar DEPOIS do gerar.py (usa os dados do Instagram que ele salvou em _gerador/dados/).
A chave do Wix vem da variável de ambiente WIX_KEY. Nunca grave a chave neste repositório (ele é público).

    WIX_KEY=... python3 _gerador/sync_wix.py --planilha DASH.xlsx [--teste]

Regras:
- Entra no site quem está ATIVO na planilha, tem Instagram e não está em "excluir" do ajustes.json.
- Sai do site quem não está mais ATIVO.
- Quem já está no site NÃO é alterado (foto, tag, link e ordem editados à mão ficam como estão).
- Quem entra: foto de perfil do Instagram, tag = nichos em caps, link = rede com mais seguidores,
  vai para o fim da lista.
- --teste mostra o que faria, sem mudar nada.
Escreve o resumo em _gerador/dados/relatorio_wix.json.
"""
import json, os, re, sys, urllib.request, urllib.parse, time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from gerar import le_planilha, slug, handle  # noqa: E402

SITE = "dafb3e78-d7be-4810-b814-f21722ecec3a"
COLECAO = "casting"
ARGS = sys.argv[1:]
TESTE = "--teste" in ARGS


def arg(n): return ARGS[ARGS.index(n) + 1] if n in ARGS else None


def call(method, path, body=None):
    req = urllib.request.Request("https://www.wixapis.com" + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": os.environ["WIX_KEY"].strip(), "wix-site-id": SITE,
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Wix {e.code}: {e.read().decode()[:300]}")


def itens():
    return call("POST", "/wix-data/v2/items/query",
                {"dataCollectionId": COLECAO, "query": {"paging": {"limit": 100}}})["dataItems"]


def importa_foto(url, nome):
    f = call("POST", "/site-media/v1/files/import", {"url": url, "mediaType": "IMAGE", "displayName": nome})["file"]
    for _ in range(20):
        if f.get("operationStatus") == "READY" and f.get("media", {}).get("image"): break
        time.sleep(3); f = call("GET", f"/site-media/v1/files/{urllib.parse.quote(f['id'])}")["file"]
    im = f["media"]["image"]["image"]
    return (f"wix:image://v1/{im['id']}/{im.get('filename') or nome}"
            f"#originWidth={im['width']}&originHeight={im['height']}")


def tag(nichos_txt):
    p = [x.strip().upper() for x in re.split(r";|,|/", nichos_txt or "") if x.strip()][:2]
    return " & ".join(p) or "CRIADOR DE CONTEÚDO"


def main():
    aj = json.load(open(f"{AQUI}/ajustes.json"))
    influs, _ = le_planilha(arg("--planilha"))
    ativos = {}
    for i in influs:
        nome = str(i["NOME ARTÍSTICO"]).strip()
        if i["STATUS NO CASTING"] == "ATIVO" and handle(i["INSTAGRAM"]) and nome not in aj.get("excluir", []):
            ativos[slug(nome)] = (nome, i)
    no_site = {it["data"].get("slug"): it for it in itens()}
    rel = {"entrou": [], "saiu": [], "erros": [], "teste": TESTE}

    for sl, it in no_site.items():
        if sl not in ativos:
            nome = it["data"].get("title")
            try:
                if not TESTE: call("DELETE", f"/wix-data/v2/items/{it['id']}?dataCollectionId={COLECAO}")
                rel["saiu"].append(nome)
            except Exception as ex: rel["erros"].append(f"{nome}: {ex}")

    prox = max([it["data"].get("ordem") or 0 for it in no_site.values()] + [0]) + 1
    for sl, (nome, i) in ativos.items():
        if sl in no_site: continue
        try:
            d = json.load(open(f"{AQUI}/dados/{sl}.json"))
            ig = handle(i["INSTAGRAM"]); seg_ig = d.get("followers_count") or 0
            tk = re.search(r"tiktok\.com/@([A-Za-z0-9_.]+)", i["TIKTOK"] or "")
            seg_tt = aj.get("influs", {}).get(nome, {}).get("tiktok_seguidores") or 0
            link = (f"https://www.tiktok.com/@{tk.group(1)}" if tk and seg_tt > seg_ig
                    else f"https://www.instagram.com/{ig}/")
            dado = {"title": nome, "tag": tag(i["NICHOS"]), "slug": sl, "link": link, "ordem": prox}
            if not TESTE: dado["foto"] = importa_foto(d["profile_picture_url"], f"{sl}.jpg"); call(
                "POST", "/wix-data/v2/items", {"dataCollectionId": COLECAO, "dataItem": {"data": dado}})
            rel["entrou"].append(f"{nome} ({dado['tag']}, link {'TikTok' if 'tiktok' in link else 'Instagram'})")
            prox += 1
        except Exception as ex: rel["erros"].append(f"{nome}: {ex}")

    json.dump(rel, open(f"{AQUI}/dados/relatorio_wix.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(rel, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
