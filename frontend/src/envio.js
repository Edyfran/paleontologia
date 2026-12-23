// Manda o vídeo em partes. Depois de uma queda, continua de onde parou.

const ESPERAS = [1, 2, 4, 8, 15, 30, 30, 30, 30, 30]; // segundos
const MAXIMO = 2 * 1024 ** 3;

class Parou extends Error {}
class Cair extends Error {} // vale a pena tentar de novo

const SESSAO =
  'Sua sessão caiu. Entre de novo no painel em outra aba, volte aqui e toque em Enviar.';

function cookie(nome) {
  const achado = document.cookie.match(new RegExp(`(?:^|; )${nome}=([^;]*)`));
  return achado ? decodeURIComponent(achado[1]) : '';
}

const megas = (bytes) =>
  `${(bytes / 1024 ** 2).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} MB`;

function duracao(segundos) {
  if (segundos < 60) return `${Math.ceil(segundos)} s`;
  const minutos = Math.ceil(segundos / 60);
  return minutos < 60 ? `${minutos} min` : `${Math.floor(minutos / 60)} h ${minutos % 60} min`;
}

function iniciar(raiz) {
  const [arquivo, barra, andamento, estado, enviar, cancelar] = [
    'input[type=file]',
    'progress',
    '[data-andamento]',
    '[data-estado]',
    '[data-enviar]',
    '[data-cancelar]',
  ].map((seletor) => raiz.querySelector(seletor));
  const csrf = () => cookie('csrftoken') || raiz.querySelector('[name=csrfmiddlewaretoken]').value;

  let enviando = false;
  let desistiu = false;
  let pedido = null;
  let acordar = null;
  let envio = cancelar.dataset.id || '';

  const avisar = (texto) => {
    estado.textContent = texto;
  };

  // Devolve o JSON de uma resposta 200 ou de um 409 que diz onde continuar.
  function postar(url, corpo, tipo, aoSubir) {
    return new Promise((resolver, recusar) => {
      const xhr = new XMLHttpRequest();
      pedido = xhr;
      xhr.open('POST', url);
      xhr.setRequestHeader('X-CSRFToken', csrf());
      if (tipo) xhr.setRequestHeader('Content-Type', tipo);
      xhr.timeout = 180000;
      if (aoSubir) xhr.upload.onprogress = (e) => aoSubir(e.loaded);
      xhr.onerror = xhr.ontimeout = () => recusar(new Cair('Sem conexão.'));
      xhr.onabort = () => recusar(new Parou('Envio cancelado.'));
      xhr.onload = () => {
        if (xhr.responseURL.includes('/entrar/')) return recusar(new Parou(SESSAO));
        let dados = {};
        try {
          dados = JSON.parse(xhr.responseText);
        } catch {
          // Página de erro do servidor: vale o status.
        }
        const { status } = xhr;
        if (status === 200) return resolver(dados);
        if (status === 409 && Number.isInteger(dados.recebido)) {
          return resolver({ ...dados, conflito: true });
        }
        if (status === 429 || (status >= 500 && status !== 507)) {
          return recusar(new Cair('O servidor está ocupado.'));
        }
        const padrao = {
          403: 'O portal recusou o envio. Recarregue a página e tente de novo.',
          404: 'Este envio não existe mais. Recarregue a página para ver se o vídeo chegou.',
          413: 'O servidor recusou o tamanho da parte.',
        };
        recusar(new Parou(dados.erro || padrao[status] || `O servidor recusou (${status}).`));
      };
      xhr.send(corpo);
    });
  }

  const esperar = (segundos) =>
    new Promise((resolver) => {
      const fim = () => {
        clearTimeout(relogio);
        window.removeEventListener('online', fim);
        acordar = null;
        resolver();
      };
      const relogio = setTimeout(fim, segundos * 1000);
      window.addEventListener('online', fim);
      acordar = fim;
    });

  // Repete o que caiu, com espera crescente.
  async function insistir(acao) {
    for (let vez = 0; ; vez += 1) {
      try {
        return await acao();
      } catch (erro) {
        if (desistiu) throw new Parou('Envio cancelado.');
        if (!(erro instanceof Cair)) throw erro;
        if (vez >= ESPERAS.length) {
          throw new Parou(`${erro.message} O envio parou. Toque em Enviar para continuar.`);
        }
        avisar(`${erro.message} Tentando de novo em ${ESPERAS[vez]} s...`);
        await esperar(ESPERAS[vez]);
        if (desistiu) throw new Parou('Envio cancelado.');
      }
    }
  }

  async function mandar(video) {
    const corpo = new URLSearchParams({ tamanho: video.size, marca: video.lastModified });
    const inicio = await insistir(() => postar(raiz.dataset.comecar, corpo));
    envio = inicio.envio;
    cancelar.hidden = false;
    const base = `/painel/dinotour/envios/${envio}/`;
    let { recebido } = inicio;
    const amostras = []; // [instante, bytes enviados] dos últimos segundos

    const mostrar = (bytes) => {
      const agora = performance.now();
      amostras.push([agora, bytes]);
      while (amostras.length > 2 && agora - amostras[0][0] > 10000) amostras.shift();
      barra.value = (bytes * 100) / video.size;
      const [antes, de] = amostras[0];
      const porSegundo = ((bytes - de) * 1000) / (agora - antes);
      let texto = `${megas(bytes)} de ${megas(video.size)} (${Math.floor(barra.value)}%)`;
      if (agora - antes > 1000 && porSegundo > 0) {
        texto += ` · cerca de ${megas(porSegundo)}/s · faltam cerca de ${duracao((video.size - bytes) / porSegundo)}`;
      }
      andamento.textContent = texto;
    };

    mostrar(recebido);
    let conflitos = 0;
    for (;;) {
      avisar('Enviando...');
      const resposta = await insistir(() =>
        postar(
          `${base}?inicio=${recebido}`,
          video.slice(recebido, recebido + inicio.parte),
          'application/octet-stream',
          (subiu) => mostrar(recebido + subiu),
        ),
      );
      if (resposta.conflito) {
        conflitos += 1;
        if (conflitos > ESPERAS.length) {
          throw new Parou('Este vídeo está sendo enviado em outra aba ou aparelho.');
        }
        if (resposta.recebido === recebido) await esperar(ESPERAS[conflitos - 1]);
      } else {
        conflitos = 0;
      }
      recebido = resposta.recebido;
      mostrar(recebido);
      if (resposta.pronto) return resposta.classe;
    }
  }

  const ocupado = (sim) => {
    enviando = sim;
    enviar.disabled = sim;
    arquivo.disabled = sim;
  };

  enviar.addEventListener('click', async () => {
    const video = arquivo.files[0];
    if (!video) return avisar('Escolha o arquivo do vídeo.');
    if (video.size > MAXIMO) return avisar('O vídeo passa de 2 GB, que é o limite.');
    desistiu = false;
    ocupado(true);
    barra.hidden = false;
    avisar('Começando...');
    try {
      const classe = await mandar(video);
      const nome = { '8k': '8K', '4k': '4K', leve: 'Leve' }[classe];
      avisar(`Vídeo pronto, na versão ${nome}. Recarregando...`);
      ocupado(false);
      setTimeout(() => window.location.reload(), 1500);
    } catch (erro) {
      // O cancelamento escreve a própria mensagem.
      if (!desistiu) avisar(erro.message);
      ocupado(false);
    }
  });

  cancelar.addEventListener('click', async () => {
    if (!envio || !window.confirm('Cancelar o envio e apagar o que já foi?')) return;
    desistiu = true;
    pedido?.abort();
    acordar?.();
    try {
      await postar(`/painel/dinotour/envios/${envio}/cancelar/`, null);
    } catch (erro) {
      avisar(`Não deu para cancelar. ${erro.message}`);
      return;
    }
    envio = '';
    cancelar.hidden = true;
    barra.hidden = true;
    andamento.textContent = '';
    raiz.querySelector('[data-parado]')?.remove();
    avisar('Envio cancelado.');
  });

  window.addEventListener('beforeunload', (e) => {
    if (!enviando) return;
    e.preventDefault();
    e.returnValue = '';
  });
}

const raiz = document.querySelector('[data-envio]');
if (raiz) iniciar(raiz);
