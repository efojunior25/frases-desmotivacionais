#!/usr/bin/env python3
"""Gera o site estático em dist/ a partir de config.json e frases.json.

Uso: python3 build.py
Requer: Pillow (pip install pillow)
"""
import hashlib
import json
import math
import re
import shutil
import unicodedata
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import quote

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent
DIST = RAIZ / "dist"
FONTE_TITULO = RAIZ / "fontes" / "ArchivoBlack-Regular.ttf"
FONTE_TEXTO = RAIZ / "fontes" / "WorkSans.ttf"

# (fundo, texto) de cada cartão de frase
PALETAS = [
    ("#1E1C19", "#F4F0E8"),
    ("#E0B13A", "#1E1C19"),
    ("#3A5A78", "#FFFFFF"),
    ("#B5462F", "#FFFFFF"),
    ("#F4F0E8", "#1E1C19"),
    ("#2F6B4F", "#FFFFFF"),
]

CONFIG = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
DADOS = json.loads((RAIZ / "frases.json").read_text(encoding="utf-8"))
URL = CONFIG["url"].rstrip("/")
NOME = CONFIG["nome"]
DOMINIO = re.sub(r"^https?://", "", URL)
ANUNCIOS = CONFIG.get("anuncios", {})
POR_PAGINA = int(CONFIG.get("frases_por_pagina", 10))
DATA_POLITICA = "29/12/2026"  # data da última mudança no texto da política de privacidade
VERSAO_IMG = "2"  # aumente quando o desenho das imagens mudar: o navegador guarda /img/ por 30 dias
TEXTOS = json.loads((RAIZ / "textos.json").read_text(encoding="utf-8"))
ICONES = json.loads((RAIZ / "icones.json").read_text(encoding="utf-8"))


def slugify(texto, limite=70):
    s = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    if len(s) > limite:
        s = s[:limite].rsplit("-", 1)[0]
    return s


# ---------- dados ----------

CATEGORIAS = {c["slug"]: c for c in DADOS["categorias"]}
FRASES = []
_usados = set()
for i, f in enumerate(DADOS["frases"]):
    if f["categoria"] not in CATEGORIAS:
        raise SystemExit(f"Categoria desconhecida na frase {i + 1}: {f['categoria']}")
    slug = base = slugify(f["texto"])
    n = 2
    while slug in _usados:
        slug, n = f"{base}-{n}", n + 1
    _usados.add(slug)
    FRASES.append({**f, "slug": slug, "num": i + 1})
FRASES.reverse()  # as mais novas (fim do arquivo) aparecem primeiro
for c in CATEGORIAS.values():
    c["frases"] = [f for f in FRASES if f["categoria"] == c["slug"]]


# ---------- imagens ----------

def paleta(frase):
    h = int(hashlib.md5(frase["slug"].encode()).hexdigest(), 16)
    return PALETAS[h % len(PALETAS)]


def quebrar(draw, texto, fonte, largura):
    linhas, atual = [], ""
    for palavra in texto.split():
        teste = f"{atual} {palavra}".strip()
        if draw.textlength(teste, font=fonte) <= largura or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = palavra
    linhas.append(atual)
    return linhas


