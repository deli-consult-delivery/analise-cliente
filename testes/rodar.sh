#!/usr/bin/env bash
# Roda todos os cenários da página no Chromium com a API simulada (nada sai para a rede; só dados fictícios).
# Requer python3 com playwright e o Chrome em /usr/bin/google-chrome. Uso: bash testes/rodar.sh [pasta-para-capturas]
set -u
cd "$(dirname "$0")/.."
falhas=0
for t in corrida corrida2 trava-obs revisao-s1-s5 revisao-s6 revisao-s7-s10 completar; do
  echo "=== $t"
  if [ "$t" = completar ] && [ -n "${1:-}" ]; then python3 "testes/$t.py" . "$1" || falhas=$((falhas + 1))
  else python3 "testes/$t.py" . || falhas=$((falhas + 1)); fi
done
echo "scripts com falha: $falhas"
exit $((falhas > 0))
