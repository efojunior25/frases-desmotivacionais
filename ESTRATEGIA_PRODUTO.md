# Estratégia de Produto e Monetização: Frases Desmotivacionais

> Documento gerado em 29/11/2026, a partir da análise do código e das respostas da entrevista de descoberta. Premissas e estimativas estão marcadas como **premissa**. Devem ser substituídas por dados reais assim que o site tiver tráfego medido.

---

## 1. Visão geral e propósito

**O que é.** Site estático em português com frases desmotivacionais em imagens 1080×1080. Hoje são 194 frases em 9 categorias, cada uma com página própria, sitemap e botões de compartilhamento. Não há cadastro nem backend. O conteúdo é gerado por `build.py` e publicado no Cloudflare.

**Objetivos definidos na entrevista:**
- Renda extra com anúncios (rede Adsterra).
- Portfólio, e também modelo de referência para criar outros sites de nicho que gerem renda com anúncios.
- Custo zero: sem investimento. Ferramentas gratuitas do Cloudflare, GitHub e Google. O domínio já existe.

**Proposta de valor (elevator pitch).** "Frases desmotivacionais prontas para mandar no grupo da família: escolha, baixe ou compartilhe no WhatsApp em segundos."

**Público-alvo (ICP).** Brasileiros de 18 a 45 anos que usam WhatsApp e Facebook e querem humor leve para compartilhar em grupos (família, trabalho, amigos). Eles chegam pela busca do Google, pelo Pinterest e por links compartilhados.

**Quem paga hoje.** O usuário não paga. A receita vem do anunciante, por meio da rede de anúncios. Cobrança direta do público fica para depois que houver tráfego e dados para sustentá-la.

---

## 2. Diagnóstico atual

### 2.1 O que já está pronto

| Área | Situação |
|---|---|
| Conteúdo | 250 frases em 9 categorias, em `frases.json`. Novas frases entram no fim do arquivo. |
| Páginas e SEO | 308 páginas geradas: início, paginação, categorias, frases, sobre, contato, privacidade. Inclui sitemap, robots, canonical e Open Graph. |
| Compartilhamento | WhatsApp, Facebook, Pinterest, X, Telegram, download da imagem e compartilhamento nativo (Instagram etc.) no celular. |
| Busca e frase aleatória | Feitas no navegador, usando `busca.json`. Funciona bem nesta escala. |
| Cookies (LGPD) | Banner com Aceitar e Recusar. Os anúncios só entram na página depois do aceite: o código é escrito durante a leitura da página e, ao aceitar ou recusar depois de ter aceitado, a página recarrega. Exceção desde 27/12/2026: o script do Google AdSense entra no `<head>` de todas as páginas sem esperar o aceite, para o Google verificar o site. Em 29/12/2026 o Adsterra saiu do site; ficam só os blocos do Google AdSense. |
| Slots de anúncio | Cinco posições em `config.json`. Quatro estão no ar (topo, entre frases, lateral e rodapé), e o topo troca para 320x50 no celular. O cabeçalho ficou vazio, porque o banner ficava invisível dentro do `<head>`. |
| Hospedagem | Cloudflare Workers com assets estáticos. No plano gratuito, requisições de arquivos estáticos são ilimitadas. |
| Build | `python3 build.py` roda sem erro. Gera 308 páginas, 750 imagens e um sitemap com 306 URLs. |

### 2.2 O que falta para ativar e medir

