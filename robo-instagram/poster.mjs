#!/usr/bin/env node
/**
 * Robô que publica as frases no feed do Instagram (modelo do robô do Natal Vagas).
 *
 *   node robo-instagram/poster.mjs --simular   # mostra a próxima frase e a legenda, sem abrir o Instagram
 *   node robo-instagram/poster.mjs --login     # abre o navegador para entrar na conta (no seu computador)
 *   node robo-instagram/poster.mjs --teste     # vai até a legenda e NÃO publica
 *   node robo-instagram/poster.mjs --post      # publica uma frase
 *
 * Variáveis: IG_USERNAME e IG_PASSWORD. O robô não resolve CAPTCHA nem código de verificação:
 * se o Instagram pedir, ele para.
 */
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';
import { ARGUMENTOS_CHROME_INSTAGRAM, SELETOR_CRIAR_POST, clicarBotaoPorTexto, clicarCriarPost, descreverTela, escolherChrome } from './telas.mjs';
import { clicarEmCompartilhar, observarPedidoDePublicacao } from './compartilhar.mjs';

const PASTA = path.dirname(fileURLToPath(import.meta.url));
const HISTORICO = path.join(PASTA, 'postadas.json');
const PERFIL = path.join(PASTA, '.perfil'); // navegador usado no seu computador
const SESSAO = path.join(PASTA, 'sessao.bin'); // cookies cifrados, guardados no cache do GitHub
const SITE = 'https://frasesdesmotivacionais.com.br';
const USUARIO = (process.env.IG_USERNAME || '').trim();
const SENHA = process.env.IG_PASSWORD || '';
const NO_GITHUB = !!process.env.GITHUB_ACTIONS;

const esperar = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------- escolha da frase ----------

// Frases de data só saem na época delas
function naEpoca(categoria, hoje = new Date()) {
  const [mes, dia] = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Fortaleza', month: '2-digit', day: '2-digit' })
    .format(hoje).split(/\D/).map(Number);
  if (categoria === 'natal') return mes === 12 && dia <= 25;
  if (categoria === 'ano-novo') return (mes === 12 && dia >= 26) || (mes === 1 && dia <= 7);
  return true;
}

// Frase que fala em segunda-feira só sai na segunda
function diaCerto(texto) {
  const dia = new Intl.DateTimeFormat('en-US', { timeZone: 'America/Fortaleza', weekday: 'short' }).format(new Date());
  return dia === 'Mon' || !/segunda/i.test(texto);
}

async function proximaFrase(postadas) {
  const local = process.env.BUSCA; // para testar com dist/busca.json
  let lista;
  if (local) lista = JSON.parse(fs.readFileSync(local, 'utf-8'));
  else {
    const resposta = await fetch(`${SITE}/busca.json`);
    if (!resposta.ok) throw new Error(`busca.json: HTTP ${resposta.status}`);
    lista = await resposta.json();
  }
  // o arquivo vem da mais nova para a mais antiga; publica a mais antiga primeiro
  return lista.reverse()
    .map((f) => ({ texto: f.t, categoria: f.c, slug: f.u.split('/')[2] }))
    .find((f) => !postadas.includes(f.slug) && naEpoca(f.categoria) && diaCerto(f.texto));
}

function legenda(frase) {
  const tag = frase.categoria ? ` #${frase.categoria.replace(/-/g, '')}` : '';
  return `${frase.texto}

Mais frases no site: frasesdesmotivacionais.com.br
Manda pra quem precisa perder a esperança.

#frasesdesmotivacionais #humor #frasesengraçadas${tag}`;
}

async function baixarImagem(frase) {
  const resposta = await fetch(`${SITE}/img/${frase.slug}.jpg`);
  if (!resposta.ok) throw new Error(`Imagem da frase: HTTP ${resposta.status}`);
  const destino = path.join(os.tmpdir(), `${frase.slug}.jpg`);
  fs.writeFileSync(destino, Buffer.from(await resposta.arrayBuffer()));
  return destino;
}

// ---------- sessão ----------

