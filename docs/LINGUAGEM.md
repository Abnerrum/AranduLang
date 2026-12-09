# AranduLang — Referência experimental (atualizada na v0.4)

## Execução local

`python -m arandu exec examples/hello.aru`

A sintaxe local possui blocos delimitados por `end`. A indentação serve apenas para legibilidade. Cada comando ocupa uma linha. Comentários de linha inteira começam com #.

## Gramática de comandos (EBNF simplificada)

```ebnf
program    = { statement | function } ;
function   = "fn" identifier "(" [ parameters ] ")" newline
             { statement } "end" newline ;
parameters = identifier { "," identifier } ;
statement  = assignment | print | return | condition | loop ;
assignment = ( "let" | "set" ) identifier "=" expression newline ;
print      = "print" expression newline ;
return     = "return" expression newline ;
condition  = "if" expression newline { statement }
             [ "else" newline { statement } ] "end" newline ;
loop       = "while" expression newline { statement } "end" newline ;
```

Funções são declaradas no nível superior, com parâmetros únicos; return só é aceito dentro de função. Expressões usam o lexer e parser próprios desde a v0.4: números, strings entre aspas duplas com escapes JSON, booleanos e null, referências, + - * / // %, comparações, and/or/not e chamadas a funções declaradas. A AST é representada por tuplas; não usamos ast.parse do Python. Não há importações, atributos, listas ou mapas no modo local. Os identificadores declarados são ASCII, começam com letra e não podem ser palavras reservadas da AranduLang. Consulte STUDIO.md para detalhes e limitações.

let cria variável; set altera variável existente. Escopo de função contém parâmetros e suas variáveis locais; não lê variáveis globais. Blocos if/while não criam um escopo novo. A condição usa valor de verdade; and/or retornam booleanos. Uma função sem return retorna null (None na representação Python). A saída usa a representação de valores do Python. Há limites de passos, profundidade de chamada, tamanho de expressão e valores. Não são garantias de sandbox para código não confiável.

## Compatibilidade distribuída

`python -m arandu demo` e `python -m arandu run examples/demo.aru` continuam disponíveis. O modo local exec e o modo distribuído run ainda têm gramáticas e contextos separados. A ligação entre funções da linguagem e tarefas distribuídas será uma etapa posterior.

## Próximas etapas

Tipos, unificação das gramáticas, particionamento, compilador e bibliotecas de IA.