def desenhar(frase, W, H, margem, rodape, tam_max, marca_tam):
    """Desenha a frase centralizada num cartão W x H, com a marca do site embaixo."""
    fundo, cor = paleta(frase)
    img = Image.new("RGB", (W, H), fundo)
    d = ImageDraw.Draw(img)
    area_w, area_h = W - 2 * margem, H - 2 * margem - rodape
    for tam in range(tam_max, 40, -4):
        fonte = ImageFont.truetype(str(FONTE_TITULO), tam)
        linhas = quebrar(d, frase["texto"], fonte, area_w)
        altura_linha = int(tam * 1.18)
        # confere a largura também: a quebra não parte palavras, e uma palavra comprida sairia da imagem
        cabe_na_largura = all(d.textlength(linha, font=fonte) <= area_w for linha in linhas)
        if cabe_na_largura and altura_linha * len(linhas) <= area_h:
            break
    else:
        raise SystemExit(f"A frase nº {frase['num']} não cabe na imagem {W}x{H}: {frase['texto']}")
    y = (H - rodape - altura_linha * len(linhas)) // 2
    for linha in linhas:
        d.text((margem, y), linha, font=fonte, fill=cor)
        y += altura_linha
    marca = ImageFont.truetype(str(FONTE_TEXTO), marca_tam)
    try:
        marca.set_variation_by_name("SemiBold")
    except Exception:
        pass
    d.text((margem, H - margem - 10), DOMINIO, font=marca, fill=cor)
    return img


def gerar_imagem(frase, destino_jpg, destino_webp):
    img = desenhar(frase, 1080, 1080, 110, 90, 112, 34)
    img.save(destino_jpg, "JPEG", quality=86, optimize=True, progressive=True)
    img.resize((540, 540), Image.LANCZOS).save(destino_webp, "WEBP", quality=82)


def gerar_vertical(frase, destino_jpg):
    """Versão 1000 x 1500 (proporção 2:3), para o Pinterest."""
    img = desenhar(frase, 1000, 1500, 100, 120, 140, 34)
    img.save(destino_jpg, "JPEG", quality=86, optimize=True, progressive=True)


# ---------- html ----------

def protegido(codigo):
    """Anúncio só é escrito na página se o visitante já aceitou os cookies.

    O código entra com document.write durante a leitura da página, porque anúncios
    que usam document.write não funcionam quando são criados depois do carregamento.
    Por isso, ao aceitar, o app.js recarrega a página.
    """
    if not codigo:
        return ""
    trecho = json.dumps(codigo).replace("</", "<\\/").replace("<!--", "<\\!--")
    return (
        "<script>try{if(localStorage.getItem('cookies')==='sim')document.write("
        + trecho
        + ")}catch(e){}</script>"
    )


def gate_responsivo(codigo_pc, codigo_celular):
    """Escreve o anúncio de celular (320x50) ou o de computador (728x90), conforme a largura da tela.

    Só um dos dois é carregado. A escolha é feita quando a página é lida.
    """
    pc = json.dumps(codigo_pc).replace("</", "<\\/").replace("<!--", "<\\!--")
    cel = json.dumps(codigo_celular).replace("</", "<\\/").replace("<!--", "<\\!--")
    return (
        "<script>try{if(localStorage.getItem('cookies')==='sim')document.write("
        "matchMedia('(max-width: 767px)').matches?" + cel + ":" + pc
        + ")}catch(e){}</script>"
    )


def anuncio(chave, classe, chave_celular=None):
    pc = ANUNCIOS.get(chave, "").strip()
    cel = ANUNCIOS.get(chave_celular, "").strip() if chave_celular else ""
    codigo = gate_responsivo(pc, cel) if (pc and cel) else protegido(pc)
    return f'<div class="anuncio {classe}">{codigo}</div>' if codigo else ""


def adsense(chave):
    """Bloco do AdSense. Como os outros anúncios, só entra depois do aceite dos cookies."""
    cliente, bloco = CONFIG.get("adsense_cliente"), CONFIG.get("adsense_blocos", {}).get(chave)
    if not (cliente and bloco):
        return ""
    codigo = (
        f'<ins class="adsbygoogle" style="display:block" data-ad-client="{escape(cliente)}" '
        f'data-ad-slot="{escape(bloco)}" data-ad-format="auto" data-full-width-responsive="true"></ins>'
        "<script>(adsbygoogle = window.adsbygoogle || []).push({});</script>"
    )
    return f'<div class="adsense">{protegido(codigo)}</div>'


def url_frase(f):
    return f"/frase/{f['slug']}/"


