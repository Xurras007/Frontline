#!/usr/bin/env python3
"""Lê os feeds RSS das fontes e grava site/noticias.json. Só usa a biblioteca padrão."""
import concurrent.futures as cf
import gzip, hashlib, html, json, re, unicodedata, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

# Para tirar ou pôr uma fonte, edite esta lista.
# escopo: "brasil" e "mundo" = feed já temático; "geral" = filtrado por palavras-chave.
# urls: endereços alternativos, o primeiro que responder é usado.
FONTES = [
    {"nome": "Agência Brasil", "lang": "pt", "tipo": "agência pública", "escopo": "geral", "cor": "#0a7d3c", "urls": [
        "https://agenciabrasil.ebc.com.br/rss/ultimasnoticias/feed.xml",
        "https://agenciabrasil.ebc.com.br/feed/ultimasnoticias/feed.xml"]},
    {"nome": "BBC News Brasil", "lang": "pt", "tipo": "emissora pública britânica", "escopo": "geral", "cor": "#b80000", "urls": [
        "https://feeds.bbci.co.uk/portuguese/rss.xml"]},
    {"nome": "DW Brasil", "lang": "pt", "tipo": "emissora pública alemã", "escopo": "geral", "cor": "#05688f", "urls": [
        "https://rss.dw.com/rdf/rss-br-all"]},
    {"nome": "Câmara dos Deputados", "lang": "pt", "tipo": "fonte oficial", "escopo": "brasil", "cor": "#1d6b45", "urls": [
        "https://www.camara.leg.br/noticias/rss/dinamico/POLITICA",
        "https://www.camara.leg.br/noticias/rss/ultimas-noticias",
        "http://www2.camara.gov.br/agencia-app/agenciaCamaraRSS/POLITICA"]},
    {"nome": "Senado Notícias", "lang": "pt", "tipo": "fonte oficial", "escopo": "brasil", "cor": "#1f4e8c", "urls": [
        "https://www12.senado.leg.br/noticias/feed/todasnoticias/RSS",
        "https://www12.senado.leg.br/noticias/rss"]},
    {"nome": "BBC World", "lang": "en", "tipo": "emissora pública britânica", "escopo": "mundo", "cor": "#b80000", "urls": [
        "https://feeds.bbci.co.uk/news/world/rss.xml"]},
    {"nome": "The Guardian", "lang": "en", "tipo": "jornal britânico", "escopo": "mundo", "cor": "#052962", "urls": [
        "https://www.theguardian.com/world/rss"]},
    {"nome": "NPR World", "lang": "en", "tipo": "rádio pública dos EUA", "escopo": "mundo", "cor": "#7a3db8", "urls": [
        "https://feeds.npr.org/1004/rss.xml"]},
    {"nome": "DW English", "lang": "en", "tipo": "emissora pública alemã", "escopo": "mundo", "cor": "#05688f", "urls": [
        "https://rss.dw.com/rdf/rss-en-world", "https://rss.dw.com/rdf/rss-en-all"]},
    {"nome": "Al Jazeera", "lang": "en", "tipo": "emissora financiada pelo Catar", "escopo": "mundo", "cor": "#a86f12", "urls": [
        "https://www.aljazeera.com/xml/rss/all.xml"]},
    {"nome": "g1", "lang": "pt", "tipo": "portal privado (Globo)", "escopo": "geral", "cor": "#c4170c", "juntar": True, "urls": [
        "https://g1.globo.com/rss/g1/politica/",
        "https://g1.globo.com/rss/g1/mundo/"]},
    {"nome": "Folha de S.Paulo", "lang": "pt", "tipo": "jornal privado (Grupo Folha)", "escopo": "geral", "cor": "#444444", "juntar": True, "urls": [
        "https://feeds.folha.uol.com.br/poder/rss091.xml",
        "https://feeds.folha.uol.com.br/mundo/rss091.xml"]},
    {"nome": "Prensa Latina", "lang": "en", "tipo": "agência estatal de Cuba", "escopo": "mundo", "cor": "#1b3a8a", "urls": [
        "https://www.plenglish.com/feed/",
        "https://www.plenglish.com/rss/"]},
    {"nome": "ONU News Português", "dias": 14, "limite": 12, "lang": "pt", "tipo": "agência oficial da ONU", "escopo": "mundo", "cor": "#009edb", "urls": [
        "https://news.un.org/feed/subscribe/pt/news/all/rss.xml"]},
    {"nome": "ONU News English", "dias": 14, "limite": 12, "lang": "en", "tipo": "agência oficial da ONU", "escopo": "mundo", "cor": "#009edb", "urls": [
        "https://news.un.org/feed/subscribe/en/news/all/rss.xml"]},
    {"nome": "Agência Pública", "dias": 14, "limite": 12, "lang": "pt", "tipo": "jornalismo investigativo sem fins lucrativos", "escopo": "geral", "amplo": True, "cor": "#e94f37", "urls": [
        "https://apublica.org/feed/"]},
    {"nome": "Nexo Jornal", "lang": "pt", "tipo": "jornal digital privado independente", "escopo": "geral", "amplo": True, "cor": "#1a1a2e", "urls": [
        "https://www.nexojornal.com.br/rss.xml"]},
    {"nome": "Poder360", "lang": "pt", "tipo": "jornal digital privado", "escopo": "geral", "amplo": True, "cor": "#d32f2f", "urls": [
        "https://www.poder360.com.br/feed/"]},
    {"nome": "InfoMoney", "lang": "pt", "tipo": "portal privado de economia (grupo XP)", "escopo": "geral", "amplo": True, "cor": "#0b3d66", "urls": [
        "https://www.infomoney.com.br/feed/"]},
    {"nome": "Mongabay Brasil", "dias": 14, "limite": 12, "lang": "pt", "tipo": "jornalismo ambiental sem fins lucrativos", "escopo": "geral", "amplo": True, "cor": "#2e7d32", "urls": [
        "https://brasil.mongabay.com/feed/"]},
    {"nome": "The Conversation Brasil", "dias": 14, "limite": 12, "lang": "pt", "tipo": "divulgação acadêmica sem fins lucrativos", "escopo": "geral", "amplo": True, "cor": "#d8352a", "urls": [
        "https://theconversation.com/br/articles.atom"]},
    {"nome": "The Conversation", "dias": 14, "limite": 12, "lang": "en", "tipo": "divulgação acadêmica sem fins lucrativos", "escopo": "mundo", "cor": "#d8352a", "urls": [
        "https://theconversation.com/global/articles.atom"]},
    {"nome": "Vatican News", "lang": "pt", "tipo": "mídia oficial da Santa Sé (Igreja Católica)", "escopo": "mundo", "cor": "#8a6d1d", "urls": [
        "https://www.vaticannews.va/pt.rss.xml"]},
    {"nome": "CBC News", "lang": "en", "tipo": "emissora pública canadense", "escopo": "mundo", "cor": "#c8102e", "urls": [
        "https://www.cbc.ca/webfeed/rss/rss-world"]},
    {"nome": "ABC News Austrália", "lang": "en", "tipo": "emissora pública australiana", "escopo": "mundo", "cor": "#0057a8", "urls": [
        "https://www.abc.net.au/news/feed/45910/rss.xml",
        "https://www.abc.net.au/news/feed/51120/rss.xml"]},
    {"nome": "PBS NewsHour", "lang": "en", "tipo": "emissora pública dos EUA", "escopo": "mundo", "cor": "#2638c4", "urls": [
        "https://www.pbs.org/newshour/feeds/rss/world",
        "https://www.pbs.org/newshour/feeds/rss/headlines"]},
    {"nome": "Sky News", "lang": "en", "tipo": "emissora privada britânica (Comcast)", "escopo": "mundo", "cor": "#7b1fa2", "urls": [
        "https://feeds.skynews.com/feeds/rss/world.xml"]},
]

