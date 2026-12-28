/**
 * Peças de tela do robô do Instagram (feed): escolher o Chrome, esperar e clicar botões por texto e
 * descrever o que a tela mostra para diagnóstico.
 *
 * Ficam num módulo à parte do poster.mjs para poderem ser testadas com um Chrome e uma página de teste,
 * sem abrir o Instagram
 */

const dormir = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * Escolhe o executável do Chrome. A variável CHROME_PATH (usada pelo workflow para fixar uma versão do
 * Chrome) tem prioridade; sem ela vale o primeiro caminho padrão que existir.
 * Se CHROME_PATH apontar para um arquivo que não existe, falha em voz alta: voltar em silêncio para o
 * Chrome da máquina faria um teste com versão fixada parecer válido sem ser.
 */
export function escolherChrome(ambiente, existe, candidatos) {
  const fixado = String(ambiente?.CHROME_PATH || '').trim();
  if (fixado) {
    if (!existe(fixado)) throw new Error(`CHROME_PATH aponta para um arquivo que não existe: ${fixado}`);
    return fixado;
  }
  for (const caminho of candidatos) {
    if (existe(caminho)) return caminho;
  }
  throw new Error('Nenhum executável do Google Chrome ou Chromium encontrado no sistema.');
}

/**
 * Espera um botão com um dos textos aparecer e clica nele (o mesmo clique do navegador que o robô sempre
 * deu). Devolve true se clicou e false se o botão não apareceu dentro da espera.
 * Antes o robô clicava uma vez, sem conferir, e seguia como se tivesse dado certo: quando o botão ainda não
 * estava na tela o erro só aparecia duas telas depois, longe da causa.
 */
export async function clicarBotaoPorTexto(page, textos, { espera = 20000, intervalo = 500 } = {}) {
  const limite = Date.now() + espera;
  do {
    const clicou = await page
      .evaluate((alvos) => {
        const botoes = Array.from(document.querySelectorAll('button, div[role="button"]'));
        const botao = botoes.find((b) => alvos.includes((b.innerText || '').trim()));
        if (!botao) return false;
        botao.click();
        return true;
      }, textos)
      .catch(() => false);
    if (clicou) return true;
    await dormir(intervalo);
  } while (Date.now() < limite);
  return false;
}

/**
 * Nomes que o Instagram já deu ao ícone de criar post no menu lateral, na ordem em que o robô os procura.
 * O nome muda quando o Instagram redesenha o menu: até 21/12/2026 era "Novo post" ou "Criar"; no menu novo
 * (só ícones, sem texto), o ícone chama-se "Postar". O robô procurava só os dois nomes antigos e, de 21/12 às
 * 21:30 (UTC) em diante, todas as execuções pararam em "Botão de criar post não encontrado" com a conta
 * logada. Os demais nomes cobrem variações em português e em inglês da mesma tela.
 */
export const ROTULOS_CRIAR_POST = ['Novo post', 'Criar', 'Postar', 'Nova publicação', 'Nova postagem', 'Create', 'New post'];

/** Os mesmos nomes como seletor CSS, para esperar o ícone com waitForSelector. */
export const SELETOR_CRIAR_POST = ROTULOS_CRIAR_POST.map((rotulo) => `svg[aria-label="${rotulo}"]`).join(', ');

/**
 * Espera o ícone de criar post do menu lateral aparecer e clica no link ou botão que o envolve. Devolve o
 * nome com que achou o ícone (para ir ao log) ou null se ele não apareceu dentro da espera.
 * Só conta ícone visível, na ordem de ROTULOS_CRIAR_POST. Antes o robô olhava uma única vez, na hora, e
 * desistia sem esperar o menu terminar de carregar.
 */
export async function clicarCriarPost(page, { espera = 15000, intervalo = 500 } = {}) {
  const limite = Date.now() + espera;
  do {
    const rotulo = await page
      .evaluate((rotulos) => {
        const visivel = (el) => {
          const caixa = el.getBoundingClientRect();
          return caixa.width > 0 && caixa.height > 0;
        };
        for (const nome of rotulos) {
          const icone = Array.from(document.querySelectorAll(`svg[aria-label="${nome}"]`)).find(visivel);
          if (!icone) continue;
          const alvo = icone.closest('a') || icone.closest('div[role="button"]') || icone.parentElement;
          if (!alvo) continue;
          alvo.click();
          return nome;
        }
        return null;
      }, ROTULOS_CRIAR_POST)
      .catch(() => null);
    if (rotulo) return rotulo;
    await dormir(intervalo);
  } while (Date.now() < limite);
  return null;
}