LOGO_SVG = (
    '<svg class="logo-marca" viewBox="0 0 64 64" aria-hidden="true"><rect width="64" height="64" rx="14" fill="#E0B13A"/>'
    '<path d="M20 46c4-6 20-6 24 0" stroke="#1E1C19" stroke-width="5" fill="none" stroke-linecap="round"/>'
    '<circle cx="23" cy="27" r="4" fill="#1E1C19"/><circle cx="41" cy="27" r="4" fill="#1E1C19"/></svg>'
)
DADO_SVG = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<rect x="3" y="3" width="18" height="18" rx="4"/><circle cx="8.5" cy="8.5" r="1.2" fill="currentColor"/>'
    '<circle cx="15.5" cy="15.5" r="1.2" fill="currentColor"/><circle cx="12" cy="12" r="1.2" fill="currentColor"/></svg>'
)
BAIXAR_SVG = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/></svg>'
)


def icone(nome):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="{ICONES[nome]}"/></svg>'


def pagina(titulo, descricao, caminho, corpo, imagem=None, tipo="website", indexar=True, ativo=None, destaque=""):
    canonica = URL + caminho
    og_img = imagem or f"{URL}/og-padrao.jpg?v={VERSAO_IMG}"
    analytics = ""
    if CONFIG.get("cloudflare_analytics_token"):
        analytics = (
            '<script defer src="https://static.cloudflareinsights.com/beacon.min.js" '
            f'data-cf-beacon=\'{{"token": "{escape(CONFIG["cloudflare_analytics_token"])}"}}\'></script>'
        )
    adsense = ""
    if CONFIG.get("adsense_cliente"):
        # sem protegido(): o Google precisa achar o script no HTML para verificar o site
        adsense = (
            '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js'
            f'?client={escape(CONFIG["adsense_cliente"])}" crossorigin="anonymous"></script>'
        )
    atual = ' aria-current="page"'
    menu = "".join(
        f'<a href="/categoria/{c["slug"]}/"{atual if c["slug"] == ativo else ""}>{escape(c["nome"])}</a>'
        for c in CATEGORIAS.values()
    )
    cats_rodape = "".join(
        f'<li><a href="/categoria/{c["slug"]}/">{escape(c["nome"])}</a></li>' for c in CATEGORIAS.values()
    )
    robots = "" if indexar else '<meta name="robots" content="noindex">'
    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="p:domain_verify" content="8249fd675afd16f33506ae95bc6ed692">
<title>{escape(titulo)}</title>
<meta name="description" content="{escape(descricao)}">
<link rel="canonical" href="{canonica}">
{robots}
<meta property="og:type" content="{tipo}">
<meta property="og:site_name" content="{escape(NOME)}">
<meta property="og:title" content="{escape(titulo)}">
<meta property="og:description" content="{escape(descricao)}">
<meta property="og:url" content="{canonica}">
<meta property="og:image" content="{og_img}">
<meta property="og:image:width" content="1080">
<meta property="og:image:height" content="1080">
<meta property="og:locale" content="pt_BR">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#1E1C19">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/fontes/ArchivoBlack-Regular.ttf" as="font" type="font/ttf" crossorigin>
<link rel="stylesheet" href="/estilo.css">
{adsense}
{protegido(ANUNCIOS.get("cabecalho_html", ""))}
</head>
<body>
<header class="topo">
  <div class="topo-linha">
    <a class="logo" href="/">{LOGO_SVG}<span class="logo-texto"><span class="logo-nome">{escape(NOME)}</span><span class="logo-lema">pra acabar com o seu dia</span></span></a>
    <form class="busca" action="/busca/" role="search">
      <label class="oculto" for="q">Buscar frases</label>
      <input id="q" name="q" type="search" placeholder="Buscar: chefe, ex, segunda...">
    </form>
    <a class="aleatoria" href="/aleatoria/">{DADO_SVG}<span>Frase aleatória</span></a>
  </div>
  <nav class="categorias" aria-label="Categorias"><div class="categorias-linha">{menu}</div></nav>
