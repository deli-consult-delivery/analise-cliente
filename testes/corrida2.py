import threading, http.server, functools, sys, json
from playwright.sync_api import sync_playwright
RAIZ = sys.argv[1]
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8766), functools.partial(http.server.SimpleHTTPRequestHandler, directory=RAIZ))
threading.Thread(target=srv.serve_forever, daemon=True).start()
INIT = r"""
(function(){
  var itens=[1,2,3].map(function(n){return {numero:n,area:'Cardápio',titulo:'Item '+n,hoje:'x',proposta:'y',decisao:null,observacao:null};});
  window.__itens=itens; window.__atraso=0; window.__log=[];
  function resp(){return new Response(JSON.stringify({ok:true,analise:{titulo:'T',data:'2026-12-07',finalizada:false,conteudo:{},itens:JSON.parse(JSON.stringify(itens))}}),{status:200,headers:{'content-type':'application/json'}});}
  window.fetch=function(url,op){
    if(!op||op.method!=='POST') return Promise.resolve(resp());
    var b=JSON.parse(op.body); var d=window.__atraso; window.__atraso=0;
    // O pedido "chega" ao servidor depois do atraso: um pedido lento pode chegar depois de um rápido enviado em seguida.
    return new Promise(function(ok){ setTimeout(function(){
      window.__log.push(b.acao+':'+b.numero+':'+b.decisao);
      if(b.acao==='decidir'){var it=itens[b.numero-1]; it.decisao=b.decisao; it.observacao=b.observacao;}
      if(b.acao==='aprovar_todos'){itens.forEach(function(i){if(!i.decisao)i.decisao='aprovar';});}
      ok(resp()); }, d||30); });
  };
})();
"""
falhas = 0
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    pg = b.new_page(); pg.add_init_script(INIT)
    pg.goto('http://127.0.0.1:8766/cliente/?t=' + 'A' * 43); pg.wait_for_selector('#item-1 .bt-aprovar')
    pg.click('#item-1 .bt-aprovar'); pg.wait_for_selector('#item-1 textarea'); pg.fill('#item-1 textarea', 'quero ver antes')
    pg.evaluate('window.__atraso=800'); pg.click('#item-1 .bt-recusar'); pg.wait_for_timeout(2000)
    it = pg.evaluate('window.__itens[0]'); tela = pg.inner_text('#item-1 .bt-recusar')
    ok = it['decisao'] == 'recusar' and 'Recusado' in tela; print('A', 'ok' if ok else 'FALHOU', it['decisao'], tela); falhas += not ok
    pg.click('#item-2 .bt-aprovar'); pg.wait_for_selector('#item-2 textarea')
    pg.type('#item-2 textarea', 'obs'); pg.evaluate('window.__atraso=1500'); pg.wait_for_timeout(1300)
    pg.click('#item-2 .bt-recusar'); pg.wait_for_timeout(2500)
    it = pg.evaluate('window.__itens[1]'); tela = pg.inner_text('#item-2 .bt-recusar')
    ok = it['decisao'] == 'recusar' and 'Recusado' in tela; print('B', 'ok' if ok else 'FALHOU', it['decisao'], tela); falhas += not ok
    print(pg.evaluate('window.__log'))
    b.close()
srv.shutdown(); sys.exit(1 if falhas else 0)
