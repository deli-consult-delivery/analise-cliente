"""Cenários novos (S11 a S16) da trava das observações e do aviso específico, com a API simulada.
Uso: python3 trava-obs.py <raiz-do-site>. Sai com 1 se algum cenário falhar. Só dados fictícios."""
import threading, http.server, functools, sys
from playwright.sync_api import sync_playwright
RAIZ = sys.argv[1]
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8768), functools.partial(Q, directory=RAIZ))
threading.Thread(target=srv.serve_forever, daemon=True).start()
INIT = r"""
(function(){
  var itens=[1,2,3].map(function(n){return {numero:n,area:'Cardápio',titulo:'Item '+n,hoje:'x',proposta:'y',decisao:null,observacao:null};});
  var fin=false;
  window.__itens=itens; window.__atraso=0; window.__falhar=0; window.__log=[];
  function resp(){return new Response(JSON.stringify({ok:true,analise:{titulo:'T',data:'2026-12-07',finalizada:fin,conteudo:{},itens:JSON.parse(JSON.stringify(itens))}}),{status:200,headers:{'content-type':'application/json'}});}
  window.fetch=function(url,op){
    if(!op||op.method!=='POST') return Promise.resolve(resp());
    var b=JSON.parse(op.body); var d=window.__atraso; window.__atraso=0; var f=window.__falhar>0; if(f) window.__falhar--;
    return new Promise(function(ok){ setTimeout(function(){
      if(f){ window.__log.push('ERRO '+b.acao); ok(new Response(JSON.stringify({ok:false,mensagem:'falhou'}),{status:500})); return; }
      window.__log.push(b.acao+':'+b.numero+':'+b.decisao+':'+b.observacao);
      if(fin){ ok(new Response(JSON.stringify({ok:false,codigo:'JA_FINALIZADA',mensagem:'ja'}),{status:409})); return; }
      if(b.acao==='decidir'){var it=itens[b.numero-1]; it.decisao=b.decisao; it.observacao=b.observacao;}
      if(b.acao==='aprovar_todos'){itens.forEach(function(i){if(!i.decisao)i.decisao='aprovar';});}
      if(b.acao==='finalizar'){fin=true;}
      ok(resp()); }, d||30); });
  };
})();
"""
falhas = 0
def checar(nome, ok, *det):
    global falhas
    print(nome, 'ok' if ok else 'FALHOU', *det); falhas += not ok
def fin(pg):
    # Desde o aviso dentro da página (itens sem resposta), finalizar pode pedir "Finalizar assim mesmo".
    pg.click('#finalizar')
    if pg.is_visible('#confirmar'): pg.click('#finalizar-mesmo')
def nova(b):
    pg = b.new_page(); pg.add_init_script(INIT); pg.on('dialog', lambda d: d.accept())
    pg.goto('http://127.0.0.1:8768/cliente/?t=' + 'A' * 43); pg.wait_for_selector('#item-1 .bt-aprovar'); return pg