| Item | Situação | Ação |
|---|---|---|
| Analytics | Web Analytics já cadastrado para `frasesdesmotivacionais.com.br`, com injeção automática, e o painel já mostra visitas. O HTML publicado ainda não traz o script. `cloudflare_analytics_token` continua vazio de propósito | Manter vazio, para não contar visitas duas vezes. Confirmado em 29/11: o painel registra visitas (2 visitas e 4 visualizações nas últimas 24 h) |
| Conta Cloudflare dedicada | Feita: a conta do site está separada da conta pessoal | Nenhuma. Os outros projetos ficam na conta pessoal |
| Conta Adsterra e aprovação do site | Feito: site cadastrado e aprovado na conta `efojunior25`, que também tem o prupru.org. O site tem 9 blocos ativos, os mesmos formatos do prupru.org. Códigos de 4 blocos no `config.json`: topo (728x90), entre frases (Native), lateral (300x250) e rodapé (468x60). O slot de cabeçalho ficou vazio, porque o banner 320x50 ficava invisível dentro do `<head>`. Popunder, Social Bar, 160x300 e 160x600 ficam sem slot | Testado no domínio ao vivo: os três iframes visíveis carregam conteúdo, sem erro. No celular (até 767 px), o topo mostra o 320x50 em vez do 728x90 |
| Google Search Console | Feito: domínio verificado por registro TXT no DNS do Cloudflare, e `sitemap.xml` enviado (242 URLs, status "Processado") | Acompanhar indexação e erros na aba Páginas |
| Política de privacidade | Feito: cita a Adsterra como parceira e tem data fixa (29/11/2026). A menção só fica correta depois que a conta for aprovada e o código estiver no ar | Conferir o texto quando a Adsterra for ativada |
| Testes automatizados | Nenhum | Aceitável agora. O build é validado a cada mudança |

### 2.3 Riscos técnicos antes da ativação

1. **Texto da frase não aparece como texto visível.** Nas páginas, a frase existe só no `alt` da imagem e no `<title>`. O `<h1>` diz "Frase desmotivacional de X nº N". Isso pode ser lido como conteúdo fino pelo Google. Feito: o texto aparece abaixo da imagem, na página da frase e no cartão da home.
2. **Código do anunciante pode não aparecer.** Testado em ambiente local com um script no estilo `document.write`: quando é criado depois do carregamento, o Chrome bloqueia a escrita e o anúncio não aparece. A página não some. Correção feita no `build.py` e no `app.js`: o anúncio é escrito durante a leitura da página, e a página recarrega ao aceitar. Testado com visita nova, aceite, visita com cookie aceito e recusa, usando código com `document.write` e código que cria elementos. Falta testar o código real da Adsterra depois que a conta for criada.
3. **Data da política de privacidade.** `date.today()` muda a "última atualização" a cada build. Ação: usar uma data fixa.
4. **Limite de arquivos do Cloudflare.** O plano gratuito permite 20.000 arquivos de asset por versão. Cada frase gera cerca de 3 arquivos (página e duas imagens). O teto prático fica na casa de 6.000 frases, bem acima do que existe hoje.
5. **Sem Content-Security-Policy.** Não há CSP em `_headers`. Se ela for criada no futuro, precisa liberar os domínios da rede de anúncios.

---

## 3. Estratégias de monetização

### 3.1 Modelo 1: anúncios display (Adsterra). Ativo e principal

- **Como funciona.** A rede exibe banners nos cinco slots. A receita vem por impressão (CPM/eCPM) e por clique, conforme o formato e a demanda do anunciante.
- **Formatos a testar.**
  - Banner 300×250 na lateral (mais rentável no desktop).
  - 728×90 ou 320×50 no topo (o de 320×50 para celular).
  - Native banner entre as frases.
  - Social bar, popunder e direct link ficam em segundo plano. Eles pioram a experiência e podem afastar o compartilhamento. Testar só se o RPM justificar.
- **Prós.** Já está pronto no código. Não exige investimento. Combina com tráfego de busca e de compartilhamento.
- **Contras.** A receita depende de tráfego e da taxa de aceite dos cookies. O RPM varia muito por país e formato.

### 3.2 Modelo 2: afiliados de produtos. Teste de baixo custo

- **Como funciona.** Canecas, camisetas ou cartazes com as frases, vendidos por fornecedor de impressão sob demanda, ou links de programas de afiliados de marketplaces. Uma seção "Leve para casa" nas páginas de frase.
- **Prós.** A receita vem de quem compra, não de quem vê anúncio. Custo baixo.
- **Contras.** Cada programa tem regras e moderação próprias. Pode parecer invasivo para um público de humor.
- **Recomendação.** Testar em uma única categoria, por 30 dias, a partir do mês 2.

