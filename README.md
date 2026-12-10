# AranduLang — Distributed Intelligence

<p align="center">
  <img src="assets/arandulang-logo.webp" alt="AranduLang — Distributed Intelligence" width="400">
</p>

Versão experimental 1.0.0-rc.2 | Projeto de Extensão Integrador — Computação Distribuída | 2027

Uma DSL declarativa implementada em Python, com interpretador, biblioteca de mineração de dados e grafos, escalonador de tarefas e trabalhadores HTTP independentes. Não exige instalação de bibliotecas externas. Nome e identidade provisórios, sem pesquisa de marca concluída.

## Arandu 1.0.0-rc.2 — transporte seguro, retry e benchmark

A RC1 passou no [CI completo](https://github.com/Abnerrum/AranduLang/actions/runs/48554255844), incluindo dois containers Docker em rede privada. A RC2 adiciona TLS 1.3 mútuo (OpenSSL), com validação de CA, certificado de cliente e identidade DNS/IP do servidor. O token de aplicação continua obrigatório. TCP sem TLS permanece disponível apenas para compatibilidade em laboratório isolado.

### Build nativo Linux

```bash
sudo apt-get install g++ libboost-json1.83-dev libssl-dev
g++ -std=c++17 -O2 -pthread -Wall -Wextra native/main.cpp -o arandu-native -lssl -lcrypto
./arandu-native --version
```

### Comunicação criptografada

Provisionar uma CA privada e certificados individuais de servidor/cliente, com SAN correspondente ao endpoint e EKU correto (serverAuth ou clientAuth). Não compartilhar chaves privadas nem incluir certificados de produção no Git. Em cada máquina, configurar as variáveis:

```bash
export ARANDU_CLUSTER_TLS=1
export ARANDU_TLS_CA=/path/to/ca.pem
export ARANDU_TLS_CERT=/path/to/own-cert.pem
export ARANDU_TLS_KEY=/path/to/own-key.pem
```

Configurar também ARANDU_CLUSTER_TOKEN com o mesmo segredo forte no coordenador e nos workers, por mecanismo seguro. Executar serve-node no endereço privado de cada worker; no coordenador, executar cluster com os endpoints DNS/IP e portas correspondentes. Não exponha workers na internet. A autorização ainda é baseada na confiança da CA e no token compartilhado, sem ACL individual ou revogação automatizada. Os testes geram uma CA temporária, não credenciais de produção.

### Recuperação de partições

```bash
./arandu-native cluster-retry examples/cluster.json node-a:8761 node-b:8761
```

O coordenador tenta outro endpoint quando uma partição falha. A resposta inclui endpoint e número de tentativas de cada partição. Nenhum resultado local é fabricado; se todos os nós falham, a tarefa falha. O comando cluster convencional continua estrito. O retry destina-se às operações puras de matrizes; não é garantia de execução exatamente uma vez nem tolerância a falha do coordenador.

### Benchmark

```bash
python native/benchmark.py ./arandu-native --size 128 --repeats 7
```

Compara 1, 2 e 4 threads, em ordem alternada determinística, e confere os resultados com uma multiplicação de referência. Mede tempo total de processo, incluindo leitura/JSON; a saída JSON registra plataforma, medianas, extremos e speedup observado. O CI disponibiliza o relatório como artefato, sem prometer aceleração.

A RC2 ainda requer CI completo e validação multi-host com certificados reais. A hospedagem pública segue na versão 0.9.0 validada. A versão 1.0 estável continua pendente.

## Arandu 1.0.0-rc.1 — candidato experimental a lançamento

A versão 0.9.0-dev passou no [CI](https://github.com/Abnerrum/AranduLang/actions/runs/48551585706) e permanece no [Cloud Lab público](https://arandulang.onrender.com). A RC é mantida em uma branch separada para não interromper a hospedagem. Não é uma versão estável.

### Treinamento neural nativo

```bash
g++ -std=c++17 -O2 -pthread -Wall -Wextra native/main.cpp -o arandu-native -lssl -lcrypto
./arandu-native ai examples/xor.json
```

MLP binária de uma camada oculta, sigmoide e backpropagation em lote, com entropia cruzada, inicialização determinística e limites de custo. A saída contém pesos, biases, perda inicial/final, acurácia de treinamento e previsões. A operação predict_mlp recebe o objeto model e uma matriz x. XOR é uma demonstração de aprendizado no conjunto de treinamento, não uma avaliação de generalização.

### Pacotes offline

```bash
./arandu-native pkg install registry ./installed hello 1.0.0
./arandu-native pkg list ./installed
./arandu-native pkg run ./installed hello 1.0.0
./arandu-native pkg remove ./installed hello 1.0.0
```

Registry local confiável: NAME/VERSION/manifest.json e main.aru. O campo dependencies é um objeto de nomes para versões exatas. O instalador resolve dependências e rejeita ciclos antes de gravar, compila os entrypoints e bloqueia remoção de dependências em uso. Não oferece importação de módulos, registry remoto, assinatura de artefatos, faixas SemVer ou concorrência/crash-recovery de instalação. Use diretórios privados sob controle do operador; não instale ou execute pacotes desconhecidos.

### Servidor e cluster nativos

Em Linux/POSIX, o binário fornece um servidor TCP com JSON delimitado por newline, autenticação por token de ambiente, limites de mensagens e prazos de leitura/escrita. O coordenador particiona as linhas de uma matriz entre 2–4 endpoints, solicita resultados em paralelo e recompõe a saída em ordem. A resposta inclui a identificação declarada e a quantidade de linhas de cada nó. A falha de um nó encerra a tarefa, sem fingir um resultado local.

```bash
export ARANDU_CLUSTER_TOKEN="$(openssl rand -hex 32)"
docker compose -f compose.cluster.yml build node-a
docker compose -f compose.cluster.yml up -d --no-build node-a node-b
docker compose -f compose.cluster.yml run --rm coordinator
docker compose -f compose.cluster.yml down
```

A rede Docker é interna e não publica portas. Este protocolo NÃO usa TLS nem identidade criptográfica individual dos nós. Não exponha os workers à internet, use somente dados sintéticos e rede privada confiável; para máquinas distintas, é necessária rede privada autenticada (por exemplo VPN) e configuração por operador. O Compose configura dois nós em containers em um host; não comprova implantação multi-host em nuvem. O serviço público continua limitado às demonstrações fixas. Não há recuperação distribuída, agendamento dinâmico, tolerância a falhas, benchmark ou integração dos novos tipos à sintaxe .aru.

### Critérios para 1.0 estável

CI completo verde, teste de implantação multi-host com transporte autenticado e criptografado, validação Windows/macOS ou delimitação formal de plataformas, documentação de compatibilidade, segurança e benchmarks reprodutíveis. Esta RC não satisfaz todos os critérios; a versão estável ainda não foi lançada.

## Arandu 0.9.0-dev — AI, HPC, Cloud Lab e manifesto de pacote

O núcleo C++17 local 0.8.0 passou no [GitHub Actions](https://github.com/Abnerrum/AranduLang/actions/runs/48549831486). A nova atualização acrescenta kernels numéricos com entradas JSON, multiplicação de matrizes com 1–4 threads, regressão linear por mínimos quadrados, estatísticas, produto escalar e ativação sigmoide de um neurônio (inferência, não treinamento de redes neurais).

```bash
g++ -std=c++17 -O2 -pthread native/main.cpp -o arandu-native -lssl -lcrypto
./arandu-native ai examples/math.json
./arandu-native ai examples/regression.json
./arandu-native worker < examples/regression.json
./arandu-native package packages/arandu-math.json
```

O worker nativo recebe uma requisição JSON por stdin, sem transporte HTTP próprio. O comando package valida nome/versão de um manifesto local, não instala ou resolve dependências. AI é uma interface JSON/CLI, ainda não integrada às expressões .aru. A biblioteca tem limites de tamanho; não há benchmark de aceleração ou treinamento de redes.

### Cloud Lab

O Dockerfile.web compila o executável nativo e fornece um gateway WSGI/Gunicorn em Python, com interface responsiva e quatro exemplos predefinidos executados pelo binário C++ no servidor. Não oferece execução arbitrária remota. A hospedagem de um gateway não constitui um cluster distribuído. O servidor original e o Studio local permanecem disponíveis separadamente.

```bash
docker build -f Dockerfile.web -t arandu-cloud-lab .
docker run --rm -p 10000:10000 arandu-cloud-lab
```

O laboratório abre em http://localhost:10000. CI inclui testes AI e gateway; a confirmação da versão 0.9.0 permanece pendente. Próximas etapas: integração de tipos vetoriais na sintaxe, treinamento, instalação segura de pacotes, transporte autenticado entre workers, cluster real, benchmarks e portabilidade.

## Arandu Native 0.8.0-dev — compilador nativo (em validação)

O executável C++17 passa a incluir lexer, parser de expressões e blocos, emissor de bytecode e VM. O fluxo local não necessita de Python instalado. No Ubuntu 24.04, instale GCC e Boost.JSON conforme a seção anterior:

```bash
g++ -std=c++17 -O2 -Wall -Wextra native/main.cpp -o arandu-native -lssl -lcrypto
./arandu-native --version
./arandu-native run examples/hello.aru
./arandu-native compile examples/hello.aru -o hello.arbc
./arandu-native vm hello.arbc
sh native/compiler_smoke.sh ./arandu-native
```

O compilador gera o mesmo formato de bytecode v1 da implementação Python. A cobertura é o subconjunto local: variáveis, funções, recursão, condições, laços, operadores aritméticos, booleanos e comparações. Não há compilação de task/map/node/data, IA, servidor ou Studio nativos. Inteiros limitados a 64 bits, limites de tamanho em bytes e diferenças numéricas/formatação permanecem. O código-fonte não pode ser sobrescrito pelo comando compile. O runtime não constitui uma sandbox auditada.

A versão 0.7.1-dev passou no [GitHub Actions](https://github.com/Abnerrum/AranduLang/actions/runs/48547427528). A nova versão inclui sete verificações adicionais em shell (sem Python) e testes de interoperabilidade entre compilador C++ e VM Python. A execução desses novos testes deve ser confirmada antes da integração à main.

## Arandu Native — 0.7.1-dev

Runtime C++17 para executar o bytecode v1 sem Python instalado. Escolhemos C++ em vez de Rust nesta etapa para permitir compilação e testes locais com GCC e Boost.JSON. No Ubuntu 24.04:

```bash
sudo apt install g++ libboost-json1.83-dev
g++ -std=c++17 -O2 -Wall -Wextra native/main.cpp -o arandu-native -lssl -lcrypto
python -m arandu compile examples/hello.aru -o hello.arbc
./arandu-native hello.arbc
```

O terceiro comando usa Python apenas para gerar o bytecode. O executável nativo roda o arquivo compilado independentemente do Python. Em Linux x86-64, GCC compilou sem avisos e oito casos de bytecode passaram localmente; a integração com o compilador existente ainda deve passar pelo CI. Os testes de fumaça usam Python como gerador de fixtures, não como runtime.

Limitações: inteiros de 64 bits (não os inteiros arbitrários da VM Python), possíveis diferenças de arredondamento e formatação de ponto flutuante, strings limitadas por bytes, apenas bytecode local; sem workers nativos, compilador nativo, IA ou nuvem real. Não execute código não confiável: os limites não constituem uma sandbox auditada. Windows/macOS ainda não validados.

## Versão 0.7.0-dev — compilador e máquina virtual (em validação)

A linguagem possui agora um compilador experimental para bytecode de pilha, com formato JSON versionado `.arbc`, e uma VM que executa o bytecode sem analisar o código-fonte.

```bash
python -m arandu compile examples/hello.aru -o hello.arbc
python -m arandu vm hello.arbc
python -m unittest discover -s tests -v
```

A compilação aceita o subconjunto local (variáveis, funções, aritmética, condições, laços e comparações); os modos distribuídos continuam no runtime unificado. Não há geração de código de máquina. A VM ainda é implementada em Python, não uma sandbox de segurança. Use somente código e bytecode confiáveis. O limite de instruções da VM não equivale exatamente ao limite de passos do interpretador. A versão está em revisão na branch experimental.

Oito testes adicionais cobrem equivalência com o interpretador, recursão, curto-circuito, aritmética, arquivo compilado, limites e bytecode inválido. O GitHub Actions está configurado para executar a suíte em Python 3.10 e 3.12. Resultados devem ser conferidos na aba Actions.

Próximos marcos: integração do bytecode com workers, runtime nativo (Rust ou C), biblioteca de IA, autenticação entre nós e implantação distribuída real com benchmarks.

## Versão 0.5.0-dev — Runtime unificado (em validação)

O comando `python -m arandu run arquivo.aru` aceita código local, tarefas distribuídas e funções map no mesmo programa. Os comandos legados exec e map continuam disponíveis. O exemplo [unified.aru](examples/unified.aru) usa funções e variáveis locais, executa mapas com políticas public/restricted e imprime resultados na ordem do programa.

```bash
python -m arandu run examples/hello.aru
python -m unittest discover -s tests -v
```

Para o exemplo misto, inicie os dois workers e defina ARANDU_TOKEN conforme a seção Execução manual. Então execute:

```bash
python -m arandu run examples/unified.aru
```

Declarações node/policy/data e fn são coletadas antes da execução. Tarefas, blocos parallel, map, show e instruções locais de nível superior executam na ordem escrita. Resultados distribuídos são exibidos por show, mas não podem ser utilizados diretamente em expressões locais ou reenviados via map; listas map continuam sendo literais JSON. Se houver map, todas as funções declaradas devem ser compatíveis com as regras de funções distribuídas (sem print). O Studio permanece local. Não há isolamento auditado nem nuvem real. Seis novos testes foram adicionados, ainda sem confirmação de execução nesta branch. A implementação continua em Python.

## Novidades da versão 0.4.0 — Núcleo próprio e Arandu Studio

- Lexer de expressões, parser de precedência e AST próprios, sem dependência de ast.parse do Python.
- Interpretador local e funções distribuídas usando a mesma representação de expressões.
- Arandu Studio: editor web local e terminal de resultados com execução real.
- Servidor HTTP local com API de execução e verificações de requisição.
- 35 testes aprovados localmente, incluindo API HTTP e compatibilidade com as versões anteriores.

```bash
python -m arandu serve
```

Abra http://127.0.0.1:8080 após iniciar o servidor. Para outra porta, utilize `python -m arandu serve --port 8081`.

![Núcleo e Studio v0.4](assets/architecture/08-studio.svg)

Veja [a documentação do servidor e do núcleo](docs/STUDIO.md). O editor executa o modo local; os modos distribuídos continuam disponíveis na CLI. O servidor não é seguro para exposição pública. A implementação ainda é em Python; compilador, VM, treinamento de IA e implantação cloud real são etapas futuras.

## Novidades da versão 0.3.0 — Funções distribuídas

Agora é possível executar funções da própria AranduLang em workers HTTP independentes, com o comando map.

```text
node campus local http://127.0.0.1:8761
node cloud_demo cloud http://127.0.0.1:8762
policy public local,cloud
policy restricted local

fn square(x)
    return x * x
end
map squares = square public [1, 2, 3, 4, 5, 6]
map private_squares = square restricted [7, 8]
show squares
show private_squares
```

```bash
python -m arandu parallel-demo
python -m unittest discover -s tests -v
```

Resultado local observado: squares = [1, 4, 9, 16, 25, 36]; private_squares = [49, 64]. Os 27 testes passaram, inclusive a recuperação após falha de um worker e o roteamento dos valores restritos somente ao nó local.

![Arquitetura map 0.3](assets/architecture/07-funcoes-paralelas.svg)

Veja a [documentação do processamento paralelo](docs/PARALELISMO.md). O modo map suporta funções de um parâmetro e listas de escalares JSON. A nuvem continua simulada; não há medição de aceleração nem integração de IA nesta versão.

## Novidades da versão 0.2.0

A linguagem agora possui um modo de execução local com variáveis, funções, operações matemáticas, condições e laços de repetição. Na v0.2 o interpretador usava um subconjunto da AST do Python; desde a v0.4 utiliza um lexer e parser próprios.

```text
fn square(x)
    return x * x
end

let total = 0
let i = 1
while i <= 5
    set total = total + square(i)
    set i = i + 1
end

if total == 55
    print "AranduLang: OK"
else
    print "Erro"
end
print total
```

```bash
python -m arandu --version
python -m arandu exec examples/hello.aru
python -m arandu demo
python -m unittest discover -s tests -v
```

Resultado da demonstração local: AranduLang: OK, seguido de 55. Os 19 testes locais abrangem a DSL distribuída anterior e as novas estruturas da linguagem. Consulte a [gramática e referência experimental](docs/LINGUAGEM.md).

O modo exec ainda é local e separado de run (DSL distribuída). Desde a v0.3, funções personalizadas podem ser distribuídas no modo map. IA, compilador independente, máquina virtual e nuvem real permanecem planejados.

## Arquitetura e visão tecnológica

As imagens abaixo distinguem o protótipo publicado das propostas de evolução do projeto. A AranduLang tem como objetivo integrar linguagem própria, computação distribuída e inteligência artificial.

### 1. Visão geral

![Arquitetura geral da AranduLang](assets/architecture/01-visao-geral.svg)

### 2. Runtime atual — v0.1.0

![Arquitetura de execução atual](assets/architecture/02-runtime-atual.svg)

### 3. Compilador e máquina virtual — planejados

![Arquitetura do compilador](assets/architecture/03-compilador.svg)

### 4. Integração com inteligência artificial — planejada

![Arquitetura de IA](assets/architecture/04-integracao-ia.svg)

### 5. Infraestrutura híbrida e nuvem — planejada

![Arquitetura cloud](assets/architecture/05-nuvem.svg)

### 6. Ecossistema próprio — visão de longo prazo

![Ecossistema Arandu](assets/architecture/06-ecossistema.svg)

### Tecnologias e disciplinas

| Disciplina | Aplicação |
|---|---|
| Computação Paralela | Concorrência entre tarefas; particionamento futuro |
| Mineração de Dados e Grafos | Operações de estatística e grafos; algoritmos avançados futuros |
| Empreendedorismo | Validação de público, comunidade, treinamento e suporte |
| Ética em IA | Políticas de colocação e auditoria; segurança e avaliação de vieses futuras |
| Projeto Integrador | Oficinas de extensão, documentação e validação experimental |
| Sistemas Distribuídos e Computação em Nuvem | Workers HTTP locais; infraestrutura real futura |

Python 3.10+ e biblioteca padrão são a base atual. Dockerfile disponível (build não validado). Integrações futuras propostas: scikit-learn, PyTorch, modelos locais, Rust, comunicação autenticada e ferramentas de observabilidade. A arquitetura futura não é uma afirmação de funcionalidades já entregues.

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

Gramática informal: `node N ZONE URL`, `policy LABEL ZONES`, `data N LABEL PATH`, `task N = OP DATA [FIELD]`, `parallel` / `end`, `show N`. Comentários começam com `#`. Strings com espaços podem usar aspas. Os caminhos são relativos ao arquivo `.aru`. As operações são fixas: `mean`, `frequency`, `degree`, `components`. Para grafos, use listas JSON de arestas não direcionadas, sem laços; arestas repetidas são deduplicadas e nós isolados não são representados. `components` encontra componentes conexos, não comunidades por modularidade. `frequency` converte categorias em strings. No modo distribuído run ainda não há funções personalizadas, variáveis gerais ou treinamento de IA. O modo local exec oferece funções e variáveis.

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

Unificação das gramáticas exec/run/map, tipos, análise estática de fluxo de informação, tarefas particionadas, agendamento por recursos e custo, TLS/mTLS, implantação em máquinas distintas, observabilidade, comparação com Ray e Dask e integração com modelos de IA.