def tentar_digitar(pg, sel, txt):
    pg.click(sel, force=True); pg.keyboard.type(txt)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    # S11: finalizar em voo trava a caixa; o texto digitado não entra nem se perde depois.
    pg = nova(b)
    pg.click('#item-1 .bt-aprovar'); pg.wait_for_selector('#item-1 textarea')
    pg.evaluate('window.__atraso=1500'); fin(pg); pg.wait_for_timeout(200)
    trava = pg.is_disabled('#item-1 textarea'); tentar_digitar(pg, '#item-1 textarea', 'tarde'); tela_voo = pg.input_value('#item-1 textarea')
    pg.wait_for_timeout(2500)
    checar('S11', trava and tela_voo == '' and pg.is_disabled('#item-1 textarea') and pg.evaluate('window.__itens[0].observacao') is None
           and 'Respostas enviadas' in pg.inner_text('#finalizar'),
           'travada:', trava, '| tela em voo:', repr(tela_voo), '| log', pg.evaluate('window.__log'))
    pg.close()
    # S12: aprovar todos em voo trava as caixas; ao voltar, destrava e a observação salva normalmente.
    pg = nova(b)
    pg.click('#item-1 .bt-aprovar'); pg.wait_for_selector('#item-1 textarea')
    pg.evaluate('window.__atraso=1500'); pg.click('.aprovar-todos'); pg.wait_for_timeout(200)
    trava = pg.is_disabled('#item-1 textarea'); tentar_digitar(pg, '#item-1 textarea', 'perdido'); tela_voo = pg.input_value('#item-1 textarea')
    pg.wait_for_timeout(2000)
    livre = [pg.is_enabled('#item-%d textarea' % n) for n in (1, 2, 3)]
    pg.fill('#item-2 textarea', 'depois do aprovar'); pg.click('h2'); pg.wait_for_timeout(500)
    checar('S12', trava and tela_voo == '' and all(livre) and pg.evaluate('window.__itens[1].observacao') == 'depois do aprovar'
           and pg.evaluate('window.__itens.map(function(i){return i.decisao})') == ['aprovar'] * 3,
           'travada:', trava, '| destravadas:', livre, '| log', pg.evaluate('window.__log'))
    pg.close()
    # S13: aprovar todos com erro destrava as caixas e mostra o erro.
    pg = nova(b)
    pg.click('#item-1 .bt-aprovar'); pg.wait_for_selector('#item-1 textarea')
    pg.evaluate('window.__falhar=1'); pg.click('.aprovar-todos'); pg.wait_for_timeout(600)
    checar('S13', pg.is_enabled('#item-1 textarea') and pg.inner_text('#aviso') == 'falhou', '| aviso:', pg.inner_text('#aviso'))
    pg.close()
    # S14: finalizar com a observação falhando: aviso específico fica e a caixa volta editável com o texto.
    pg = nova(b)
    pg.click('#item-1 .bt-aprovar'); pg.wait_for_selector('#item-1 textarea'); pg.fill('#item-1 textarea', 'so na semana que vem')
    pg.evaluate('window.__falhar=2'); fin(pg); pg.wait_for_timeout(1000)
    av = pg.inner_text('#aviso')
    checar('S14', av.startswith('Sua observação do item 1 ainda não foi salva.') and pg.is_enabled('#item-1 textarea')
           and pg.input_value('#item-1 textarea') == 'so na semana que vem' and 'finalizar' not in ' '.join(pg.evaluate('window.__log')),
           '| aviso:', av, '| log', pg.evaluate('window.__log'))
    pg.close()
    # S15: aprovar todos com a observação falhando: aviso específico fica e nada é aprovado.
    pg = nova(b)
    pg.click('#item-1 .bt-recusar'); pg.wait_for_selector('#item-1 textarea'); pg.fill('#item-1 textarea', 'nao quero')
    pg.evaluate('window.__falhar=2'); pg.click('.aprovar-todos'); pg.wait_for_timeout(1000)
    av = pg.inner_text('#aviso')
    checar('S15', av.startswith('Sua observação do item 1 ainda não foi salva.') and pg.is_enabled('#item-1 textarea')
           and pg.evaluate('window.__itens.map(function(i){return i.decisao})') == ['recusar', None, None],
           '| aviso:', av, '| log', pg.evaluate('window.__log'))
    pg.close()
    # S16: decidir em voo NÃO trava as caixas (o texto digitado vira rascunho e é salvo depois).
    pg = nova(b)
    pg.click('#item-1 .bt-aprovar'); pg.wait_for_selector('#item-1 textarea')
    pg.evaluate('window.__atraso=1500'); pg.click('#item-2 .bt-aprovar'); pg.wait_for_timeout(200)
    livre = pg.is_enabled('#item-1 textarea'); pg.type('#item-1 textarea', 'em voo'); pg.wait_for_timeout(3500)
    checar('S16', livre and pg.evaluate('window.__itens[0].observacao') == 'em voo', '| log', pg.evaluate('window.__log'))
    pg.close()
    b.close()
srv.shutdown(); sys.exit(1 if falhas else 0)