### 3.3 Modelo 3: gerador de site de nicho. Portfólio e receita indireta

- **Como funciona.** Transformar `build.py` e `config.json` em um gerador reutilizável. Trocando `frases.json` e a identidade visual, sai um novo site de nicho com anúncios já integrados.
- **Prós.** Atende ao objetivo de portfólio e reaproveita todo o trabalho feito.
- **Contras.** Só faz sentido depois que este site provar o modelo com números reais. Vender o template ou o serviço para terceiros fica como opção de longo prazo.

### 3.4 Precificação

- **Hoje não há plano pago.** O site é gratuito e financiado por anúncios.
- **Hipótese para depois (não lançar antes do mês 6 e sem dados de tráfego):**
  - "Sem anúncios" por R$ 9,90/mês.
  - Pacote de imagens personalizadas (texto próprio, sem marca do domínio) por R$ 4,90 com 20 imagens.
- **Validação antes de qualquer cobrança.** Um teste com poucos usuários ou uma pergunta direta na página, antes de criar qualquer pagamento. Você não sabe se as pessoas pagam, e isso precisa ser testado.

### 3.5 Caminho mais rápido para a primeira receita

1. Criar a conta Adsterra e enviar o site para aprovação. Conferir os requisitos no painel.
2. Colar o código aprovado em `config.json`. Começar pelos slots `rodape` e `entre_frases`, que atrapalham menos a leitura.
3. Testar o código em ambiente local (item 2.3-2) e só então publicar.
4. Conferir o saque mínimo no painel. A central de ajuda da Adsterra diz que cada método tem mínimo próprio. Blogs citam US$ 5 para Paxum e US$ 25 para PayPal, mas são fontes secundárias. Os pagamentos têm retenção de 2 semanas e são processados por volta dos dias 1–2 e 16–17 (GMT).

**Realismo do prazo.** A primeira receita depende de tráfego. Com busca e Pinterest funcionando, o mais provável é que os primeiros pagamentos venham entre o mês 2 e o mês 3. Isso é uma premissa e precisa ser confirmada com o painel.

### 3.6 Quanto tráfego a meta exige

**Premissas.** RPM é a receita por 1.000 visualizações de página. A pesquisa não encontrou um valor de RPM para o Brasil. Os números abaixo são hipóteses para substituir pelo dado real do Adsterra nos primeiros 30 dias. Tráfego brasileiro tende a render menos por impressão do que o dos EUA.

| Meta | RPM US$ 0,50 | RPM US$ 1,00 | RPM US$ 2,00 |
|---|---|---|---|
| US$ 300/mês (janeiro) | 600 mil visualizações/mês (20 mil/dia) | 300 mil/mês (10 mil/dia) | 150 mil/mês (5 mil/dia) |
| US$ 1.000/mês (julho) | 2 milhões/mês (67 mil/dia) | 1 milhão/mês (33 mil/dia) | 500 mil/mês (17 mil/dia) |

**Efeito dos cookies.** Hoje o banner aparece na primeira visita, e nenhum script de anúncio roda sem clique em "Aceitar". Não clicar não conta como aceite: o banner continua na tela e nada é carregado. Se só metade dos visitantes aceitar, a receita cai pela metade para o mesmo tráfego, e é preciso dobrar o tráfego para manter o mesmo valor. Essa taxa só pode ser estimada, pela razão entre impressões do Adsterra e visualizações de página.

**Leitura honesta.** A meta de julho é arrojada para um site novo sem audiência. Ela só se sustenta com crescimento orgânico (busca e Pinterest) e com RPM acima da média. Por isso o roadmap usa marcos de tráfego por dia e prevê revisar as metas no dia 60, com dados reais.

### 3.7 Smartlink no link compartilhado (ideia avaliada, não implementada)

A proposta: o link que o visitante compartilha abre um smartlink da rede de anúncios. A imagem da frase continua na prévia do link, e quem recebe decide se clica para ver a frase.

