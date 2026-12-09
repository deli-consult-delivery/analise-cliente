import threading, http.server, functools, sys, json
from playwright.sync_api import sync_playwright
RAIZ = sys.argv[1]
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8767), functools.partial(Q, directory=RAIZ))
threading.Thread(target=srv.serve_forever, daemon=True).start()
INIT = r"""
(function(){
  var itens=[1,2,3].map(function(n){return {numero:n,area:'Cardápio',titulo:'Item '+n,hoje:'x',proposta:'y',decisao:null,observacao:null};});
  var fin=false;
  window.__itens=itens; window.__atraso=0; window.__falhar=0; window.__log=[];
  function resp(){return new Response(JSON.stringify({ok:true,analise:{titulo:'T',data:'2026-12-07',finalizada:fin,conteudo:{},itens:JSON.parse(JSON.stringify(itens))}}),{status:200,headers:{'content-type':'application/json'}});}
  window.fetch=function(url,op){
    if(!op||op.method!=='POST') return Promise.resolve(resp());
    var b=JSON.parse(op.body); var d=window.__atraso; window.__atraso=0; var f=window.__falhar; window.__falhar=0;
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
def fin(pg):
    # Desde o aviso dentro da página (itens sem resposta), finalizar pode pedir "Finalizar assim mesmo".
    pg.click('#finalizar')
    if pg.is_visible('#confirmar'): pg.click('#finalizar-mesmo')
def nova(b):
    pg=b.new_page(); pg.add_init_script(INIT); pg.on('dialog', lambda d: d.accept())
    pg.goto('http://127.0.0.1:8767/cliente/?t='+'A'*43); pg.wait_for_selector('#item-1 .bt-aprovar'); return pg
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    pg=nova(b)
    pg.click('#item-1 .bt-aprovar'); pg.wait_for_selector('#item-1 textarea'); pg.fill('#item-1 textarea','so na semana que vem')
    pg.evaluate('window.__falhar=1'); fin(pg); pg.wait_for_timeout(1500)
    print('S6 servidor:', pg.evaluate('window.__itens[0].observacao'), '| tela:', pg.input_value('#item-1 textarea'), '| aviso:', pg.inner_text('#aviso'), '| log', pg.evaluate('window.__log'))
    b.close()
srv.shutdown()