# Avisos. "sempre": mostrado em toda notícia da fonte.
# "casa": mostrado quando o título ou trecho fala de quem controla ou abriga a fonte.
AVISOS = {
    "Prensa Latina": {"sempre": "Agência do Estado cubano, sem independência editorial segundo o State Media Monitor. Pode ter viés.",
                      "casa": (r"cuba|havana", "Fala de Cuba: a fonte é parte interessada.")},
    "Al Jazeera": {"casa": (r"qatar|catar|doha", "Fala do Catar, que financia a emissora.")},
    "Agência Brasil": {"casa": (r"lula|planalto|governo federal", "Agência do governo federal falando do próprio governo.")},
    "Senado Notícias": {"casa": (r"senado|senador", "Canal oficial falando da própria instituição.")},
    "Câmara dos Deputados": {"casa": (r"camara|deputad", "Canal oficial falando da própria instituição.")},
    "BBC News Brasil": {"casa": (r"reino unido|britanic", "Emissora pública britânica falando do Reino Unido.")},
    "BBC World": {"casa": (r"\buk\b|britain|british", "Emissora pública britânica falando do Reino Unido.")},
    "DW Brasil": {"casa": (r"alemanha|alema[o ]", "Emissora pública alemã falando da Alemanha.")},
    "DW English": {"casa": (r"german", "Emissora pública alemã falando da Alemanha.")},
    "NPR World": {"casa": (r"\bu\.?s\.?\b|united states|american|washington|white house", "Rádio dos EUA falando dos EUA.")},
    "Vatican News": {"sempre": "Mídia oficial da Santa Sé: representa a posição da Igreja Católica.",
                     "casa": (r"papa|vaticano|igreja catolica", "Fala da Igreja Católica: a fonte é parte interessada.")},
    "ONU News Português": {"casa": (r"\bonu\b|nacoes unidas", "Canal oficial da ONU falando da própria organização.")},
    "ONU News English": {"casa": (r"\bun\b|united nations", "Canal oficial da ONU falando da própria organização.")},
    "CBC News": {"casa": (r"canad", "Emissora pública canadense falando do Canadá.")},
    "ABC News Austrália": {"casa": (r"australi", "Emissora pública australiana falando da Austrália.")},
    "PBS NewsHour": {"casa": (r"\bu\.?s\.?\b|united states|american|washington|white house", "Emissora dos EUA falando dos EUA.")},
    "Sky News": {"casa": (r"\buk\b|britain|british", "Emissora britânica falando do Reino Unido.")},
    "InfoMoney": {"casa": (r"\bxp\b", "Portal do grupo XP falando de empresa do próprio grupo.")},
}

