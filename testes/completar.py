"""Cenários novos (C1 a C12): aviso dentro da página antes de finalizar com itens sem resposta e completar a análise
depois de finalizada (ação "completar" do backend), com a API simulada no navegador. Só dados fictícios.
Uso: python3 testes/completar.py <raiz-do-site> [pasta-para-capturas]. Sai com 1 se algum cenário falhar."""
import threading, http.server, functools, sys, os
from playwright.sync_api import sync_playwright
RAIZ = sys.argv[1]
CAPTURAS = sys.argv[2] if len(sys.argv) > 2 else None
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8769), functools.partial(Q, directory=RAIZ))
threading.Thread(target=srv.serve_forever, daemon=True).start()

# Simula a Edge Function com as regras do backend: decidir só antes de finalizar; completar só depois, só item sem
# resposta (decidido é imutável: JA_DECIDIDO; mesma decisão é reenvio); ler traz podeResponder e pendentes.
INIT = r"""
(function(){
  var cfg = window.__cfg || {};
  var n = cfg.n || 3, fin = !!cfg.fin;
  var itens = []; for (var k = 1; k <= n; k++) itens.push({numero:k, area:'Cardápio', titulo:'Item fictício '+k, hoje:'x', proposta:'y', decisao:(cfg.dec||{})[k]||null, observacao:null});
  window.__itens=itens; window.__atraso=0; window.__forcar=null; window.__log=[]; window.__fin=function(){return fin;};
  function pub(){
    return {titulo:'Teste', data:'2026-12-07', finalizada:fin, conteudo:{}, itens:itens.map(function(i){
      var c = JSON.parse(JSON.stringify(i)); c.podeResponder = !fin || !i.decisao; return c; }),
      pendentes: itens.filter(function(i){return !i.decisao;}).map(function(i){return i.numero;}),
      podeCompletar: fin && itens.some(function(i){return !i.decisao;})};
  }
  function ok(){ return new Response(JSON.stringify({ok:true, analise:pub()}), {status:200, headers:{'content-type':'application/json'}}); }
  function erro(c, st){ return new Response(JSON.stringify({ok:false, codigo:c, mensagem:'msg '+c}), {status:st}); }
  window.fetch = function(url, op){
    if (!op || op.method !== 'POST') { window.__log.push('GET'); return Promise.resolve(ok()); }
    var b = JSON.parse(op.body), d = window.__atraso; window.__atraso = 0;
    var forcar = window.__forcar; window.__forcar = null;
    return new Promise(function(res){ setTimeout(function(){
      window.__log.push(b.acao+':'+b.numero+':'+b.decisao+':'+b.observacao);
      if (forcar) { if (forcar.efeito) forcar.efeito(itens); res(erro(forcar.codigo, 409)); return; }
      var it = itens[b.numero-1];
      if (b.acao === 'completar') {
        if (!fin) { res(erro('NAO_FINALIZADA', 409)); return; }
        if (it.decisao && it.decisao !== b.decisao) { res(erro('JA_DECIDIDO', 409)); return; }
        if (!it.decisao) { it.decisao = b.decisao; it.observacao = b.observacao; }
        res(ok()); return;
      }
      if (fin) { res(erro('JA_FINALIZADA', 409)); return; }
      if (b.acao === 'decidir') { it.decisao = b.decisao; it.observacao = b.observacao; }
      if (b.acao === 'aprovar_todos') itens.forEach(function(i){ if (!i.decisao) i.decisao = 'aprovar'; });
      if (b.acao === 'finalizar') fin = true;
      res(ok()); }, d || 30); });
  };
})();
"""
falhas = 0
dialogos = []
def checar(nome, ok, *det):
    global falhas
    print(nome, 'ok' if ok else 'FALHOU', *det); falhas += not ok
def nova(b, cfg='{}', viewport=None):
    pg = b.new_page(viewport=viewport) if viewport else b.new_page()
    pg.on('dialog', lambda d: (dialogos.append(d.message), d.dismiss()))
    pg.add_init_script('window.__cfg=' + cfg + ';' + INIT)
    pg.goto('http://127.0.0.1:8769/cliente/?t=' + 'A' * 43); pg.wait_for_selector('#item-1 .bt-aprovar'); return pg
def clicar_centro(pg, sel):
    # A barra fixa (com o aviso aberto) cobre o pé da tela: rola o botão para o centro antes de tocar, como uma pessoa.
    pg.eval_on_selector(sel, "function(e){e.scrollIntoView({block:'center'});}"); pg.click(sel)
def log(pg): return pg.evaluate('window.__log')
def decisoes(pg): return pg.evaluate('window.__itens.map(function(i){return i.decisao})')
def no_viewport(pg, sel):
    return pg.evaluate("(function(e){var r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight;})(document.querySelector('%s'))" % sel)