</header>
{destaque}
{anuncio("topo", "anuncio-topo", "topo_celular")}
<div class="conteudo">
{corpo}
</div>
<footer class="rodape">
  {anuncio("rodape", "anuncio-rodape")}
  <div class="rodape-linha">
    <div class="rodape-marca">
      <a class="logo" href="/">{LOGO_SVG}<span class="logo-nome">{escape(NOME)}</span></a>
      <p>Frases desmotivacionais em imagens, prontas pra mandar no grupo da família. Humor, não leve a sério.</p>
    </div>
    <div>
      <h2>Categorias</h2>
      <ul class="rodape-lista">{cats_rodape}</ul>
    </div>
    <div>
      <h2>O site</h2>
      <ul class="rodape-lista">
        <li><a href="/aleatoria/">Frase aleatória</a></li>
        <li><a href="/textos/">Textos</a></li>
        <li><a href="/sobre/">Sobre</a></li>
        <li><a href="/contato/">Contato</a></li>
        <li><a href="/politica-de-privacidade/">Política de privacidade</a></li>
        <li><button class="link" type="button" id="gerenciar-cookies">Gerenciar cookies</button></li>
      </ul>
    </div>
  </div>
  <p class="rodape-copy">© {date.today().year} {escape(NOME)}</p>
</footer>
<div class="cookies" id="aviso-cookies" role="dialog" aria-label="Aviso de cookies" hidden>
  <p>Usamos cookies de empresas parceiras para exibir anúncios. Você aceita? Veja a <a href="/politica-de-privacidade/">política de privacidade</a>.</p>
  <div class="cookies-botoes"><button type="button" id="cookies-recusar">Recusar</button><button type="button" class="aceitar" id="cookies-aceitar">Aceitar</button></div>
</div>
<script src="/app.js" defer></script>
{analytics}
</body>
</html>
"""


def url_img(f, sufixo=".jpg"):
    return f"/img/{f['slug']}{sufixo}?v={VERSAO_IMG}"


def botoes_compartilhar(f, grande=False):
    link = URL + url_frase(f)
    texto = f"{f['texto']} {link}"
    img = URL + url_img(f)
    redes = [
        ("facebook", "Facebook", f"https://www.facebook.com/sharer/sharer.php?u={quote(link)}"),
        ("pinterest", "Pinterest", f"https://pinterest.com/pin/create/button/?url={quote(link)}&amp;media={quote(img)}&amp;description={quote(f['texto'])}"),
        ("x", "X", f"https://twitter.com/intent/tweet?url={quote(link)}"),
        ("telegram", "Telegram", f"https://t.me/share/url?url={quote(link)}"),
    ]
    icones = "".join(
        f'<a class="rede rede-{n}" href="{u}" target="_blank" rel="noopener" aria-label="Compartilhar no {r}" title="{r}">{icone(n)}</a>'
        for n, r, u in redes
    )
    classe = "compartilhar compartilhar-grande" if grande else "compartilhar"
    return f"""<div class="{classe}" data-link="{link}" data-img="{url_img(f)}" data-titulo="{escape(f['texto'])}">
  <a class="btn btn-whats" href="https://wa.me/?text={quote(texto)}" target="_blank" rel="noopener">{icone("whatsapp")}<span>Enviar no WhatsApp</span></a>
  <div class="redes">
    {icones}
    <button class="rede rede-instagram btn-nativo" type="button" hidden aria-label="Compartilhar no Instagram e outros apps" title="Instagram e outros">{icone("instagram")}</button>
    <a class="rede rede-baixar" href="{url_img(f)}" download="{f['slug']}.jpg" aria-label="Baixar imagem" title="Baixar imagem">{BAIXAR_SVG}</a>
  </div>