BRASIL = ("lula bolsonaro congresso senado senador deputad camara stf supremo tse planalto ministro ministra ministerio "
          "governo governador prefeit eleicao eleicoes eleitoral partido politica reforma orcamento pec presidente "
          "itamaraty haddad alckmin tarcisio").split()
MUNDO = ("guerra conflito onu otan china russia ucrania israel gaza palestin iran trump eua estados+unidos europa "
         "uniao+europeia argentina venezuela diploma sanc tarifa cupula brics g20 mercosul putin zelensky "
         "eleicoes governo presidente geopolit militar cessar-fogo").split()
FORA = re.compile(r"\b(futebol|campeonato|copa do|jogador|novela|horoscopo|loteria|mega-sena|celebridade|"
                  r"football|soccer|tennis|cricket|olympics|movie|celebrity)\b|/sports?/|/esportes?/|/culture/")
# Nas fontes gerais em português, "mundo" precisa de um assunto estrangeiro.
ESTRANGEIRO = set(MUNDO) - {"eleicoes", "governo", "presidente", "militar", "tarifa", "diploma"}

def normal(texto):
    return unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()

def tem(texto, termos):
    for t in termos:
        t = t.replace("+", " ")
        fim = r"\b" if len(t) <= 4 else ""
        if re.search(r"\b" + re.escape(t) + fim, texto):
            return True
    return False

def limpar(s):
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s or "")
    s = html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s)))
    return re.sub(r"\s+", " ", s).strip()

def web(url):
    url = html.unescape((url or "").strip())
    if url.startswith("//"):
        url = "https:" + url
    return url if re.match(r"https?://", url, re.I) else ""

def local(tag):
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""

def data_de(s):
    if not s:
        return None
    for pt, en in (("Fev", "Feb"), ("Abr", "Apr"), ("Mai", "May"), ("Ago", "Aug"), ("Set", "Sep"), ("Out", "Oct"), ("Dez", "Dec")):
        s = re.sub(rf"\b{pt}\b", en, s)
    try:
        d = parsedate_to_datetime(s.strip())
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)