// O repositório é público, então os cookies só vão para o cache do GitHub cifrados com a senha da conta
function chaveDe(sal) {
  return crypto.scryptSync(SENHA, sal, 32);
}

async function carregarCookies(browser) {
  if (!SENHA || !fs.existsSync(SESSAO)) return;
  try {
    const dados = fs.readFileSync(SESSAO);
    const cifra = crypto.createDecipheriv('aes-256-gcm', chaveDe(dados.subarray(0, 16)), dados.subarray(16, 28));
    cifra.setAuthTag(dados.subarray(28, 44));
    const texto = Buffer.concat([cifra.update(dados.subarray(44)), cifra.final()]);
    await browser.setCookie(...JSON.parse(texto.toString('utf-8')));
  } catch {
    console.warn('⚠️ Não consegui ler a sessão guardada: vou entrar de novo.');
  }
}

async function guardarCookies(browser) {
  if (!SENHA) return;
  const sal = crypto.randomBytes(16);
  const iv = crypto.randomBytes(12);
  const cifra = crypto.createCipheriv('aes-256-gcm', chaveDe(sal), iv);
  const corpo = Buffer.concat([cifra.update(JSON.stringify(await browser.cookies())), cifra.final()]);
  fs.writeFileSync(SESSAO, Buffer.concat([sal, iv, cifra.getAuthTag(), corpo]));
}