</div>"""


def imagem_frase(f, grande=False):
    src = url_img(f) if grande else url_img(f, "-540.webp")
    tam = 1080 if grande else 540
    carregamento = 'fetchpriority="high"' if grande else 'loading="lazy"'
    return (
        f'<img class="frase-img" src="{src}" width="{tam}" height="{tam}" {carregamento} '
        f'draggable="false" alt="{escape(f["texto"])}">'
    )


def cartao(f):
    c = CATEGORIAS[f["categoria"]]
    return f"""<article class="cartao">
  <a class="cartao-img" href="{url_frase(f)}">{imagem_frase(f)}</a>
  <div class="cartao-info">
    <div class="cartao-topo"><a class="rotulo" href="/categoria/{c['slug']}/">{escape(c['nome'])}</a><span class="numero">nº {f['num']}</span></div>
    <p class="cartao-texto">{escape(f['texto'])}</p>
    {botoes_compartilhar(f)}
    <a class="mais" href="/categoria/{c['slug']}/">Mais frases de {escape(c['nome'].lower())} →</a>
  </div>
</article>"""


def lateral():
    cats = "".join(
        f'<li><a href="/categoria/{c["slug"]}/"><span>{escape(c["nome"])}</span><span class="contagem">{len(c["frases"])}</span></a></li>'
        for c in CATEGORIAS.values()
    )
    dest = [f for f in FRASES if f.get("destaque")][:6]
    destaques = "".join(f'<li><a href="{url_frase(f)}">{imagem_frase(f)}</a></li>' for f in dest)
    return f"""<aside class="lateral">
  {anuncio("lateral", "anuncio-lateral")}
  <section class="caixa"><h2>Categorias</h2><ul class="lista-cats">{cats}</ul></section>
  <section class="caixa"><h2>Mais compartilhadas</h2><ul class="destaques">{destaques}</ul></section>
  {adsense("lateral")}
</aside>"""


def lista_com_anuncios(frases):
    partes = []
    for i, f in enumerate(frases):
        partes.append(cartao(f))
        if i == 2:
            partes.append(anuncio("entre_frases", "anuncio-meio"))
        if i == 5:
            partes.append(adsense("meio"))
    return "\n".join(partes)


def paginacao(base, atual, total):
    if total <= 1:
        return ""
    links = []
    for n in range(1, total + 1):
        href = base if n == 1 else f"{base}pagina/{n}/"
        if n == atual:
            links.append(f'<span aria-current="page">{n}</span>')
        else:
            links.append(f'<a href="{href}">{n}</a>')
    return f'<nav class="paginacao" aria-label="Páginas">{"".join(links)}</nav>'


def escrever(caminho, html):
    destino = DIST / caminho.strip("/") / "index.html" if caminho != "/" else DIST / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html, encoding="utf-8")


def bloco_destaque():
    f = next((x for x in FRASES if x.get("destaque")), FRASES[0])
    return f"""<section class="destaque">
  <div class="destaque-linha">
    <a class="destaque-img" href="{url_frase(f)}">{imagem_frase(f)}</a>
    <div class="destaque-texto">
      <p class="sobretitulo">Frase em destaque</p>
      <p class="destaque-chamada">{len(FRASES)} frases desmotivacionais pra mandar no grupo da família, no grupo da firma e pro seu ex.</p>
      <div class="destaque-acoes">
        <a class="btn btn-amarelo" href="/aleatoria/">{DADO_SVG}<span>Me desmotive de novo</span></a>
        <a class="btn btn-contorno" href="{url_frase(f)}">Ver esta frase</a>
      </div>
    </div>
  </div>