def imagem(campos, brutos):
    melhor, largura = "", -1
    for el in campos:
        nome, tipo = local(el.tag), (el.get("type") or "")
        if nome in ("content", "thumbnail", "enclosure") and el.get("url"):
            if tipo and not tipo.startswith("image"):
                continue
            if el.get("medium") not in (None, "image"):
                continue
            w = int(el.get("width") or 0) if (el.get("width") or "0").isdigit() else 0
            if w > largura:
                melhor, largura = el.get("url"), w
    if not melhor:
        for el in campos:
            if local(el.tag) in ("imagem-destaque", "image") and web(el.text):
                return web(el.text)
        m = re.search(r"""<img[^>]+src=["']([^"']+)""", brutos)
        melhor = m.group(1) if m else ""
    melhor = web(melhor)
    # logotipos e pixels de contagem não servem como foto
    if re.search(r"logo|pixel|1x1|ebc\.gif|\.gif($|\?)", melhor, re.I):
        return ""
    # a BBC manda miniatura de 240px; o mesmo endereço existe maior
    return re.sub(r"(ichef\.bbci\.co\.uk/(?:ace/(?:standard|ws)|news))/240/", r"\1/800/", melhor)

CATEGORIAS = [
    ("Meio ambiente", "clima ambiental ambiente floresta amazonia desmatamento aquecimento biodiversidade carbono poluicao enchente seca queimada manguezal rio mar oceano"),
    ("Economia", "economia economico mercado bolsa dolar juros inflacao banco investimento financa fiscal imposto tributo pib emprego salario comercio industria agronegocio petroleo energia preco"),
    ("Saúde", "saude vacina doenca hospital sus pandemia virus cancer medicamento tratamento"),
    ("Ciência", "ciencia cientifico pesquisa estudo universidade espaco nasa tecnologia inteligencia artificial"),
    ("Cultura", "cultura arte livro filme musica teatro museu literatura festival"),
    ("Política", "politica congresso senado camara deputado eleicao eleicoes governo presidente ministro partido stf supremo democracia"),
    ("Mundo", "guerra conflito onu china russia ucrania israel gaza iran trump europa venezuela argentina"),
]

def categoria_de(titulo, resumo, tags):
    texto = normal(f"{titulo} {resumo} {' '.join(tags)}")
    for nome, termos in CATEGORIAS:
        if tem(texto, termos.split()):
            return nome
    return "Sociedade"

def classificar(fonte, titulo, resumo, link):
    texto = normal(f"{titulo} {resumo}")
    if FORA.search(texto + " " + link.lower()):
        return None
    if fonte["escopo"] != "geral":
        return fonte["escopo"]
    if tem(texto, ESTRANGEIRO):
        return "mundo"
    if tem(texto, BRASIL):
        return "brasil"
    # fontes amplas (economia, ambiente, ciência...): entra, com o tema padrão do idioma
    if fonte.get("amplo"):
        return "brasil" if fonte["lang"] == "pt" else "mundo"
    return None

def aviso(nome, titulo, resumo):
    regra = AVISOS.get(nome, {})
    partes = [regra["sempre"]] if "sempre" in regra else []
    if "casa" in regra and re.search(regra["casa"][0], normal(f"{titulo} {resumo}")):
        partes.append(regra["casa"][1])
    return " ".join(partes)

# Para achar a mesma notícia em outras fontes, palavras equivalentes em PT e EN viram uma só.
SINONIMOS = {"eua": "us usa estados unidos united states american americano washington trump",
             "ataque": "ataques attack attacks strike strikes bombardeio bombing bombs bombardeia atacam ataca",
             "guerra": "war", "russia": "russian russo russa moscow moscou kremlin", "ucrania": "ukraine ukrainian ucraniano",
             "china": "chinese chines beijing pequim", "cuba": "cuban cubano cubana havana", "israel": "israeli israelense",
             "gaza": "palestinians palestinos", "ira": "iran iranian iraniano tehran", "eleicao": "eleicoes election elections vote",
             "condena": "condemns condemn condemnation condenam repudia", "brasil": "brazil brazilian brasileiro",
             "venezuela": "venezuelan venezuelano", "europa": "europe european europeu", "tarifa": "tarifas tariff tariffs",
             "acordo": "deal agreement", "paz": "peace", "cessar": "ceasefire", "presidente": "president",
             "governo": "government", "morte": "mortes mortos killed dead dies morre"}
