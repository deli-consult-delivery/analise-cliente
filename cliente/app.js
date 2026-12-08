// Página da análise para o cliente (CON-603). Lê ?t=<token>, busca a análise na função analise-cliente e registra
// as decisões. Todo texto vindo do servidor entra por textContent (nunca innerHTML). O token não vai para log nem para
// outro domínio (meta referrer no-referrer).
(function () {
  'use strict';
  var API = (document.querySelector('meta[name="api-analise"]') || {}).content || '';
  // Não roda dentro de moldura de outro site (o GitHub Pages não permite o cabeçalho frame-ancestors).
  if (window.top !== window.self) { document.documentElement.textContent = 'Abra este link diretamente no navegador.'; return; }
  var token = new URLSearchParams(location.search).get('t') || '';
  // travaObs: finalizar ou aprovar todos em andamento; as observações ficam travadas para nenhum texto se perder.
  var estado = { analise: null, finalizada: false, ocupado: false, travaObs: false, rascunhos: {} };
  var AREA_CLASSE = { 'Visibilidade': 'visibilidade', 'Cardápio': 'cardapio', 'Promoções': 'promocoes', 'Clientes': 'clientes', 'Operação': 'operacao' };
  var TONS = { ruim: 1, bom: 1, meta: 1 };
  var CORES_GRUPO = { novos: 1, frequentes: 1, recuperados: 1, alerta: 1 };

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, texto) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (texto !== undefined && texto !== null) e.textContent = String(texto);
    return e;
  }
  function add(pai) { for (var i = 1; i < arguments.length; i++) if (arguments[i]) pai.appendChild(arguments[i]); return pai; }
  function num(v) { var n = Number(v); return isFinite(n) && n > 0 ? n : 0; }
  function pct(v, max) { return Math.max(2, Math.min(100, max > 0 ? (num(v) / max) * 100 : 0)).toFixed(1) + '%'; }
  function dataBR(iso) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ''); return m ? m[3] + '/' + m[2] + '/' + m[1] : ''; }
  function texto(v) { return typeof v === 'string' ? v : ''; }

  function aviso(msg) {
    var a = $('aviso');
    a.textContent = msg || '';
    a.hidden = !msg;
  }

  function mostrarEstado(titulo, msg) {
    var c = $('conteudo');
    c.textContent = '';
    var s = el('section', 'estado');
    add(s, el('h2', null, titulo), el('p', null, msg));
    c.appendChild(s);
    $('barra').hidden = true;
  }

  function chamar(metodo, corpo) {
    var opcoes = { method: metodo, cache: 'no-store', credentials: 'omit', referrerPolicy: 'no-referrer' };
    // Pedido pendurado não pode travar a fila: 20 s e desiste com a mensagem de conexão.
    var ctl = typeof AbortController === 'function' ? new AbortController() : null;
    var limite = ctl ? setTimeout(function () { ctl.abort(); }, 20000) : null;
    if (ctl) opcoes.signal = ctl.signal;
    var url = API;
    if (metodo === 'GET') url += '?t=' + encodeURIComponent(token);
    else { opcoes.headers = { 'content-type': 'application/json' }; opcoes.body = JSON.stringify(Object.assign({ t: token }, corpo)); }
    return fetch(url, opcoes).then(function (r) {
      clearTimeout(limite);
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok || !j || j.ok !== true) {
          var e = new Error((j && j.mensagem) || 'Não foi possível agora. Tente de novo em instantes.');
          e.codigo = j && j.codigo; throw e;
        }
        return j;
      });
    }, function () { clearTimeout(limite); throw new Error('Sem conexão. Confira a internet e tente de novo.'); });
  }

  // ------------------------------------------------------------ cabeçalho e gráficos

  function renderTopo(a) {
    var c = a.conteudo || {}, cab = c.cabecalho || {};
    document.title = (a.titulo || 'Análise da sua loja') + ' | Consult Delivery';
    $('topo-data').textContent = a.data ? 'Análise de ' + dataBR(a.data) : '';
    $('titulo-a').textContent = texto(cab.titulo) || a.titulo || 'Análise da sua loja';
    $('titulo-b').textContent = texto(cab.destaque);
    $('resumo').textContent = texto(cab.resumo);
    var k = $('kpis'); k.textContent = '';
    (Array.isArray(c.kpis) ? c.kpis : []).slice(0, 8).forEach(function (x) {
      var nota = el('div', 'kpi-nota' + (TONS[x.tom] ? ' ' + x.tom : ''), x.nota);
      k.appendChild(add(el('div', 'kpi'), el('div', 'kpi-rotulo', x.rotulo), el('div', 'kpi-valor', x.valor), nota));
    });
  }

  function cardFunil(f) {
    var etapas = Array.isArray(f.etapas) ? f.etapas : [];
    if (!etapas.length) return null;
    var card = add(el('div', 'card largo'), el('h2', null, f.titulo), el('p', 'sub', f.texto));
    etapas.forEach(function (e) {
      var loja = el('div', 'barra-cor loja'); loja.style.width = pct(e.loja, 100);
      var conc = el('div', 'barra-cor conc'); conc.style.width = pct(e.concorrencia, 100);
      card.appendChild(add(el('div', 'funil-linha'), el('div', 'funil-nome', e.nome), add(el('div', 'funil-barras'),
        add(el('div', 'barra-par'), loja, el('span', 'barra-valor', num(e.loja) + '%')),
        add(el('div', 'barra-par'), conc, el('span', 'barra-valor conc', num(e.concorrencia) + '%')))));
    });
    return card;
  }

  function cardLeitura(l) {
    if (!l || !(l.destaque || l.texto)) return null;
    return add(el('div', 'card estreito leitura'), el('div', 'rotulo', l.rotulo || 'O que isso quer dizer'),
      el('p', 'forte', l.destaque), el('p', 'fraco', l.texto));
  }

  function cardSuper(s) {
    var ind = Array.isArray(s.indicadores) ? s.indicadores : [];
    if (!ind.length) return null;
    var grade = el('div', 'super-grade');
    ind.forEach(function (i) {
      var barra = el('div'); barra.style.width = pct(i.progresso, 100);
      grade.appendChild(add(el('div', 'super-item'), el('div', 'super-nome', i.nome), el('div', 'super-valor', i.valor),
        add(el('div', 'trilho'), barra), el('div', 'super-meta', i.meta)));
    });
    return add(el('section', 'card'), el('h2', null, s.titulo), el('p', 'sub', s.texto), grade);
  }

  function cardLista(dados, campo, classeFixa) {
    var itens = Array.isArray(dados[campo]) ? dados[campo] : [];
    if (!itens.length) return null;
    var max = itens.reduce(function (m, x) { return Math.max(m, num(x.n)); }, 0);
    var card = add(el('div', 'card metade'), el('h2', null, dados.titulo), el('p', 'sub', dados.texto));
    itens.forEach(function (x) {
      var b = el('div', 'lista-barra' + (classeFixa ? '' : (CORES_GRUPO[x.cor] ? ' ' + x.cor : '')));
      b.style.width = pct(x.n, max);
      card.appendChild(add(el('div', 'lista-linha'), el('span', null, x.nome), b, el('span', 'num', num(x.n).toLocaleString('pt-BR'))));
    });
    if (dados.rodape) card.appendChild(el('p', 'rodape-card', dados.rodape));
    return card;
  }

  // ------------------------------------------------------------ propostas

  function contar() {
    var itens = estado.analise.itens, ap = 0, rc = 0;
    itens.forEach(function (i) { if (i.decisao === 'aprovar') ap++; else if (i.decisao === 'recusar') rc++; });
    return { ap: ap, rc: rc, falta: itens.length - ap - rc };
  }

  function renderBarra() {
    var n = contar(), c = $('contagem');
    c.textContent = '';
    add(c, el('b', 'n-ap', n.ap), document.createTextNode(n.ap === 1 ? ' aprovado · ' : ' aprovados · '),
      el('b', 'n-rc', n.rc), document.createTextNode(n.rc === 1 ? ' recusado · ' : ' recusados · '),
      document.createTextNode(n.falta + ' sem resposta'));
    var b = $('finalizar');
    b.textContent = estado.finalizada ? 'Respostas enviadas' : (estado.ocupado ? 'Enviando…' : 'Finalizar e enviar');
    b.disabled = estado.finalizada || estado.ocupado;
    $('barra').hidden = false;
  }

  function cartaoItem(it) {
    var art = el('article', 'item' + (it.decisao === 'aprovar' ? ' ap' : it.decisao === 'recusar' ? ' rc' : ''));
    art.id = 'item-' + it.numero;
    var numEl = el('span', 'item-num ' + (AREA_CLASSE[it.area] || 'cardapio'), it.numero);
    numEl.setAttribute('aria-hidden', 'true');
    var corpo = add(el('div', 'item-texto'), el('span', 'item-area', it.area), el('h3', null, it.titulo));
    var hoje = el('p'); add(hoje, el('b', null, 'Hoje: '), document.createTextNode(it.hoje));
    var prop = el('p', 'proposta'); add(prop, el('b', null, 'Proposta: '), document.createTextNode(it.proposta));
    add(corpo, hoje, prop);
    art.appendChild(add(el('div', 'item-topo'), numEl, corpo));

    var bAp = el('button', 'bt-aprovar', it.decisao === 'aprovar' ? 'Aprovado' : 'Aprovar');
    var bRc = el('button', 'bt-recusar', it.decisao === 'recusar' ? 'Recusado' : 'Recusar ou comentar');
    [bAp, bRc].forEach(function (b) { b.type = 'button'; b.disabled = estado.finalizada || estado.ocupado; });
    bAp.setAttribute('aria-pressed', String(it.decisao === 'aprovar'));
    bRc.setAttribute('aria-pressed', String(it.decisao === 'recusar'));
    bAp.setAttribute('aria-label', 'Aprovar o item ' + it.numero + ': ' + it.titulo);
    bRc.setAttribute('aria-label', 'Recusar ou comentar o item ' + it.numero + ': ' + it.titulo);
    bAp.addEventListener('click', function () { decidir(it.numero, 'aprovar'); });
    bRc.addEventListener('click', function () { decidir(it.numero, 'recusar'); });
    art.appendChild(add(el('div', 'item-botoes'), bAp, bRc));

    if (it.decisao) {
      var rotulo = el('label', 'obs');
      rotulo.appendChild(document.createTextNode(it.decisao === 'recusar' ? 'Por que não, ou o que mudaria? (opcional)' : 'Sua observação (opcional)'));
      var ta = el('textarea');
      ta.rows = 2; ta.maxLength = 1000;
      ta.placeholder = 'Ex.: pode fazer, mas só na semana que vem';
      ta.value = !estado.finalizada && estado.rascunhos[it.numero] !== undefined ? estado.rascunhos[it.numero] : (it.observacao || '');
      ta.disabled = estado.finalizada || estado.travaObs;
      var salvo = el('span', 'obs-salvo', '');
      salvo.setAttribute('aria-live', 'polite');
      var tempo = null;
      ta.addEventListener('input', function () {
        estado.rascunhos[it.numero] = ta.value; salvo.textContent = '';
        clearTimeout(tempo); tempo = setTimeout(function () { salvarObs(it.numero, salvo).catch(function () {}); }, 1200);
      });
      ta.addEventListener('blur', function () { clearTimeout(tempo); salvarObs(it.numero, salvo).catch(function () {}); });
      add(rotulo, ta, salvo);
      art.appendChild(rotulo);
    }
    return art;
  }

  function itemPorNumero(n) { return estado.analise.itens.filter(function (i) { return i.numero === n; })[0]; }

  function aplicar(analise) {
    // Guarda rascunhos de observação ainda não salvos e redesenha a lista.
    estado.analise = analise;
    estado.finalizada = !!analise.finalizada;
    if (estado.finalizada) estado.rascunhos = {};
    renderPropostas();
    renderBarra();
  }

  // Todo POST passa por uma fila única: um só pedido por vez, na ordem em que o cliente agiu. O corpo é montado
  // na hora de enviar, com a decisão que vale naquele momento; assim uma observação salva no blur nunca leva a
  // decisão antiga por cima de um "Recusar" clicado logo depois (nem o contrário).
  var fila = Promise.resolve();
  function emOrdem(montar) {
    var vez = fila.then(function () {
      var corpo = montar();
      return corpo ? chamar('POST', corpo) : null;
    });
    fila = vez.catch(function () {});
    return vez;
  }

  // Cada chamada entra na fila e lê o rascunho na hora do envio: o texto mais novo sempre vai, e repetições sem
  // mudança viram no-op. No erro a promise rejeita (o rascunho fica guardado), para o finalizar não seguir sem ele.
  function salvarObs(n, marcador) {
    var enviado = null;
    return emOrdem(function () {
      var it = itemPorNumero(n);
      if (!it || !it.decisao || estado.finalizada || estado.rascunhos[n] === undefined) return null;
      var obs = estado.rascunhos[n].trim();
      if (obs === (it.observacao || '')) { delete estado.rascunhos[n]; return null; }
      enviado = estado.rascunhos[n];
      return { acao: 'decidir', numero: n, decisao: it.decisao, observacao: obs || null };
    }).then(function (r) {
      if (!r) return;
      if (estado.rascunhos[n] === enviado) delete estado.rascunhos[n];
      var novo = r.analise.itens.filter(function (i) { return i.numero === n; })[0];
      var it = itemPorNumero(n);
      if (novo && it) { it.decisao = novo.decisao; it.observacao = novo.observacao; }
      if (marcador && marcador.isConnected) marcador.textContent = 'Observação salva.';
      aviso('');
    }, function (e) {
      // Propaga com a mensagem específica: quem chamou (finalizar, aprovar todos) mostra este mesmo aviso.
      var erro = new Error('Sua observação do item ' + n + ' ainda não foi salva. ' + e.message);
      erro.codigo = e.codigo;
      aviso(erro.message);
      throw erro;
    });
  }

  function decidir(n, decisao) {
    if (estado.finalizada || estado.ocupado) return;
    estado.ocupado = true; renderBarra();
    var enviado;
    emOrdem(function () {
      enviado = estado.rascunhos[n];
      var obs = enviado !== undefined ? enviado.trim() : (itemPorNumero(n).observacao || '');
      return { acao: 'decidir', numero: n, decisao: decisao, observacao: obs || null };
    })
      .then(function (r) {
        // Texto digitado durante o pedido continua como rascunho e é salvo depois.
        if (estado.rascunhos[n] === enviado) delete estado.rascunhos[n];
        else if (estado.rascunhos[n] !== undefined) setTimeout(function () { salvarObs(n).catch(function () {}); }, 0);
        estado.ocupado = false; aviso(''); aplicar(r.analise);
        var ta = document.querySelector('#item-' + n + ' textarea');
        if (ta && decisao === 'recusar') ta.focus();
      })
      .catch(function (e) { estado.ocupado = false; renderBarra(); renderPropostas(); aviso(e.message); });
  }

  // Liga ou desliga a trava das caixas de observação já na tela (finalizar e aprovar todos).
  function travarObs(sim) {
    estado.travaObs = sim;
    Array.prototype.forEach.call(document.querySelectorAll('#propostas textarea'), function (t) {
      t.disabled = estado.finalizada || sim;
    });
  }

  function aprovarTodos() {
    if (estado.finalizada || estado.ocupado) return;
    estado.ocupado = true; renderBarra();
    var pedido = esperarSalvamentos();
    travarObs(true);
    pedido.then(function () { return emOrdem(function () { return { acao: 'aprovar_todos' }; }); })
      .then(function (r) { estado.ocupado = false; travarObs(false); aviso(''); aplicar(r.analise); })
      .catch(function (e) { estado.ocupado = false; travarObs(false); renderBarra(); aviso(e.message); });
  }

  // Enfileira o salvamento de todo rascunho; rejeita se algum falhar ou se ainda sobrar texto sem salvar.
  function esperarSalvamentos() {
    var pend = Object.keys(estado.rascunhos).map(function (n) { return salvarObs(Number(n)); });
    return Promise.all(pend).then(function () {
      var sobra = Object.keys(estado.rascunhos).filter(function (n) {
        var it = itemPorNumero(Number(n));
        return it && it.decisao && estado.rascunhos[n].trim() !== (it.observacao || '');
      });
      if (sobra.length) throw new Error('A observação do item ' + sobra[0] + ' ainda não foi salva. Tente de novo.');
    });
  }

  function finalizar() {
    if (estado.finalizada || estado.ocupado) return;
    var n = contar();
    if (n.ap + n.rc === 0) {
      if (!window.confirm('Você ainda não respondeu nenhum item. Enviar assim mesmo? Nada será alterado na sua loja.')) return;
    } else if (n.falta > 0 && !window.confirm(n.falta + (n.falta === 1 ? ' item ficou' : ' itens ficaram') + ' sem resposta. Enviar assim mesmo?')) return;
    estado.ocupado = true; renderBarra();
    var pedido = esperarSalvamentos();
    travarObs(true);
    pedido.then(function () { return emOrdem(function () { return { acao: 'finalizar' }; }); })
      .then(function (r) { estado.ocupado = false; travarObs(false); aviso(''); aplicar(r.analise); window.scrollTo({ top: 0 }); })
      .catch(function (e) { estado.ocupado = false; travarObs(false); renderBarra(); aviso(e.message); });
  }

  var blocoPropostas = null;
  function renderPropostas() {
    var a = estado.analise, c = a.conteudo || {}, p = c.propostas || {};
    var sec = el('section', 'propostas');
    sec.id = 'propostas';
    var topo = add(el('div'), el('h2', null, p.titulo || 'O que propomos'),
      el('p', null, p.texto || 'Aprove cada ponto ou recuse com uma observação. Nada é alterado na sua loja sem a sua aprovação.'));
    var linha = add(el('div', 'propostas-topo'), topo);
    if (!estado.finalizada) {
      // Recusas explícitas continuam recusas: com alguma recusa, o botão aprova só os itens sem resposta.
      var temRecusa = contar().rc > 0;
      var bt = el('button', 'aprovar-todos', temRecusa ? 'Aprovar os demais' : 'Aprovar todos');
      if (temRecusa) bt.title = 'Aprova os itens ainda sem resposta. Os que você recusou continuam recusados.';
      bt.type = 'button'; bt.disabled = estado.ocupado;
      bt.addEventListener('click', aprovarTodos);
      linha.appendChild(bt);
    }
    sec.appendChild(linha);
    if (estado.finalizada) {
      var n = contar();
      var ob = add(el('div', 'obrigado'), el('h2', null, 'Respostas enviadas. Obrigado!'),
        el('p', null, n.ap + (n.ap === 1 ? ' item aprovado' : ' itens aprovados') + ' e ' + n.rc + (n.rc === 1 ? ' recusado' : ' recusados')
          + '. Seu consultor já recebeu e começa pelos itens aprovados. Em 30 dias refazemos a análise para medir o resultado.'));
      sec.appendChild(ob);
    }
    a.itens.forEach(function (it) { sec.appendChild(cartaoItem(it)); });
    if (c.pergunta) {
      var q = el('div', 'pergunta');
      add(q, el('b', null, 'Uma pergunta: '), document.createTextNode(c.pergunta));
      sec.appendChild(q);
    }
    // Mantém o foco e a rolagem ao redesenhar.
    var el0 = document.activeElement;
    var ativo = el0 && el0.closest ? el0.closest('article') : null;
    var idAtivo = ativo ? ativo.id : null;
    var emTexto = el0 && el0.tagName === 'TEXTAREA' ? { ini: el0.selectionStart, fim: el0.selectionEnd } : null;
    if (blocoPropostas && blocoPropostas.parentNode) blocoPropostas.parentNode.replaceChild(sec, blocoPropostas);
    else $('conteudo').appendChild(sec);
    blocoPropostas = sec;
    if (idAtivo && emTexto) {
      var t = document.querySelector('#' + idAtivo + ' textarea');
      if (t && !t.disabled) { t.focus({ preventScroll: true }); try { t.setSelectionRange(emTexto.ini, emTexto.fim); } catch (e) { /* sem seleção */ } return; }
    }
    if (idAtivo) { var b = document.querySelector('#' + idAtivo + ' button[aria-pressed="true"]'); if (b) b.focus({ preventScroll: true }); }
  }

  function render(a) {
    estado.analise = a;
    estado.finalizada = !!a.finalizada;
    renderTopo(a);
    var c = a.conteudo || {}, main = $('conteudo');
    main.textContent = '';
    blocoPropostas = null;
    if (c.funil) {
      var l1 = add(el('section', 'linha-cards'), cardFunil(c.funil), cardLeitura(c.funil.leitura));
      if (l1.children.length) main.appendChild(l1);
    }
    if (c.superSelo) add(main, cardSuper(c.superSelo));
    var l2 = add(el('section', 'linha-cards'), c.clientes ? cardLista(c.clientes, 'grupos', false) : null,
      c.maisVendidos ? cardLista(c.maisVendidos, 'itens', true) : null);
    if (l2.children.length) main.appendChild(l2);
    renderPropostas();
    renderBarra();
  }

  function iniciar() {
    $('finalizar').addEventListener('click', finalizar);
    if (!/^[A-Za-z0-9_-]{43}$/.test(token) || !API) {
      mostrarEstado('Link incompleto', 'Abra o link exatamente como recebeu no WhatsApp. Se continuar assim, peça um novo ao seu consultor.');
      return;
    }
    chamar('GET').then(function (r) { render(r.analise); })
      .catch(function (e) { mostrarEstado('Não foi possível abrir a análise', e.message); });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', iniciar); else iniciar();
})();
