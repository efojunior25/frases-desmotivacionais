# Site de frases desmotivacionais

Site estático (sem backend) gerado por `build.py` e publicado no Cloudflare Pages.

## Como funciona
- `frases.json`: todas as frases e categorias. Para adicionar uma frase, coloque no fim da lista.
- `config.json`: nome do site, domínio, e-mail, códigos de anúncio e token do Cloudflare Web Analytics.
- `estatico/`: CSS, JavaScript, ícone e cabeçalhos de segurança (`_headers`).
- `fontes/`: Archivo Black e Work Sans (licença OFL).
- `python3 build.py` gera tudo em `dist/`: páginas, imagens 1080×1080 de cada frase, sitemap e busca.

## Frases diárias
- `fila/lote-NN.json`: frases esperando a vez, cada uma com `data`. Só saem os lotes com `"status": "aprovado"`.
- `agendar.py`: passa até 2 frases por dia para o `frases.json`.
- `.github/workflows/frases-diarias.yml`: roda o `agendar.py` às 6h (Natal/RN) e envia para a `main`, o que publica o site.
- Para pausar: desative o workflow "Frases diárias" na aba Actions do GitHub.

## Textos
`textos.json` tem a introdução de cada categoria e os artigos de `/textos/`.

## Rodar no computador
    pip install -r requirements.txt
    python3 build.py
    python3 -m http.server -d dist 8000

## Cloudflare (Workers)
- Build command: pode ficar vazio (o `wrangler.jsonc` já roda `python3 build.py`)
- Deploy command: `npx wrangler deploy`
- O Cloudflare instala o `requirements.txt` sozinho e o `wrangler.jsonc` publica a pasta `dist`.

## Anúncios
Cole o código de cada bloco em `config.json` > `anuncios`:
- `cabecalho_html`: scripts que a rede manda colocar no `<head>` (ex.: MultiTag da Monetag)
- `topo`, `lateral`, `entre_frases`, `rodape`: banners nas posições do layout
Bloco vazio não aparece no site.