def foto(pg, nome):
    if CAPTURAS: pg.screenshot(path=os.path.join(CAPTURAS, nome + '.png'), full_page=False)

with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])

    # C1: finalizar com itens sem resposta mostra o aviso da página (sem alert/confirm) e não envia nada.
    pg = nova(b)
    pg.click('#item-2 .bt-aprovar'); pg.wait_for_timeout(200)
    pg.click('#finalizar'); pg.wait_for_timeout(200)
    txt = pg.inner_text('#confirmar-texto')
    checar('C1', pg.is_visible('#confirmar') and txt == 'Os itens 1 e 3 ainda estão sem resposta. Se finalizar agora, eles ficam de fora.'
           and 'finalizar' not in ' '.join(log(pg)) and pg.evaluate('document.activeElement.id') == 'voltar-responder'
           and pg.inner_text('#voltar-responder') == 'Voltar e responder' and pg.inner_text('#finalizar-mesmo') == 'Finalizar assim mesmo',
           '|', txt, '| log', log(pg))

    # C2: "Voltar e responder" fecha o aviso, rola até o primeiro pendente e põe o foco no Aprovar dele.
    pg.evaluate('window.scrollTo(0, document.body.scrollHeight)')
    pg.click('#voltar-responder'); pg.wait_for_timeout(900)
    checar('C2', not pg.is_visible('#confirmar') and pg.evaluate("document.activeElement === document.querySelector('#item-1 .bt-aprovar')")
           and no_viewport(pg, '#item-1') and not pg.evaluate('window.__fin()'), '| log', log(pg))

    # C3: com o aviso aberto, responder os pendentes atualiza os números e, sem pendentes, o aviso some.
    pg.click('#finalizar'); pg.wait_for_timeout(100)
    clicar_centro(pg, '#item-1 .bt-aprovar'); pg.wait_for_timeout(300)
    um = pg.inner_text('#confirmar-texto')
    clicar_centro(pg, '#item-3 .bt-recusar'); pg.wait_for_timeout(300)
    sumiu = not pg.is_visible('#confirmar')
    pg.click('#finalizar'); pg.wait_for_timeout(400)
    checar('C3', um == 'O item 3 ainda está sem resposta. Se finalizar agora, ele fica de fora.' and sumiu
           and pg.evaluate('window.__fin()') and not pg.is_visible('#confirmar'), '|', um, '| log', log(pg))
    pg.close()

    # C4: nenhum item respondido: aviso próprio; Esc fecha sem enviar.
    pg = nova(b)
    pg.click('#finalizar'); pg.wait_for_timeout(200)
    txt = pg.inner_text('#confirmar-texto')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(100)
    checar('C4', txt.startswith('Você ainda não respondeu nenhum item.') and not pg.is_visible('#confirmar') and log(pg) == ['GET'], '|', txt)
    pg.close()

    # C5: "Finalizar assim mesmo" finaliza; o resumo mostra aprovados, recusados e pendentes; pendentes seguem ativos.
    pg = nova(b, '{n: 11}', viewport={'width': 390, 'height': 844})
    for k in range(2, 10): pg.click('#item-%d .bt-aprovar' % k); pg.wait_for_timeout(80)
    pg.wait_for_timeout(300)
    pg.click('#finalizar'); pg.wait_for_timeout(200)
    txt = pg.inner_text('#confirmar-texto')
    checar('C5a', txt == 'Os itens 1, 10 e 11 ainda estão sem resposta. Se finalizar agora, eles ficam de fora.'
           and no_viewport(pg, '#confirmar') and no_viewport(pg, '#finalizar-mesmo'), '|', txt)
    foto(pg, 'c5-aviso-celular')
    pg.click('#finalizar-mesmo'); pg.wait_for_timeout(500)
    res = pg.inner_text('.resumo-final')
    ainda = pg.inner_text('.ainda')
    ativos = [pg.is_enabled('#item-%d .bt-aprovar' % k) for k in (1, 10, 11)]
    travados = [pg.is_disabled('#item-%d .bt-aprovar' % k) and pg.is_disabled('#item-%d .bt-recusar' % k) for k in range(2, 10)]
    linhas = pg.evaluate("Array.prototype.map.call(document.querySelectorAll('.resumo-final li'), function(l){return l.textContent;})")
    checar('C5b', pg.evaluate('window.__fin()') and linhas == ['8 aprovados', '0 recusados', '3 sem resposta']
           and 'Você ainda pode responder estes itens' in ainda and 'Itens 1, 10 e 11.' in ainda
           and all(ativos) and all(travados) and pg.locator('.item-pendente').count() == 3
           and pg.inner_text('#finalizar') == 'Respostas enviadas', '|', res.replace('\n', ' '), '|', ainda.replace('\n', ' '))
    foto(pg, 'c5-resumo-celular')

    # C6: aprovar um pendente depois de finalizar grava na hora pela ação completar.
    pg.click('#item-10 .bt-aprovar'); pg.wait_for_timeout(400)
    checar('C6', log(pg)[-1] == 'completar:10:aprovar:null' and pg.is_disabled('#item-10 .bt-aprovar')
           and pg.inner_text('#item-10 .bt-aprovar') == 'Aprovado' and 'Itens 1 e 11.' in pg.inner_text('.ainda')
           and pg.inner_text('.completados') == 'Resposta do item 10 enviada.', '| log', log(pg)[-1])

    # C7: "Recusar ou comentar" abre a caixa sem enviar; Cancelar fecha sem enviar.
    antes = len(log(pg))
    pg.click('#item-11 .bt-recusar'); pg.wait_for_timeout(200)
    aberta = pg.is_visible('#recusa-11') and pg.evaluate("document.activeElement.id") == 'recusa-11'
    pg.click('#item-11 .bt-cancelar'); pg.wait_for_timeout(200)
    checar('C7', aberta and not pg.is_visible('#recusa-11') and len(log(pg)) == antes, '| log', log(pg)[antes:])

    # C8: recusar com comentário: envia completar com a observação; item 11 trava.
    pg.click('#item-11 .bt-recusar'); pg.fill('#recusa-11', '  Agora não, fictício  ')
    pg.click('#item-11 .bt-enviar-recusa'); pg.wait_for_timeout(400)
    checar('C8', log(pg)[-1] == 'completar:11:recusar:Agora não, fictício' and pg.is_disabled('#item-11 .bt-recusar')
           and pg.inner_text('#item-11 .bt-recusar') == 'Recusado' and pg.is_disabled('#item-11 textarea')
           and pg.input_value('#item-11 textarea') == 'Agora não, fictício' and pg.inner_text('.ainda').startswith('Você ainda pode')
           and 'Item 1.' in pg.inner_text('.ainda'), '| log', log(pg)[-1])

    # C9: último pendente respondido: o bloco "ainda pode responder" some e nada mais fica ativo.
    pg.click('#item-1 .bt-aprovar'); pg.wait_for_timeout(400)
    todos = all(pg.is_disabled('#item-%d .bt-aprovar' % k) for k in range(1, 12))
    checar('C9', pg.locator('.ainda').count() == 0 and todos and pg.inner_text('.completados') == 'Respostas dos itens 1, 10 e 11 enviadas.'
           and decisoes(pg).count(None) == 0, '| resumo', pg.inner_text('.resumo-final').replace('\n', ' '))
    foto(pg, 'c9-completo-celular')
    pg.close()

    # C10: página aberta já finalizada com pendentes (o caso real: voltar pelo mesmo link) mostra o resumo e libera os pendentes.
    pg = nova(b, "{n: 4, fin: true, dec: {2: 'aprovar', 3: 'recusar'}}")
    checar('C10', pg.is_visible('.obrigado') and 'Itens 1 e 4.' in pg.inner_text('.ainda') and pg.is_enabled('#item-1 .bt-aprovar')
           and pg.is_enabled('#item-4 .bt-recusar') and pg.is_disabled('#item-2 .bt-recusar') and pg.is_disabled('#item-3 .bt-aprovar')
           and pg.locator('.aprovar-todos').count() == 0)

    # C11: o servidor diz que o item já foi respondido (outra aba): mostra a mensagem e recarrega o estado real.
    pg.evaluate("window.__forcar={codigo:'JA_DECIDIDO', efeito:function(it){it[0].decisao='recusar';}}")
    pg.click('#item-1 .bt-aprovar'); pg.wait_for_timeout(600)
    checar('C11', pg.inner_text('#aviso') == 'msg JA_DECIDIDO' and log(pg)[-1] == 'GET' and pg.inner_text('#item-1 .bt-recusar') == 'Recusado'
           and pg.is_disabled('#item-1 .bt-aprovar') and 'Item 4.' in pg.inner_text('.ainda'), '| log', log(pg))

    # C12: clique duplo rápido não envia duas vezes.
    pg.evaluate('window.__atraso=600')
    pg.click('#item-4 .bt-aprovar'); pg.click('#item-4 .bt-aprovar', force=True); pg.wait_for_timeout(1000)
    checar('C12', [l for l in log(pg) if l.startswith('completar:4')] == ['completar:4:aprovar:null'], '| log', log(pg))
    pg.close()

    checar('C13 sem alert/confirm do navegador', dialogos == [], dialogos)
    b.close()
srv.shutdown(); sys.exit(1 if falhas else 0)
