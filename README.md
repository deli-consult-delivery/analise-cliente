# analise-cliente

Página da análise com aprovação do cliente da Consult Delivery (CON-603), publicada pelo GitHub Pages em https://analiseinicial.consultdelivery.com.br.

- `index.html`: raiz neutra.
- `cliente/`: a página. Ela só mostra conteúdo com o token do link (`?t=`), conferido pela Edge Function `analise-cliente` do Consult OS. Cada análise tem o próprio link; a mesma página serve todos os clientes.

Este repositório é público. Nunca coloque aqui análise, número ou nome de cliente: a análise fica no banco e só chega à página pelo token.

Origem: pasta `cliente/` do repositório privado `analises` (commit 36cf6af), copiada sem o histórico.