/**
 * Resumo curto do que a tela mostra: endereço (sem parâmetros), título, diálogos abertos, botões visíveis,
 * campos e o menu lateral (nome do ícone e destino de cada item). Serve para ler no log da execução o que o
 * Instagram estava mostrando quando o robô travou, sem precisar baixar a foto da tela. O menu lateral entrou
 * porque, quando o Instagram trocou o nome do ícone de criar post, os botões do log não mostravam o menu
 * (ele é feito de links só com ícone) e foi preciso baixar a foto para descobrir.
 */
export async function descreverTela(page) {
  try {
    return await page.evaluate(() => {
      const compacto = (texto, max) => String(texto || '').replace(/\s+/g, ' ').trim().slice(0, max);
      const visivel = (el) => {
        const caixa = el.getBoundingClientRect();
        const estilo = getComputedStyle(el);
        return caixa.width > 0 && caixa.height > 0 && estilo.visibility !== 'hidden' && estilo.display !== 'none';
      };
      const botoes = Array.from(document.querySelectorAll('button, div[role="button"], a[role="button"]'))
        .filter(visivel)
        .map((b) => compacto(b.innerText, 30))
        .filter(Boolean);
      const menuLateral = Array.from(document.querySelectorAll('a, [role="link"], [role="button"], button'))
        .filter((el) => visivel(el) && el.getBoundingClientRect().left < 140)
        .map((el) => {
          const icone = el.querySelector('svg');
          const nome = compacto((icone && icone.getAttribute('aria-label')) || el.getAttribute('aria-label') || el.innerText, 30);
          const destino = compacto(el.getAttribute('href'), 20);
          return nome ? (destino ? `${nome} → ${destino}` : nome) : '';
        })
        .filter(Boolean);
      return {
        endereco: location.pathname,
        titulo: compacto(document.title, 80),
        dialogos: Array.from(document.querySelectorAll('[role="dialog"]'))
          .filter(visivel)
          .map((d) => compacto(d.innerText, 300)),
        botoes: Array.from(new Set(botoes)).slice(0, 25),
        menuLateral: Array.from(new Set(menuLateral)).slice(0, 15),
        camposDeArquivo: document.querySelectorAll('input[type="file"]').length,
        camposDeTexto: document.querySelectorAll('div[contenteditable="true"], textarea').length
      };
    });
  } catch (erro) {
    return { erro: String(erro?.message || erro).slice(0, 120) };
  }
}

/**
 * Argumentos do Chrome que navega no Instagram.
 * --enable-unsafe-swiftshader mantém o WebGL por software, que é o único que existe no runner do GitHub (sem
 * GPU). Sem ele, o Chrome 159 em modo headless não cria nenhum contexto WebGL; o corte e os filtros do
 * Instagram desenham a imagem em WebGL e, sem contexto, a janela de criar post mostra "Ocorreu um erro.
 * Tente novamente." logo depois do primeiro Avançar (falha de 17/12/2026 em diante).
 */
export const ARGUMENTOS_CHROME_INSTAGRAM = [
  '--no-sandbox',
  '--disable-setuid-sandbox',
  '--disable-dev-shm-usage',
  '--no-first-run',
  '--no-zygote',
  '--enable-unsafe-swiftshader'
];

/**
 * Diz se o Chrome em uso consegue criar um contexto WebGL e qual renderizador está por trás dele.
 * Vai para o log de toda execução: a falta de WebGL era a causa da falha e não aparecia em lugar nenhum.
 */
export async function descreverWebgl(page) {
  try {
    return await page.evaluate(() => {
      for (const tipo of ['webgl2', 'webgl']) {
        let gl = null;
        try {
          gl = document.createElement('canvas').getContext(tipo);
        } catch {
          gl = null;
        }
        if (!gl) continue;
        const info = gl.getExtension('WEBGL_debug_renderer_info');
        const renderizador = info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
        return { disponivel: true, tipo, renderizador: String(renderizador).slice(0, 120) };
      }
      return { disponivel: false };
    });
  } catch (erro) {
    return { disponivel: false, erro: String(erro?.message || erro).slice(0, 120) };
  }
}
