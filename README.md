# AranduLang — Distributed Intelligence

<p align="center">
  <img src="assets/arandulang-logo.webp" alt="AranduLang — Distributed Intelligence" width="400">
</p>

Versão experimental 0.1.0 | Projeto de Extensão Integrador — Computação Distribuída | 2027

Uma DSL declarativa implementada em Python, com interpretador, biblioteca de mineração de dados e grafos, escalonador de tarefas e trabalhadores HTTP independentes. Não exige instalação de bibliotecas externas. Nome e identidade provisórios, sem pesquisa de marca concluída.

## Começar (Windows, Linux, macOS)

Instale Python 3.10 ou superior. Clone este repositório, abra a pasta AranduLang no VS Code e execute no terminal:

```bash
python -m arandu demo
python -m unittest discover -s tests -v
```

No Windows, se `python` não funcionar, use `py -3`. A demonstração abre dois processos nas portas 8761 e 8762 em loopback e os encerra automaticamente. A zona cloud é simulada; não utiliza serviço de nuvem real. `audit.jsonl` guarda decisões de distribuição e estados (sem os valores dos conjuntos de dados). As execuções sucessivas acrescentam eventos ao mesmo arquivo.

Resultado esperado:

```text
connections = {"Biblioteca": 2, "Centro": 1, "Escola": 2, "ONG": 2, "Posto": 1}
communities = [["Biblioteca", "Escola", "ONG"], ["Centro", "Posto"]]
average = 9
distribution = {"A": 2, "B": 1}
```

## Linguagem

```text
node campus local http://127.0.0.1:8761
node cloud_demo cloud http://127.0.0.1:8762
policy public local,cloud
policy restricted local
data scores restricted "scores.json"
parallel
    task average = mean scores score
    task distribution = frequency scores category
end
show average
show distribution
```

Gramática informal: `node N ZONE URL`, `policy LABEL ZONES`, `data N LABEL PATH`, `task N = OP DATA [FIELD]`, `parallel` / `end`, `show N`. Comentários começam com `#`. Strings com espaços podem usar aspas. Os caminhos são relativos ao arquivo `.aru`. As operações são fixas: `mean`, `frequency`, `degree`, `components`. Para grafos, use listas JSON de arestas não direcionadas, sem laços; arestas repetidas são deduplicadas e nós isolados não são representados. `components` encontra componentes conexos, não comunidades por modularidade. `frequency` converte categorias em strings. Não há funções personalizadas, variáveis gerais ou treinamento de IA nesta versão.

## Execução manual

Defina a mesma variável de ambiente `ARANDU_TOKEN` (segredo com pelo menos 16 caracteres) em cada terminal. Use dados sintéticos. Em dois terminais, inicie:

```bash
python -m arandu worker --port 8761 --zone local
python -m arandu worker --port 8762 --zone cloud
```

No terceiro terminal:

```bash
python -m arandu run examples/demo.aru
```

O motor envia tarefas a nós permitidos, distribui tarefas independentes em round-robin e tenta outro nó permitido se houver falha. Não tenta migrar dados restritos para cloud. A execução paralela é entre tarefas e processos; ainda não há particionamento de um único grafo entre máquinas. No protótipo, nós locais só aceitam endereços loopback. Não exponha a aplicação na internet. A autenticação por token não substitui TLS, identidade verificável de nós, controle de acesso e avaliação de segurança. As classificações dos dados e dos nós são declaradas pelo operador, não verificadas de maneira independente. A política de colocação não garante LGPD nem impede inferências a partir da saída. Nunca use dados pessoais reais nesta fase.

## Docker (opcional)

```bash
docker build -t arandulang:0.1 .
docker run --rm arandulang:0.1
```

Dockerfile incluído; build não validado neste ambiente. Para desenvolvimento, use a execução direta acima.

## Estrutura

- `arandu/engine.py`: parser, operações, escalonador e auditoria.
- `arandu/__main__.py`: CLI, trabalhador HTTP e demo.
- `examples/`: programa .aru e dados sintéticos.
- `tests/`: testes automatizados.
- `docs/PROJETO.md`: roteiro acadêmico e plano de pesquisa.

## Próximas versões

Gramática formal, AST, tipos, análise estática de fluxo de informação, tarefas particionadas, agendamento por recursos e custo, TLS/mTLS, implantação em máquinas distintas, observabilidade, comparação com Ray e Dask e integração com modelos de IA.
