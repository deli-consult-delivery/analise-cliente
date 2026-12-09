# analise-cliente

Página da análise com aprovação do cliente da Consult Delivery (CON-603), publicada pelo GitHub Pages em https://analiseinicial.consultdelivery.com.br.

- `index.html`: raiz neutra.
- `cliente/`: a página. Ela só mostra conteúdo com o token do link (`?t=`), conferido pela Edge Function `analise-cliente` do Consult OS. Cada análise tem o próprio link; a mesma página serve todos os clientes.

Este repositório é público. Nunca coloque aqui análise, número ou nome de cliente: a análise fica no banco e só chega à página pelo token.

Origem: pasta `cliente/` do repositório privado `analises` (commit 36cf6af), copiada sem o histórico.

## Testes
`bash testes/rodar.sh` roda os cenários no Chromium com a API simulada dentro da página (nada vai para a rede; só dados fictícios). Os scripts `corrida*`, `trava-obs` e `revisao-*` são os cenários antigos (S1 a S16). `completar.py` cobre o aviso antes de finalizar com itens sem resposta e o completar depois de finalizada (C1 a C13). Os scripts `revisao-*` só imprimem o resultado: confira a saída.