async function entrar(page) {
  await page.goto('https://www.instagram.com/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForSelector(`${SELETOR_CRIAR_POST}, input[type="password"]`, { timeout: 20000 }).catch(() => {});
  const campoSenha = await page.$('input[type="password"]');
  if (campoSenha) {
    if (!USUARIO || !SENHA) throw new Error('Sem sessão. Configure IG_USERNAME e IG_PASSWORD ou rode --login.');
    const campoUsuario = await page.$('input[name="username"], input[name="email"]');
    if (campoUsuario) await campoUsuario.type(USUARIO, { delay: 30 });
    await campoSenha.type(SENHA, { delay: 30 });
    await page.keyboard.press('Enter');
    await page.waitForSelector(SELETOR_CRIAR_POST, { timeout: 30000 }).catch(() => {});
  }
  await clicarBotaoPorTexto(page, ['Agora não', 'Not Now'], { espera: 3000 });
}

// Diz por que o login não passou, sem copiar textos da tela para o log público
async function diagnosticarLogin(page) {
  const { campoSenha, texto } = await page.evaluate(() => ({
    campoSenha: !!document.querySelector('input[type="password"]'),
    texto: document.body.innerText
  }));
  let motivo = 'não identificado';
  if (/incorrect|incorreta|wasn.t right|doesn.t match/i.test(texto)) motivo = 'usuário ou senha recusados';
  else if (/security code|c[oó]digo|confirm it.s you|confirme que|suspicious|incomum/i.test(texto)) motivo = 'o Instagram pediu verificação';
  else if (/wait a few minutes|aguarde alguns minutos|try again later|tente novamente mais tarde/i.test(texto)) motivo = 'o Instagram pediu para esperar';
  console.error(`🔐 Login: campo de senha na tela: ${campoSenha ? 'sim' : 'não'}; motivo: ${motivo}`);
}

// ---------- publicação ----------

async function publicar(page, imagem, texto, teste) {
  const exigir = (ok, etapa) => { if (!ok) throw new Error(`Parou na etapa: ${etapa}`); };

  exigir(await clicarCriarPost(page), 'botão de criar post (login, verificação ou tela nova?)');
  await clicarBotaoPorTexto(page, ['Postar', 'Publicação', 'Post'], { espera: 3000 });

  const arquivo = await page.waitForSelector('input[type="file"]', { timeout: 15000 });
  await arquivo.uploadFile(imagem);
  for (const etapa of ['corte', 'filtros']) {
    await esperar(3000);
    exigir(await clicarBotaoPorTexto(page, ['Avançar', 'Next']), `Avançar (${etapa})`);
  }

  const campo = await page.waitForSelector('div[aria-label*="legenda"], textarea[placeholder*="legenda"], div[contenteditable="true"]', { timeout: 20000 });
  await campo.click();
  const linhas = texto.split('\n');
  for (let i = 0; i < linhas.length; i++) {
    if (linhas[i]) await page.keyboard.type(linhas[i], { delay: 8 });
    if (i < linhas.length - 1) {
      await page.keyboard.down('Shift');
      await page.keyboard.press('Enter');
      await page.keyboard.up('Shift');
    }
  }
  await esperar(2000);

  if (teste) {
    console.log('🧪 Teste: cheguei na legenda. Nada foi publicado.');
    return false;
  }

  observarPedidoDePublicacao(page);
  exigir((await clicarEmCompartilhar(page, { textos: ['Compartilhar', 'Share'] })).clicou, 'Compartilhar');
  await page.waitForFunction(
    () => /(post|publicação) (foi )?compartilhad|your post has been shared/i.test(document.body.innerText),
    { timeout: 60000 }
  );
  return true;
}

// ---------- principal ----------

async function main() {
  const modo = ['--simular', '--login', '--teste', '--post'].find((m) => process.argv.includes(m));
  if (!modo) {
    console.log('Uso: node robo-instagram/poster.mjs --simular | --login | --teste | --post');
    return;
  }

  const postadas = JSON.parse(fs.readFileSync(HISTORICO, 'utf-8'));
  let frase;
  if (modo !== '--login') {
    frase = await proximaFrase(postadas);
    if (!frase) {
      console.log('✅ Não há frase nova para publicar.');
      return;
    }
    console.log(`📝 ${frase.slug}\n\n${legenda(frase)}\n`);
    if (modo === '--simular') return;
  }

  const imagem = frase && (await baixarImagem(frase));
  const browser = await puppeteer.launch({
    executablePath: escolherChrome(process.env, fs.existsSync, ['/usr/bin/google-chrome-stable', '/usr/bin/google-chrome', '/usr/bin/chromium']),
    headless: modo !== '--login',
    userDataDir: NO_GITHUB ? undefined : PERFIL,
    defaultViewport: { width: 1280, height: 900 },
    args: [...ARGUMENTOS_CHROME_INSTAGRAM, '--lang=pt-BR'] // os botões são procurados pelo texto
  });
  let page;
  try {
    page = (await browser.pages())[0] || (await browser.newPage());
    if (NO_GITHUB) await carregarCookies(browser);

    if (modo === '--login') {
      await page.goto('https://www.instagram.com/', { waitUntil: 'domcontentloaded' });
      console.log('👉 Entre na conta na janela que abriu. Ela fecha sozinha depois do login.');
      // o login vale quando o cookie de sessão aparece, qualquer que seja a tela
      const limite = Date.now() + 1800000;
      while (!(await browser.cookies()).some((c) => c.name === 'sessionid' && c.domain.endsWith('instagram.com'))) {
        if (Date.now() > limite) throw new Error('O login não foi concluído nesta janela.');
        await esperar(2000);
      }
      await esperar(10000);
      console.log('✅ Sessão salva neste computador.');
      return;
    }

    await entrar(page);
    if (!(await page.$(SELETOR_CRIAR_POST))) await diagnosticarLogin(page);
    if (await publicar(page, imagem, legenda(frase), modo === '--teste')) {
      fs.writeFileSync(HISTORICO, `${JSON.stringify([...postadas, frase.slug], null, 2)}\n`);
      console.log('✅ Publicado.');
    }
    if (NO_GITHUB) await guardarCookies(browser);
  } catch (erro) {
    // Log público: só endereço, título e botões, sem textos de diálogo que possam citar e-mail ou telefone
    if (page) {
      const { endereco, titulo, botoes } = await descreverTela(page);
      console.error(`🔎 Tela: ${JSON.stringify({ endereco, titulo, botoes })}`);
    }
    throw erro;
  } finally {
    await browser.close();
  }
}

main().catch((erro) => {
  console.error(`❌ ${erro.message}`);
  process.exitCode = 1;
});