</section>"""


def sobre_categoria(slug):
    paragrafos = TEXTOS["categorias"].get(slug)
    if not paragrafos:
        return ""
    nome = CATEGORIAS[slug]["nome"].lower()
    return (f'<section class="sobre-categoria"><h2>Sobre as frases de {escape(nome)}</h2>'
            + "".join(f"<p>{escape(p)}</p>" for p in paragrafos) + "</section>")


def bloco_texto(bloco):
    """Um bloco de artigo: "## " vira subtítulo e [texto](/caminho/) vira link."""
    if bloco.startswith("## "):
        return f"<h2>{escape(bloco[3:])}</h2>"
    return "<p>" + re.sub(r"\[([^\]]+)\]\((/[^)]*)\)", r'<a href="\2">\1</a>', escape(bloco, quote=False)) + "</p>"


def gerar_artigos():
    itens = ""
    for a in TEXTOS["artigos"]:
        caminho = f"/textos/{a['slug']}/"
        corpo = (f'<main class="principal texto"><div class="migalha"><a href="/">Início</a> › <a href="/textos/">Textos</a></div>'
                 f'<h1>{escape(a["titulo"])}</h1>{"".join(bloco_texto(b) for b in a["blocos"])}</main>')
        escrever(caminho, pagina(f"{a['titulo']} | {NOME}", a["descricao"], caminho, corpo, tipo="article"))
        itens += f'<h2><a href="{caminho}">{escape(a["titulo"])}</a></h2><p>{escape(a["descricao"])}</p>'
    pagina_texto("/textos/", "Textos", itens)


def gerar_listagem(base, titulo_h1, intro, frases, titulo_pag, descricao, migalha, ativo=None, com_destaque=False):
    total = max(1, math.ceil(len(frases) / POR_PAGINA))
    for n in range(1, total + 1):
        parte = frases[(n - 1) * POR_PAGINA:n * POR_PAGINA]
        caminho = base if n == 1 else f"{base}pagina/{n}/"
        sufixo = "" if n == 1 else f" (página {n})"
        corpo = f"""<main class="principal">
  <div class="migalha">{migalha}</div>
  <h1>{escape(titulo_h1)}{sufixo}</h1>
  <p class="intro">{escape(intro)}</p>
  {lista_com_anuncios(parte)}
  {paginacao(base, n, total)}
  {sobre_categoria(ativo) if n == 1 else ""}
</main>
{lateral()}"""
        destaque = bloco_destaque() if com_destaque and n == 1 else ""
        escrever(caminho, pagina(titulo_pag + sufixo, descricao, caminho, corpo, ativo=ativo, destaque=destaque))


def gerar_frase(f, anterior, proxima):
    c = CATEGORIAS[f["categoria"]]
    rel = [x for x in c["frases"] if x["slug"] != f["slug"]][:4]
    relacionadas = "".join(f'<li><a href="{url_frase(x)}">{imagem_frase(x)}</a></li>' for x in rel)
    corpo = f"""<main class="principal">
  <div class="migalha"><a href="/">Início</a> › <a href="/categoria/{c['slug']}/">{escape(c['nome'])}</a></div>
  <h1>Frase desmotivacional de {escape(c['nome'].lower())} nº {f['num']}</h1>
  <article class="frase-unica">
    {imagem_frase(f, grande=True)}
    <p class="frase-texto">{escape(f['texto'])}</p>
    {botoes_compartilhar(f, grande=True)}
    <nav class="navega" aria-label="Outras frases">
      <a class="btn btn-contorno" href="{url_frase(anterior)}" rel="prev">← Anterior</a>
      <a class="btn btn-amarelo" href="{url_frase(proxima)}" rel="next">Próxima frase →</a>
    </nav>
  </article>
  {anuncio("entre_frases", "anuncio-meio")}
  <section class="relacionadas"><h2>Mais frases de {escape(c['nome'].lower())}</h2><ul class="grade">{relacionadas}</ul></section>
  {adsense("meio")}