- **A favor.** Gera receita por clique sem depender de banner na página, e a escolha de clicar é de quem recebe o link.
- **Contra.**
  - WhatsApp, Facebook e Telegram podem reduzir o alcance de links que passam por redirecionamento de anúncio. Não verificado: testar antes de depender disso.
  - A prévia pode não aparecer se o rastreador da plataforma não seguir o redirecionamento. Também não verificado.
  - Quem passa por um anúncio antes de ver a frase tende a compartilhar menos. O compartilhamento é o principal motor de tráfego do site.
  - Confirmar nas regras do Adsterra se smartlinks podem ser usados neste site.
- **Recomendação.** Manter o link de compartilhamento apontando para a página própria do site. Se quiser testar, faça isso depois do dia 60, em um botão separado (por exemplo "Ver mais" ou "Baixar imagem"), com o destino indicado. Desligue o teste se as visitas vindas de compartilhamento caírem de forma visível.

---

### 3.8 Outras redes avaliadas (29/11/2026)

Um texto de outra conversa sugeria MGID, Ezoic, Mediavine e Taboola para um site de vagas com 1.000 visitas por dia. A conclusão para este site:

- **O texto não se aplica diretamente.** Era um site de vagas, com redes de CPC em vagas patrocinadas. O FRASES é um site de frases.
- **Limites de entrada**, segundo as fontes consultadas. Confirmar direto em cada rede antes de aplicar:
  - Mediavine Journey: 1.000 sessões premium por mês desde 15/01/2026, segundo fontes secundárias. O texto colado dizia 10.000. Exige o GA4 conectado, e o FRASES usa o Web Analytics do Cloudflare.
  - Ezoic: fontes indicam 250.000 usuários mensais para novos cadastros, mas as informações são conflitantes.
  - MGID: 3.000 visitantes únicos por dia ou 90.000 por mês, segundo a página oficial de ajuda.
- **Conclusão:** nenhuma dessas redes está ao alcance do FRASES hoje. Continuar com o Adsterra e revisar a escolha no dia 60, com o RPM real.
- **Anúncios de apostas e adultos:** na criação dos blocos do FRASES, a opção de anúncios adultos estava desligada. Não encontrei no painel um controle para bloquear apostas. Confirmar com o suporte do Adsterra antes de depender disso.
- **Formatos:** o site usa só banners. Popunder e Social Bar não têm posição no site, o que atende ao receio de anúncios invasivos.

## 4. Roadmap de 30 / 60 / 90 dias

**Datas.** Início em 29/11/2026. Dia 30: 29/12/2026. Dia 60: 28/01/2027. Dia 90: 28/02/2027.

**Carga de trabalho (premissa).** Interpretei o plano como 1 hora nos dias úteis e 10 horas em sábados, domingos e feriados. Isso dá cerca de 25 horas por semana. Se for diferente, ajusto as entregas.

### Curto prazo (dias 1–30): ativar e medir

- Feito: conta Cloudflare dedicada e Web Analytics coletando visitas. O token continua vazio, por decisão, para não contar visitas duas vezes.
- Feito: site no Search Console, sitemap processado e indexação da home solicitada. Acompanhar nos próximos dias.
- Feito: conta Adsterra criada, site aprovado, quatro blocos ativos no site e conferidos no domínio. O topo troca 728x90 por 320x50 no celular (largura até 767 px), na leitura da página.
- Feito: texto visível da frase nas páginas e cartões, e data fixa na política de privacidade, citando o Adsterra.
- Feito: código de anúncio testado localmente antes da publicação.
- Feito: 300 frases no site, com as 30 e as 26 seguintes do roteiro.
- Feito: variante vertical 1000×1500 de cada frase, em `/img/<slug>-vertical.jpg`, gerada pelo `build.py`. Falta começar a postar pelo menos 3 pins por semana no Pinterest.
- **Marco do dia 30 (29/12/2026):** anúncios no ar e analytics coletando, já feitos. Falta definir a linha de base de visitas nesse dia.

