import json, threading, http.server, functools, time, sys
from playwright.sync_api import sync_playwright
RAIZ = sys.argv[1]
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8765), functools.partial(http.server.SimpleHTTPRequestHandler, directory=RAIZ))
threading.Thread(target=srv.serve_forever, daemon=True).start()
API = 'https://czyanilrverorwenikqw.supabase.co/functions/v1/analise-cliente'
itens = [{'numero': n, 'area': 'Cardápio', 'titulo': f'Item {n}', 'hoje': 'x', 'proposta': 'y', 'decisao': None, 'observacao': None} for n in (1, 2, 3)]
log = []
def analise(): return {'titulo': 'Teste', 'data': '2026-12-07', 'finalizada': False, 'conteudo': {}, 'itens': itens}
atraso = {'proximo': 0}
def rota(route):
    req = route.request
    if req.method == 'OPTIONS': return route.fulfill(status=204, headers={'access-control-allow-origin': '*', 'access-control-allow-headers': '*'})
    if req.method == 'POST':
        b = json.loads(req.post_data)
        log.append((b['acao'], b.get('numero'), b.get('decisao'), b.get('observacao')))
        if b['acao'] == 'decidir':
            it = itens[b['numero'] - 1]; it['decisao'] = b['decisao']; it['observacao'] = b['observacao']
        elif b['acao'] == 'aprovar_todos':
            for it in itens:
                if it['decisao'] is None: it['decisao'] = 'aprovar'
        d = atraso['proximo']; atraso['proximo'] = 0
        if d: time.sleep(d)
    route.fulfill(status=200, headers={'access-control-allow-origin': '*', 'content-type': 'application/json'}, body=json.dumps({'ok': True, 'analise': analise()}))
falhas = 0
with sync_playwright() as p:
    b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    pg = b.new_page(); pg.route(API + '*', rota); pg.route(API, rota)
    pg.goto('http://127.0.0.1:8765/cliente/?t=' + 'A' * 43)
    pg.wait_for_selector('#item-1 .bt-aprovar')
    # Cenário A: aprova, escreve, clica Recusar (blur salva com a decisão antiga, depois vem o clique). Primeira resposta lenta.
    pg.click('#item-1 .bt-aprovar'); pg.wait_for_selector('#item-1 textarea')
    pg.fill('#item-1 textarea', 'quero ver antes')
    atraso['proximo'] = 0.8
    pg.click('#item-1 .bt-recusar'); pg.wait_for_timeout(2500)
    ok = itens[0]['decisao'] == 'recusar' and 'Recusado' in pg.inner_text('#item-1 .bt-recusar')
    print('A', 'ok' if ok else 'FALHOU', itens[0]); falhas += not ok
    # Cenário B: debounce dispara o salvamento (lento) e o cliente clica Recusar durante o voo.
    pg.click('#item-2 .bt-aprovar'); pg.wait_for_selector('#item-2 textarea')
    atraso['proximo'] = 1.0
    pg.type('#item-2 textarea', 'obs'); pg.wait_for_timeout(1400)
    pg.click('#item-2 .bt-recusar'); pg.wait_for_timeout(2500)
    ok = itens[1]['decisao'] == 'recusar' and 'Recusado' in pg.inner_text('#item-2 .bt-recusar')
    print('B', 'ok' if ok else 'FALHOU', itens[1]); falhas += not ok
    # Aprovar os demais mantém a recusa.
    txt = pg.inner_text('button.aprovar-todos'); print('botão:', txt); falhas += txt != 'Aprovar os demais'
    pg.click('button.aprovar-todos'); pg.wait_for_timeout(800)
    ok = [i['decisao'] for i in itens] == ['recusar', 'recusar', 'aprovar']; print('C', 'ok' if ok else 'FALHOU'); falhas += not ok
    print('pedidos:', log)
    b.close()
srv.shutdown(); sys.exit(1 if falhas else 0)
