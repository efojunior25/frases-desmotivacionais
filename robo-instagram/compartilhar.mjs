// Clique em "Compartilhar" do jeito que uma pessoa clica, e conferência do que o Instagram recebe.
//
// Por que existe: de 03/10 a 23/12/2026 os posts do robô saíram SEM legenda (126 de 128 no perfil). O texto estava
// no campo (contador 748/2.200), mas o pedido de publicação ia com "caption" vazio. Medido em 23/12/2026 no
// Instagram de verdade, com a escrita bloqueada dentro do Chrome (execuções do teste seco, nada publicado), o
// tamanho da legenda dentro do pedido de publicação foi:
//   - clique por código (elemento.click() dentro da página, como o robô fazia): 0 caracteres;
//   - clique de mouse de verdade:                                              722 (legenda inteira);
//   - tirar o foco do campo, esperar e clicar por código:                      722;
//   - tirar o foco do campo, esperar e clicar com o mouse:                     722.
// O editor do Instagram só confirma o texto no formulário quando o campo da legenda perde o foco; o clique por
// código não mexe no foco. Por isso o robô primeiro tira o foco e espera, e só então clica com o mouse.

const TEXTOS_PADRAO = ['Compartilhar'];
// Pedido que cria o post: /api/v1/media/configure/ (foto), configure_sidecar (carrossel), configure_to_clips (Reels)
const PEDIDO_DE_PUBLICACAO = /^\/api\/v1\/media\/configure\w*\/?$/;

const esperar = (ms) => new Promise((resolver) => setTimeout(resolver, ms));

// Acha o botão pelo texto, tira o foco do campo da legenda (é aí que o Instagram confirma o texto), espera e clica
// com o mouse. Se o mouse não conseguir (botão sem área clicável), cai para o clique por código, que também leva a
// legenda porque o foco já foi tirado, e avisa no log.
export async function clicarEmCompartilhar(page, { textos = TEXTOS_PADRAO, log = console.log, esperaDepoisDeTirarOFoco = 800 } = {}) {
  const alca = await page.evaluateHandle((procurados) => {
    const botoes = Array.from(document.querySelectorAll('button, div[role="button"]'));
    return botoes.find((b) => procurados.includes((b.innerText || '').trim())) || null;
  }, textos);
  const botao = alca.asElement();
  if (!botao) {
    await alca.dispose().catch(() => {});
    return { clicou: false, modo: null };
  }
  try {
    await page.evaluate(() => { const ativo = document.activeElement; if (ativo && ativo.blur) ativo.blur(); });
    await esperar(esperaDepoisDeTirarOFoco);
    await botao.click();
    return { clicou: true, modo: 'mouse' };
  } catch (erro) {
    log(`⚠️ O clique de mouse em "Compartilhar" falhou (${String(erro && erro.message || erro).slice(0, 80)}): vou clicar por código.`);
  }
  try {
    await botao.evaluate((el) => el.click());
    return { clicou: true, modo: 'codigo' };
  } catch (erro) {
    log(`❌ Não consegui clicar em "Compartilhar": ${String(erro && erro.message || erro).slice(0, 100)}`);
    return { clicou: false, modo: null };
  }
}

// Quantos caracteres tem a legenda dentro do pedido de publicação; null se não deu para ler.
async function tamanhoDaLegendaNoPedido(pedido) {
  try {
    let corpo = pedido.postData();
    if (corpo === undefined && pedido.hasPostData()) {
      corpo = await Promise.race([pedido.fetchPostData(), esperar(1500).then(() => undefined)]);
    }
    if (typeof corpo !== 'string') return null;
    const legenda = new URLSearchParams(corpo).get('caption');
    return legenda === null ? null : Array.from(legenda).length;
  } catch {
    return null;
  }
}

// Só observa (não bloqueia nem muda nada): registra no log o tamanho da legenda que o robô entregou ao Instagram
// no pedido de publicação. Se sair vazia, avisa em destaque (aparece como alerta amarelo na execução do GitHub).
export function observarPedidoDePublicacao(page, { log = console.log } = {}) {
  const resultado = { pedidos: [] };
  const ouvinte = async (pedido) => {
    let caminho;
    try {
      if (pedido.method() !== 'POST') return;
      caminho = new URL(pedido.url()).pathname;
      if (!PEDIDO_DE_PUBLICACAO.test(caminho)) return;
    } catch {
      return;
    }
    const tamanho = await tamanhoDaLegendaNoPedido(pedido);
    resultado.pedidos.push({ caminho, tamanho });
    if (tamanho === null) {
      log(`📨 Pedido de publicação enviado (${caminho}); não deu para ler a legenda nele.`);
    } else if (tamanho === 0) {
      log(`📨 Pedido de publicação enviado (${caminho}) com a legenda VAZIA.`);
      log('::warning title=Post sem legenda::O pedido de publicação do Instagram saiu com a legenda vazia.');
    } else {
      log(`📨 Pedido de publicação enviado (${caminho}) com legenda de ${tamanho} caracteres.`);
    }
  };
  page.on('request', ouvinte);
  return { resultado, parar: () => page.off('request', ouvinte) };
}