### Médio prazo (dias 31–60): ganhar tráfego e medir RPM

- Revisar RPM e visitas no Adsterra e no Cloudflare. Ajustar a posição de cada formato.
- Feito antes do prazo: 250 frases no site.
- Publicar um post mensal de transparência com visitas, RPM e receita. Isso vira material de portfólio.
- Testar afiliados em uma categoria (Modelo 2).
- **Marco do dia 60 (28/01/2027):** meta de US$ 300/mês. Se os dados mostrarem outro cenário, recalibrar a meta.

### Longo prazo (dias 61–90 e além): escalar e replicar

- Feito: 300 frases no site. Categorias de Natal e Ano Novo no ar. Falta a de Carnaval (fevereiro de 2027).
- Automatizar a geração de pins e o agendamento de postagens.
- **Marco do dia 90 (28/02/2027):** decidir entre o gerador de nicho (Modelo 3) e mais conteúdo.
- Plano pago só se houver tráfego sustentado (premissa: acima de 20 mil visitas/mês) e uma validação positiva do público.
- **Meta de julho (US$ 1.000/mês):** acompanhar com o RPM real. Se o tráfego estiver abaixo da faixa da tabela 3.6, rever o prazo, e não a estratégia.

---

## 5. Próximos passos

1. **Feito:** conta Cloudflare dedicada e Web Analytics. O token continua vazio, por decisão.
2. **Feito:** conta Adsterra criada, site aprovado e quatro blocos no ar.
3. **Feito:** texto visível da frase nas páginas e cartões, e data fixa na política de privacidade.
4. **Você:** criar a conta do Pinterest, se quiser que eu prepare os pins, e postar pelo menos 3 por semana.
5. **Eu:** definir a linha de base de visitas no dia 30 (29/12/2026).

---

## 6. Métricas

| Métrica | Fonte | Frequência |
|---|---|---|
| Visitas por dia e visualizações de página | Cloudflare Web Analytics | Semanal |
| Origem do tráfego (busca, Pinterest, WhatsApp, direto) | Cloudflare e Search Console | Semanal |
| Impressões, eCPM (RPM) e receita | Painel do Adsterra | Semanal |
| Taxa de aceite dos cookies (estimativa) | Impressões do Adsterra divididas pelas visualizações de página | Mensal |
| Compartilhamentos e downloads | Não medidos hoje | Avaliar depois |

---

## 7. Riscos

- **Tráfego não crescer.** É o maior risco. Mitigação: SEO, Pinterest e frequência de publicação.
- **Restrição da rede de anúncios.** Pode ocorrer por tipo de conteúdo ou qualidade do tráfego. Mitigação: ler as políticas, não clicar nos próprios anúncios e não comprar tráfego.
- **Queda do RPM.** Pode vir de mudanças de país, formato ou demanda dos anunciantes.
- **Privacidade e LGPD.** Antes de ativar os anúncios, vale consultar um profissional de privacidade. Este documento não é aconselhamento jurídico.
- **Dependência de ferramentas gratuitas.** Os limites podem mudar. Conferir antes de escalar.

---

## 8. Fontes consultadas

- [Adsterra: recebimento e acompanhamento de pagamentos (central de ajuda)](https://help-publishers.adsterra.com/en/articles/5385757-receiving-and-tracking-payouts)
- [Adsterra: mínimo de saque para publishers (blog)](https://adsterra.com/blog/adsterra-minimum-payout-for-publishers/)
- [Adsterra: monetize seu tráfego](https://adsterra.com/monetize-traffic/)
- [Adsterra: o que é eCPM](https://adsterra.com/blog/what-is-ecpm)
- [Cloudflare Workers: limites da plataforma](https://developers.cloudflare.com/workers/platform/limits)
- [Cloudflare Workers Static Assets: cobrança e limites](https://developers.cloudflare.com/workers/static-assets/billing-and-limitations)

Observação: os valores de saque mínimo e o cronograma de pagamento vieram de buscas e de fontes secundárias. Confirmar no painel do Adsterra antes de tomar decisões.
