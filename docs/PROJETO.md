# Plano acadêmico e científico

## Objetivo
Desenvolver e avaliar uma DSL para expressar políticas de colocação de dados e tarefas de mineração, com distribuição e recuperação de falhas. A hipótese a testar é que a combinação de políticas declarativas, escalonamento adaptativo e trilha de decisões possa reduzir violações de colocação e manter desempenho aceitável em laboratórios heterogêneos. Não há comprovação de novidade mundial.

## Disciplinas
| Disciplina | Entregável |
|---|---|
| Computação Paralela | Concorrência entre tarefas (0.1), particionamento de agregações e grafos, speedup e eficiência (futuro) |
| Mineração de Dados e Mineração de Grafos | Média, frequência, grau, componentes conexos (0.1); PageRank e classificação (futuro) |
| Empreendedorismo | Entrevistas com professores, laboratórios e pequenas empresas, proposta de valor, modelo sustentável |
| Ética em Inteligência Artificial | Classificação e auditoria (0.1), análise de riscos, segurança, privacidade e avaliação de vieses |
| Projeto de Extensão Integrador | Oficina gratuita com dados sintéticos, material didático e avaliação de aprendizagem |
| Sistemas Distribuídos e Computação em Nuvem | Trabalhadores HTTP e reenvio (0.1), implantação real com segurança, monitoramento e escalonamento adaptativo |

## Roteiro sugerido (20 semanas)
1–3: gramática, AST, testes e documentação da linguagem.
4–6: paralelismo de tarefas e particionamento de dados; medir baseline sequencial.
7–9: descoberta autenticada de nós, comunicação protegida, métricas e retry.
10–12: operadores distribuídos de grafos e mineração, integração com um modelo de IA simples.
13–15: políticas declarativas, verificação de rótulos, escalonamento sensível a custo/capacidade; revisão de segurança.
16–18: experimentos e oficinas, entrevistas de empreendedorismo e ajustes.
19–20: artigo, relatório, documentação pública, demonstração e avaliação.

## Avaliação experimental proposta
Use grafos sintéticos reprodutíveis e conjuntos públicos sem dados pessoais. Compare execução sequencial Python, distribuição round-robin e escalonador adaptativo; se viável, Dask e Ray com políticas equivalentes. Avalie tempo total, speedup T1/Tp, eficiência speedup/p, uso de memória, bytes enviados, número de violações de políticas em testes adversariais, tempo de recuperação e taxa de conclusão após falhas. Controle hardware, tamanho do dataset, número de nós e semente. Repita os testes e reporte mediana e dispersão. Sem resultados de desempenho inventados.

## Trabalhos relacionados (verificação inicial)
- Viaduct: compilação distribuída segura e políticas de fluxo de informação: https://www.cs.cornell.edu/andru/papers/viaduct/
- Ray: estratégias de escalonamento distribuído: https://docs.ray.io/en/latest/core/scheduling/index.html
- Dask: localidade de dados: https://distributed.dask.org/en/latest/locality.html

O diferencial é uma hipótese, não uma reivindicação de ineditismo. Investigue ainda literatura sobre escalonamento sensível à privacidade, processamento distribuído de grafos, linguagens de políticas e patentes; compare semântica, garantias, algoritmos e métricas. Pesquise nome e marca antes do lançamento.

## Extensão e empreendedorismo
Público inicial: estudantes e docentes de programação. Oferecer oficina de 90 minutos com dois processos locais, exercícios de grafos e demonstração de falha. Medir aprendizagem antes/depois com questionário anônimo e voluntário. Validar interesse de laboratórios em treinamento, suporte e implantação. Considerar licença de código aberto após decisão dos autores e revisão das regras institucionais. Custo de software do protótipo: zero; energia, máquinas, rede e eventual nuvem não incluídos.
