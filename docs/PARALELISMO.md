# AranduLang 0.3 — Funções distribuídas

Execute `python -m arandu parallel-demo`. A demonstração inicia dois processos HTTP em loopback e os encerra. O exemplo está em examples/parallel.aru.

## Sintaxe
Primeiro declare os nós e políticas, depois funções fn (sem comandos no nível superior), depois um ou mais comandos map e, finalmente, show. Cada map recebe uma lista JSON literal de 1 a 1000 escalares, uma função de exatamente um parâmetro e um rótulo public ou restricted.

```text
map resultado = square public [1, 2, 3]
show resultado
```

O coordenador envia uma tarefa por elemento, com o código das funções e o valor individual. Até 16 solicitações concorrentes por map; resultados na ordem original da entrada. Os maps são executados em sequência. A distribuição usa round-robin entre nós permitidos e retry em outro nó permitido. Não há garantia de exatamente uma execução; funções devem ser puras. Print dentro de qualquer função distribuída é rejeitado, assim como acesso arbitrário a módulos e ao host. Cada execução tem limite de 10.000 passos; há limites de profundidade e tamanho de valores. Não é uma sandbox para código não confiável.

## Execução manual
Inicie workers como no README e use o mesmo ARANDU_TOKEN: `python -m arandu map examples/parallel.aru`.

## Políticas e limites
Os valores restricted são encaminhados somente para nós rotulados local; o worker cloud também rejeita esse rótulo. A classificação depende do operador. O código de todas as funções é enviado com cada tarefa, portanto não inclua segredos nem dados restritos no próprio código. Saídas e auditoria ficam no coordenador; não há rastreamento de rótulos de ponta a ponta. Use somente dados sintéticos em máquinas confiáveis. HTTP e token não são segurança de produção. A nuvem continua simulada no demo. Não exponha workers à internet.

Os modos exec e run continuam disponíveis. O novo modo map integra funções da linguagem com o runtime distribuído, mas os três modos ainda têm gramáticas distintas. Não há particionamento de grafo, treinamento de IA, balanceamento por recursos ou comprovação de speedup. Compare desempenho com execução local em experimentos futuros.

## Validação
27 testes locais passaram, incluindo dois processos, distribuição por zonas, preservação da ordem de entrada, recuperação após desligamento do nó cloud e falha explícita quando os nós ficam indisponíveis.