</main>
{lateral()}"""
    titulo = f"{f['texto']} | {NOME}"
    descricao = f"Frase desmotivacional de {c['nome'].lower()}: {f['texto']} Baixe a imagem e compartilhe."
    escrever(url_frase(f), pagina(titulo, descricao, url_frase(f), corpo, URL + url_img(f), "article", ativo=c["slug"]))


def pagina_texto(caminho, titulo, html_corpo):
    corpo = f'<main class="principal texto"><h1>{escape(titulo)}</h1>{html_corpo}</main>'
    escrever(caminho, pagina(f"{titulo} | {NOME}", f"{titulo} - {NOME}", caminho, corpo))


def gerar_institucionais():
    pagina_texto("/sobre/", "Sobre", f"""
<p>O {escape(NOME)} é um site de humor com frases desmotivacionais em imagens, feitas para rir e compartilhar.</p>
<p>Nada aqui é conselho de verdade. Se você estiver passando por um momento difícil de verdade, procure ajuda: o CVV atende 24 horas pelo telefone 188 ou em <a href="https://cvv.org.br">cvv.org.br</a>.</p>""")
    email = escape(CONFIG["email_contato"])
    pagina_texto("/contato/", "Contato", f'<p>Sugestões de frases, parcerias ou pedidos de remoção: <a href="mailto:{email}">{email}</a>.</p>')
    pagina_texto("/politica-de-privacidade/", "Política de privacidade", f"""
<p>Última atualização: {DATA_POLITICA}.</p>
<h2>Dados coletados</h2>
<p>Não pedimos cadastro nem guardamos dados pessoais. Usamos o Cloudflare Web Analytics, que conta visitas sem cookies e sem identificar você.</p>
<h2>Anúncios</h2>
<p>Este site usa o Google AdSense para exibir anúncios. O script do Google é carregado assim que a página é aberta, e os espaços de anúncio só aparecem depois que você aceita os cookies. Fornecedores terceiros, incluindo o Google, usam cookies para exibir anúncios com base em visitas anteriores a este e a outros sites. Você pode desativar a publicidade personalizada nas <a href="https://adssettings.google.com">configurações de anúncios do Google</a> e saber mais sobre <a href="https://policies.google.com/technologies/partner-sites">como o Google usa dados de sites parceiros</a>. Você também pode limpar ou bloquear cookies nas configurações do seu navegador.</p>
<h2>Seus direitos (LGPD)</h2>
<p>Você pode pedir informações ou a exclusão de dados escrevendo para <a href="mailto:{email}">{email}</a>.</p>""")
    corpo = """<main class="principal texto"><h1>Busca</h1>