CANON = {palavra: chave for chave, lista in SINONIMOS.items() for palavra in lista.split()}
VAZIAS = set("a o as os de da do das dos em no na nos nas e que um uma para por com sobre apos diz afirma fala mais se ao "
             "the of in on to and for with after says say is are as at by from new over its it his her will be has have "
             "estados unidos united".split()) - {"estados", "unidos", "united"}

def chaves(titulo):
    texto = normal(titulo).replace("estados unidos", "eua").replace("united states", "eua").replace("u.s.", "eua")
    return {CANON.get(p, p) for p in re.findall(r"[a-z0-9]+", texto) if p not in VAZIAS and len(p) > 1}

def relacionar(itens):
    marcas = [(i, chaves(i["titulo"]), data_de(i["data"])) for i in itens]
    for item, a, quando in marcas:
        achados = {}
        for outro, b, outra in marcas:
            if outro["fonte"] == item["fonte"] or (quando and outra and abs(quando - outra) > timedelta(hours=48)):
                continue
            comuns = len(a & b)
            nota = comuns / len(a | b) if a | b else 0
            if (comuns >= 3 and nota >= 0.18) or (comuns >= 2 and nota >= 0.35):
                if nota > achados.get(outro["fonte"], (0, ""))[0]:
                    achados[outro["fonte"]] = (nota, outro["id"])
        item["relacionadas"] = [i for _, i in sorted(achados.values(), reverse=True)[:6]]

def interpretar(fonte, xml, agora):
    raiz = ET.fromstring(xml)
    itens = []
    for no in (e for e in raiz.iter() if local(e.tag) in ("item", "entry")):
        campos = list(no.iter())[1:]
        def texto(*nomes):
            for n in nomes:
                for el in no:
                    if local(el.tag) == n and (el.text or "").strip():
                        return el.text.strip()
            return ""
        link = texto("link")
        if not link:
            link = next((el.get("href") for el in no if local(el.tag) == "link"
                         and el.get("rel") in (None, "alternate") and el.get("href")), "")
        link, titulo = web(link), limpar(texto("title"))
        if not link or not titulo:
            continue
        brutos = " ".join(texto(n) for n in ("description", "encoded", "content", "summary"))
        resumo = limpar(texto("description", "summary", "encoded", "content"))
        if len(resumo) > 1200:
            resumo = resumo[:1200].rsplit(" ", 1)[0] + "…"
        data = data_de(texto("pubdate", "date", "published", "updated"))
        if data and data < agora - timedelta(days=fonte.get("dias", 4)):
            continue
        tema = classificar(fonte, titulo, resumo, link)
        if not tema:
            continue
        itens.append({
            "id": hashlib.sha1(link.encode()).hexdigest()[:14],
            "titulo": titulo, "resumo": resumo, "link": link,
            "imagem": imagem(campos, html.unescape(brutos)),
            "aviso": aviso(fonte["nome"], titulo, resumo),
            "data": min(data, agora).astimezone(timezone.utc).isoformat() if data else None,
            "fonte": fonte["nome"], "tipo": fonte["tipo"], "cor": fonte["cor"],
            "lang": fonte["lang"], "tema": tema,
            "categoria": categoria_de(titulo, resumo, [el.text or "" for el in no if local(el.tag) == "category"]),
        })
    itens.sort(key=lambda i: i["data"] or "", reverse=True)
    return itens[:fonte.get("limite", 25)]

def baixar(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; FrontlineRSS/1.0)"})
    with urllib.request.urlopen(pedido, timeout=25) as r:
        dados = r.read(5_000_000)
    if dados[:2] == b"\x1f\x8b":  # alguns servidores mandam gzip sem avisar
        dados = gzip.decompress(dados)
    return dados

