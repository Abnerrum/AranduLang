# Arandu Studio e núcleo da linguagem — v0.4.0

Execute na raiz do repositório: `python -m arandu serve`. Acesse http://127.0.0.1:8080 no navegador. Use `--port 8081` se necessário. A interface envia somente código ao servidor local, que usa o interpretador real. Não há dependências externas.

## API local

GET /health informa status e versão. POST /api/run recebe JSON com code e cabeçalhos Content-Type: application/json e X-Arandu-Studio: 1. Retorna ok e output (lista de strings), ou ok=false e error para erros de execução. O editor só suporta o modo exec nesta etapa.

## Núcleo próprio

syntax.py tokeniza expressões e produz AST de tuplas via parser de precedência. language.py analisa blocos e executa a AST, sem ast.parse, eval ou exec do Python. A implementação continua em Python. parallel.py usa a mesma representação para chamar funções distribuídas. Os modos de programa local e distribuído ainda são separados.

Precedência (da menor à maior): or; and; not; comparações encadeadas; + e -; *, /, // e %; + e - unários; literais, nomes, chamadas e parênteses. Strings usam aspas duplas e escapes JSON; números usam dígitos decimais, frações com dígitos antes e depois do ponto e notação científica. Não se promete compatibilidade com todos os literais aceitos pelo parser Python antigo.

## Segurança e limitações

Somente loopback, servidor HTTP de uma requisição por vez, limites de corpo, código, saída, passos e profundidade; verificação de Host/Origin e cabeçalho de requisição. Não é sandbox auditada, não tem autenticação de usuários nem TLS. Não exponha à internet ou execute código de terceiros. IA, compilador para bytecode, máquina virtual e nuvem real não foram implementados nesta versão.

## Testes

`python -m unittest discover -s tests -v`: 35 testes passaram localmente, incluindo HTTP, análise léxica, árvore sintática, limites, compatibilidade e failover. `python -m arandu parallel-demo` continua retornando os resultados esperados.
