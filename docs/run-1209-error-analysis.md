# Análise offline de erros — run 1209

## Escopo e método

Análise dos 60 resultados da run 1209, `split=open`, Gemma 4B, `marker-check`,
temperatura 0, sem pós-processamento. Foram usados os resultados salvos em
[`runs/1209.json`](../runs/1209.json) e as respostas/schemes do snapshot
[`data/online-v2.json`](../data/online-v2.json). Nenhuma chamada ao Ollama ou
ao Marking Lab foi feita.

As métricas clear/grey vêm do score original guardado na run. O snapshot local
marca `grey: false` artificialmente e não serve para reconstruir essa divisão.
Os agrupamentos por questão, parte e código comparam as marcas salvas do modelo
com as marcas de referência do snapshot; isso reproduz as métricas overall do
score original.

## Resumo

| Métrica | Resultado |
|---|---:|
| Acordo total exato | 39/60 — 65,0% |
| Acordo por parte | 80,7% |
| Acordo por ponto | 88,8% (342/385 pontos comparáveis) |
| MAE do total | 0,559 marca |
| Bias do total | +0,356 marca |
| Falhas de parse | 1/60 |

O score lista 25 respostas com alguma discordância por linha/ponto. Isso não
equivale aos 21 desacordos de total: algumas respostas têm os mesmos totais,
mas distribuem as marcas por pontos de forma diferente.

### Clear e grey

| Grupo do score original | n | Acordo total | Por parte | Por ponto | MAE | Bias |
|---|---:|---:|---:|---:|---:|---:|
| Clear | 47 | 74,5% | 87,3% | 94,0% | 0,348 | +0,087 |
| Grey | 13 | 30,8% | 56,3% | 69,9% | 1,308 | +1,308 |

O erro é muito maior nos grey e predominantemente generoso. A amostra é pequena
(n=13), então esses casos não devem ser tratados como um alvo inequívoco para
regras globais.

## Por questão

Bias positivo significa que o modelo atribuiu mais marcas no total do que a
referência.

| Questão | n | Acordo total | Por parte | Por ponto | Bias |
|---|---:|---:|---:|---:|---:|
| dens-101 | 10 | 90,0% | 90,0% | 95,0% | +0,10 |
| dens-102 | 10 | 60,0% | 83,3% | 91,4% | +0,60 |
| effi-101 | 10 | 40,0% | 76,7% | 86,7% | +0,60 |
| res-101 | 10 | 80,0% | 90,0% | 91,1% | +0,40 |
| therm-101 | 10 | 60,0% | 75,0% | 88,9% | +0,56 |
| work-101 | 10 | 60,0% | 65,0% | 78,3% | −0,10 |

`effi-101` é o pior resultado em acordo total. `work-101` tem o menor acordo
por ponto e combina erros em direções opostas: excesso na parte (a) e falta
de marcas por erro carregado na parte (b).

## Por parte

Cada parte tem n=10. Acordo total é a proporção de respostas cuja nota daquela
parte coincide exatamente com a referência.

| Parte | Acordo total | Por ponto | Bias |
|---|---:|---:|---:|
| dens-101 (a) | 90,0% | 95,0% | +0,20 |
| dens-101 (b) | 90,0% | 95,0% | −0,10 |
| dens-102 (a) | 100,0% | 100,0% | 0,00 |
| dens-102 (b) | 90,0% | 95,0% | +0,10 |
| dens-102 (c) | 60,0% | 75,0% | +0,50 |
| effi-101 (a) | 80,0% | 90,0% | +0,20 |
| effi-101 (b) | 90,0% | 95,0% | −0,10 |
| effi-101 (c) | 60,0% | 75,0% | +0,50 |
| res-101 (a)(i) | 100,0% | 86,7% | 0,00 |
| res-101 (a)(ii) | 80,0% | 95,0% | +0,20 |
| res-101 (b) | 90,0% | 90,0% | +0,20 |
| therm-101 (a) | 70,0% | 85,2% | +0,44 |
| therm-101 (b) | 80,0% | 94,4% | +0,11 |
| work-101 (a) | 60,0% | 76,7% | +0,50 |
| work-101 (b) | 70,0% | 80,0% | −0,60 |

As partes explicativas (c) de `dens-102` e `effi-101`, além de `therm-101 (a)`,
tendem a receber marcas a mais. `work-101 (b)` tende a perder marcas. Em
`res-101 (a)(i)`, o total sempre coincide, mas o acordo por ponto é só 86,7%:
o total sozinho esconde erros de atribuição.

## Por código do ponto

As cinco marcas da resposta que falhou no parse ficam fora dos 385 pontos
comparáveis.

| Código | Pontos | Iguais | Modelo abaixo | Modelo acima | Acordo |
|---|---:|---:|---:|---:|---:|
| A1 | 60 | 52 | 4 | 4 | 86,7% |
| B1 | 215 | 190 | 2 | 23 | 88,4% |
| C1 | 110 | 100 | 4 | 6 | 90,9% |
| **Total** | **385** | **342** | **10** | **33** | **88,8%** |