# Página de cada portal, de onde sai o ícone oficial usado na "conta".
SITES = {
    "Agência Brasil": "https://agenciabrasil.ebc.com.br/",
    "BBC News Brasil": "https://www.bbc.com/portuguese",
    "DW Brasil": "https://www.dw.com/pt-br/",
    "Câmara dos Deputados": "https://www.camara.leg.br/noticias/",
    "Senado Notícias": "https://www12.senado.leg.br/noticias",
    "BBC World": "https://www.bbc.com/news",
    "The Guardian": "https://www.theguardian.com/international",
    "NPR World": "https://www.npr.org/",
    "DW English": "https://www.dw.com/en/",
    "Al Jazeera": "https://www.aljazeera.com/",
    "g1": "https://g1.globo.com/",
    "Folha de S.Paulo": "https://www.folha.uol.com.br/",
    "Prensa Latina": "https://www.plenglish.com/",
    "ONU News Português": "https://news.un.org/pt/",
    "ONU News English": "https://news.un.org/en/",
    "Agência Pública": "https://apublica.org/",
    "Nexo Jornal": "https://www.nexojornal.com.br/",
    "Poder360": "https://www.poder360.com.br/",
    "InfoMoney": "https://www.infomoney.com.br/",
    "Mongabay Brasil": "https://brasil.mongabay.com/",
    "The Conversation Brasil": "https://theconversation.com/br",
    "The Conversation": "https://theconversation.com/global",
    "Vatican News": "https://www.vaticannews.va/pt.html",
    "CBC News": "https://www.cbc.ca/news",
    "ABC News Austrália": "https://www.abc.net.au/news",
    "PBS NewsHour": "https://www.pbs.org/newshour/",
    "Sky News": "https://news.sky.com/",
}

def icone(site):
    """Endereço do ícone que o próprio portal declara; se não der, o favicon padrão."""
    try:
        pagina = baixar(site).decode("utf-8", "ignore")
    except Exception:
        pagina = ""
    achados = []
    for marca in re.findall(r"<link\b[^>]*>", pagina, re.I):
        attr = {k.lower(): v for k, _, v in re.findall(r"""([\w-]+)\s*=\s*(["'])(.*?)\2""", marca)}
        rel, href = attr.get("rel", "").lower(), attr.get("href", "")
        if "icon" not in rel or "mask" in rel or not href:
            continue
        lado = re.match(r"\d+", attr.get("sizes", ""))
        achados.append(("apple-touch" in rel, int(lado.group()) if lado else 0, href))
    href = max(achados)[2] if achados else "/favicon.ico"
    return web(urljoin(site, html.unescape(href)))

def coletar(fonte, agora):
    erro = "sem notícias recentes"
    juntos = []
    for url in fonte["urls"]:
        try:
            itens = interpretar(fonte, baixar(url), agora)
            juntos += itens
            if itens and not fonte.get("juntar"):
                break  # endereços alternativos: basta o primeiro que responder
        except Exception as e:  # uma fonte fora do ar não derruba as outras
            erro = f"{type(e).__name__}: {e}"[:120]
    juntos.sort(key=lambda i: i["data"] or "", reverse=True)
    return juntos[:fonte.get("limite", 25)], None if juntos else erro

def main(destino="site/noticias.json"):
    agora = datetime.now(timezone.utc)
    todos, vistos, status = [], set(), []
    with cf.ThreadPoolExecutor(6) as pool:
        icones = dict(zip(SITES, pool.map(icone, SITES.values())))
        for fonte, (itens, erro) in zip(FONTES, pool.map(lambda f: coletar(f, agora), FONTES)):
            status.append({"nome": fonte["nome"], "tipo": fonte["tipo"], "lang": fonte["lang"], "escopo": fonte["escopo"],
                           "quantidade": len(itens), "erro": erro,
                           "icone": icones.get(fonte["nome"], ""), "cor": fonte["cor"]})
            print(f"{fonte['nome']}: {len(itens)}" + (f"  ({erro})" if erro else ""))
            for i in itens:
                i["icone"] = icones.get(fonte["nome"], "")
                chave = re.sub(r"\W+", "", normal(i["titulo"]))
                if i["id"] in vistos or chave in vistos:
                    continue
                vistos.update((i["id"], chave))
                todos.append(i)
    if not todos:
        raise SystemExit("Nenhuma fonte respondeu; a versão publicada anterior foi mantida.")
    todos.sort(key=lambda i: i["data"] or "", reverse=True)
    relacionar(todos)
    with open(destino, "w", encoding="utf-8") as f:
        json.dump({"atualizado": agora.isoformat(), "fontes": status, "itens": todos}, f, ensure_ascii=False)
    print(f"Total: {len(todos)}")

if __name__ == "__main__":
    main()