<form class="busca-pagina" action="/busca/"><label class="oculto" for="q2">Buscar</label><input id="q2" name="q" type="search" placeholder="Digite uma palavra: chefe, ex, academia..."></form>
<p id="busca-status"></p><ul id="busca-resultados" class="grade"></ul></main>"""
    escrever("/busca/", pagina(f"Busca | {NOME}", "Busque frases desmotivacionais.", "/busca/", corpo, indexar=False))
    corpo = '<main class="principal texto"><h1>Sorteando uma frase...</h1><p><a href="/">Voltar ao início</a></p></main>'
    escrever("/aleatoria/", pagina(f"Frase aleatória | {NOME}", "Uma frase desmotivacional aleatória.", "/aleatoria/", corpo, indexar=False))
    corpo = '<main class="principal texto"><h1>Página não encontrada</h1><p>Assim como a sua motivação. <a href="/">Voltar ao início</a>.</p></main>'
    (DIST / "404.html").write_text(pagina(f"Página não encontrada | {NOME}", "Página não encontrada.", "/404", corpo, indexar=False), encoding="utf-8")


def gerar_arquivos_extras():
    busca = [{"t": f["texto"], "u": url_frase(f), "i": url_img(f, "-540.webp"), "c": f["categoria"]} for f in FRASES]
    (DIST / "busca.json").write_text(json.dumps(busca, ensure_ascii=False), encoding="utf-8")
    paginas = lambda base, qtd: [f"{base}pagina/{n}/" for n in range(2, math.ceil(qtd / POR_PAGINA) + 1)]
    urls = ["/"] + paginas("/", len(FRASES)) + [f"/categoria/{c}/" for c in CATEGORIAS]
    for c in CATEGORIAS.values():
        urls += paginas(f"/categoria/{c['slug']}/", len(c["frases"]))
    urls = urls + [url_frase(f) for f in FRASES] + ["/textos/"] + [f"/textos/{a['slug']}/" for a in TEXTOS["artigos"]] + ["/sobre/", "/contato/", "/politica-de-privacidade/"]
    # lastmod só onde a data é conhecida: a da frase, ou a da frase mais nova da listagem
    def mais_nova(frases):
        return max((f["data"] for f in frases if "data" in f), default=None)

    datas = {url_frase(f): f.get("data") for f in FRASES}
    datas.update({f"/textos/{a['slug']}/": a["data"] for a in TEXTOS["artigos"]})
    for base, frases in [("/", FRASES)] + [(f"/categoria/{c['slug']}/", c["frases"]) for c in CATEGORIAS.values()]:
        for u in [base] + paginas(base, len(frases)):
            datas[u] = mais_nova(frases)
    itens = "".join(
        f"<url><loc>{URL}{u}</loc>" + (f"<lastmod>{datas[u]}</lastmod>" if datas.get(u) else "") + "</url>"
        for u in urls
    )
    (DIST / "sitemap.xml").write_text(
        f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{itens}</urlset>',
        encoding="utf-8")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /busca/\nDisallow: /aleatoria/\n\nSitemap: {URL}/sitemap.xml\n", encoding="utf-8")


def main():
    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(RAIZ / "estatico", DIST)
    (DIST / "fontes").mkdir(exist_ok=True)
    shutil.copy(FONTE_TITULO, DIST / "fontes")
    (DIST / "img").mkdir()

    cache = RAIZ / ".cache-img"
    cache.mkdir(exist_ok=True)
    for f in FRASES:
        chave = hashlib.md5(f"{f['texto']}|{paleta(f)}|{DOMINIO}|v{VERSAO_IMG}".encode()).hexdigest()[:12]
        jpg, webp = cache / f"{chave}.jpg", cache / f"{chave}.webp"
        if not jpg.exists():
            gerar_imagem(f, jpg, webp)
        vertical = cache / f"{chave}-vertical.jpg"
        if not vertical.exists():
            gerar_vertical(f, vertical)
        shutil.copy(jpg, DIST / "img" / f"{f['slug']}.jpg")
        shutil.copy(webp, DIST / "img" / f"{f['slug']}-540.webp")
        shutil.copy(vertical, DIST / "img" / f"{f['slug']}-vertical.jpg")
    destaque = next((f for f in FRASES if f.get("destaque")), FRASES[0])
    shutil.copy(DIST / "img" / f"{destaque['slug']}.jpg", DIST / "og-padrao.jpg")

    gerar_listagem("/", "Frases desmotivacionais",
                   f"{len(FRASES)} frases para acabar com o seu dia. Escolha, baixe e mande no grupo da família.",
                   FRASES, f"Frases desmotivacionais engraçadas | {NOME}", CONFIG["descricao"],
                   "Início", com_destaque=True)
    for c in CATEGORIAS.values():
        gerar_listagem(f"/categoria/{c['slug']}/", f"Frases desmotivacionais de {c['nome'].lower()}",
                       c["descricao"], c["frases"],
                       f"Frases desmotivacionais de {c['nome'].lower()} | {NOME}", c["descricao"],
                       f'<a href="/">Início</a> › {escape(c["nome"])}', ativo=c["slug"])
    for i, f in enumerate(FRASES):
        gerar_frase(f, FRASES[i - 1], FRASES[(i + 1) % len(FRASES)])
    gerar_institucionais()
    gerar_artigos()
    gerar_arquivos_extras()
    print(f"Pronto: {len(FRASES)} frases, {len(CATEGORIAS)} categorias em {DIST}")


if __name__ == "__main__":
    main()