O sinal mais consistente é o **excesso de B1**: 23 marcas a mais contra apenas
2 a menos. O problema não é simplesmente “ser generoso” em todos os códigos:
o balanço de A1 é simétrico e `work-101 (b)` tem bias negativo.

## Tipos de resposta

Tags se sobrepõem; estes grupos não devem ser somados. Para evitar conclusões
com casos isolados, a tabela mostra tags com pelo menos quatro respostas.

| Tag | n | Acordo total | Por ponto | Bias |
|---|---:|---:|---:|---:|
| keyword-stuffing | 4 | 0,0% | 63,0% | +2,50 |
| hedging | 6 | 33,3% | 79,5% | +1,17 |
| terse-notes | 5 | 40,0% | 80,6% | +1,20 |
| error-carried-forward | 6 | 50,0% | 66,7% | −0,67 |
| no-working | 4 | 50,0% | 88,0% | +0,75 |
| misconception | 11 | 72,7% | 87,9% | 0,00 |

O padrão de `keyword-stuffing` é especialmente claro, mas os quatro casos
desse grupo são grey. Há também evidência clear para problemas de contradição,
de causa insuficientemente explicada e de alternativas numéricas aceites.

## Casos representativos

- **Sobre-marcar explicação contraditória — `therm-101-a08` (clear):** o aluno
  diz que o ar arrefecido fica mais denso e desce, “ou” fica menos denso e
  sobe. O modelo dá as duas marcas contraditórias; a referência dá zero nesses
  pontos. A instrução contra contradições já existe no prompt, mas não foi
  obedecida neste caso.
- **Sobre-marcar lista de palavras — `dens-102-a05` (grey):** “density, less
  dense, immiscible, upthrust” e uma lista sobre partículas recebem três B1 a
  mais. A referência diz que os termos não estão ligados numa afirmação. É um
  exemplo útil, mas grey; não justifica sozinho uma regra global.
- **Sobre-marcar causa — `effi-101-a03` (clear):** aceita `2/3` como resposta
  final embora o scheme exija valor numérico; também aceita “gets hot and makes
  a noise” sem identificar a causa da perda de energia. Total 6 vs 4.
- **Sub-marcar erro carregado — `work-101-a05` (clear):** `240 × 12 = 2900 J`
  é aceite pelo scheme; `2900 / 30 = 97 W` também é aceite por erro carregado.
  O modelo dá 3 vs 6. O A1 da parte (a) explicita `2880 OR 2900`, mas
  [`scheme_value`](../harness/post.py) só devolve um valor quando há exatamente
  um número. Este é um candidato concreto para uma regra local que reconheça
  alternativas explícitas; o C1/A1 ECF da parte (b) deve ser testado à parte.
- **Falha de formato — `therm-101-a02` (clear):** a saída contém apenas
  `MARK a: 2 / 3` e `MARK b: 0 / 2`, sem linhas por ponto. O parser falha
  corretamente: os totais não permitem reconstruir quais pontos foram ganhos.
  Um retry de formato pode ser medido, mas não se deve sintetizar as marcas.

## Replay das melhorias numéricas e ECF

Foram testadas separadamente as alternativas explícitas e o ECF, depois em
conjunto. A regra `numeric` agora reconhece `2880 J OR 2900 J`; `ecf` só
concede as marcas se o scheme indicar ECF, o cálculo mostrar a operação e o
valor vir da parte de origem indicada.

| Replay | Total | Por linha | Por ponto | Resultado |
|---|---:|---:|---:|---|
| `numeric` | 65,0% | 81,3% | 89,1% | recupera o A1 de `work-101-a05` |
| `ecf` | 65,0% | 82,7% | 90,4% | recupera C1/A1 ECF em três respostas `work-101` |
| `numeric,ecf,implied,sum` | **66,7%** | **83,3%** | **90,6%** | total e marcas melhoram no agregado |

No combinado, dois casos clear passam a concordar no total
(`work-101-a03` e `work-101-a05`), enquanto um grey (`work-101-a07`) deixa de
ter total exato: as marcas ECF de (b) são corretas, mas o modelo já tinha
sobre-marcado (a). Assim, clear passa de 74,5% para 78,7% e grey de 30,8% para
23,1%. O controle negativo `dens-003-a08` não mudou.

Com `subst` adicionado, o acordo total volta a 65,0%, pois
`dens-102-a04` perde um C1 que a referência aceita. Por isso, o perfil Gemma
usa `numeric,ecf,implied,sum`, sem `subst`. O replay é determinístico e não
requer uma nova geração do modelo; validação em outras respostas `open` ainda
é recomendada antes de generalizar o comportamento ECF.

## Próximo alvo

O melhor alvo restante é B1 explicativo: contradições e afirmações sem causa
explícita. O prompt já contém regras genéricas para ambos, mas `therm-101-a08`
e `effi-101-a03` mostram falhas claras. A próxima alteração deve testar uma
instrução mais operacional para esses casos, sem adicionar várias regras ao
mesmo tempo.
