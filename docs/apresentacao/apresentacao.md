# Harness de marking — IGCSE Physics 0625

<p class="sub">O que construímos, o que mudámos, porquê, e o que cada mudança mostrou · 25 nov 2026</p>

## Resumo

Um harness **local** (Ollama num laptop com MX250, 2 GB VRAM) que corrige respostas de
alunos contra o mark scheme e é avaliado pelo **Marking Lab**, que compara as nossas notas
com as de referência de um examinador.

| | Início (run 5) | Melhor (run 35) |
|---|---|---|
| Modelo | qwen3.5:9b | gemma4:e4b |
| Prompt | `marker-compact` | `marker-statements` (+2 linhas de julgamento) |
| Pós-processamento | — | `numeric, a1check, subst, implied, sum` |
| Acordo total | 55% (n=20) | **81,7% (n=60)** |
| Acordo por ponto | 80% | **87,6%** |
| Bias | −1,20 (severo demais) | **+0,08** (≈ neutro) |
| Parse failures | 0 | 0 |
| Tempo por resposta | ~41 s | **~12 s** |

Referência: dar sempre nota cheia acerta **39%**.

**As três lições principais**

1. **Um modelo pequeno não segue regras gerais escritas no prompt, mas o código segue.** O modelo
   julga ponto a ponto; o código faz a "contabilidade" da Cambridge (arredondamento, unidades,
   C1 implícito, potências de dez).
2. **Amostras pequenas enganam.** Com 12 respostas chegámos a 92%; com as 60, o mesmo setup deu 67%,
   e o erro dominante era o oposto do que pensávamos (generoso, não severo).
3. **Mudar uma coisa de cada vez + `replay`** permitiu medir o efeito exato de cada regra,
   sem gastar tempo de modelo.
4. **O mark scheme é indispensável:** sem ele o mesmo modelo acerta **43%**, quase o mesmo que dar sempre nota cheia (39%).

<h2 class="page">1. O problema</h2>

O **Marking Lab** serve questões, respostas de alunos (sintéticas, com erros típicos) e o mark scheme.
O harness devolve uma nota por ponto do scheme; o Lab compara com a nota de referência.

| Questão | Tópico | Tipo | Parte(s) marcadas |
|---|---|---|---|
| dens-001 | Densidade (1.4) | cálculo | (b) 3 marks: fórmula C1, substituição C1, resposta A1 |
| dens-002 | Densidade (1.4) | cálculo + descrição de método | (b) 3 marks + (c) 4 marks (cilindro graduado) |
| dens-003 | Densidade (1.4) | cálculo | (a)(ii) 3 marks (mercúrio, 12 g / 0,88 cm³) |
| therm-001 | Transferência térmica (2.3) | explicação | 3 marks: condução por eletrões numa lata |
| therm-002 | Transferência térmica (2.3) | descrição | 3 marks: convecção na água |
| therm-003 | Transferência térmica (2.3) | explicação | 2 marks: superfícies brilhantes num termo |

60 respostas no split `open` (10 por questão). Cada resposta é **clear** (nota indiscutível, 38)
ou **grey** (examinadores podiam discordar, 22).

**Métricas do Lab:** acordo total (o total bate com a referência), acordo por parte, por ponto,
MAE (tamanho médio do erro) e **bias** (média de nota − referência: negativo = severo, positivo = generoso).

## 2. O harness

```
Lab: buscar resposta + questão + scheme
  → render (monta o prompt com o layout exato da resposta esperada)
  → modelo (Ollama, local)
  → parse (lê "b.1: 1 … MARK b: 3 / 3"; falha = dado, não exceção)
  → post (regras determinísticas da Cambridge)
  → submit ao Lab → fechar run → score + discordâncias
```

| Módulo | Faz |
|---|---|
| `harness/config.py` | `.env`, perfis (`profiles.toml`), commit do git |
| `harness/lab.py` | cliente do Lab (runs, respostas, questão + scheme, resultados, score) |
| `harness/llm.py` | Ollama: texto, tokens, tempos (load, prefill, geração), cut-off |
| `harness/prompt.py` | render do prompt e parser tolerante (negrito, bullets, `<1>`) |
| `harness/post.py` | regras de pós-processamento |
| `harness/run.py` | a run completa, `list` (comparar runs) e `replay` |

Só biblioteca padrão do Python. Cada run grava `runs/<id>.json` com o prompt completo, a saída crua do
modelo, a nota antes e depois do post, as métricas e o score do Lab.

**`replay`**: re-marca as saídas guardadas de uma run **sem chamar o modelo**, só com outro `post`.
Uma run de 60 leva ~12 min; um replay leva ~10 s. Foi assim que medimos cada regra isoladamente.

## 3. Perfis (`profiles.toml`)

Trocar de modelo, prompt ou parâmetro não exige mudar código: cada perfil herda do `[default]`,
e qualquer flag da CLI sobrepõe.

```toml
[default]
model = "gemma4:e4b"       # tag exata do Ollama
prompt = "marker-compact"  # prompts/<nome>.txt
think = "off"
temperature = 0.2
num_ctx = 4096
max_tokens = 1024
limit = 5                  # respostas por run (0 = todas)

[statements]               # a melhor config
prompt = "marker-statements"
post = "numeric,a1check,subst,implied,sum"
temperature = 0.0

[noscheme]                 # o modelo nunca vê o mark scheme
prompt = "marker-noscheme"
scheme = "off"
post = ""
```

```
python -m harness.run --profile statements --limit 0 --notes "o que mudou vs run X"
python -m harness.run replay 16 --post numeric,a1check
python -m harness.run list
```

**Regra de higiene:** entre duas runs muda-se **uma** coisa (modelo *ou* prompt *ou* parâmetro *ou* regra),
e a mudança vai em `--notes`. Toda run grava modelo, prompt, temperatura, `num_ctx`, `think`, commit e se a
árvore estava suja.

## 4. Splits e higiene experimental

O Lab tem dois splits:

| Split | Quem usa | Para quê |
|---|---|---|
| `open` | nós | desenvolvimento: 60 respostas, score com discordâncias detalhadas |
| `hidden` | só maintainers do Lab | avaliação final; nunca é servido depois de fechado |

- Usámos **sempre `open`**. Nenhuma resposta de outro split entrou em prompts ou decisões.
- O endpoint de respostas **nunca** devolve a nota de referência: o modelo e o post só veem
  enunciado, scheme e resposta do aluno.
- A run declara `usedMarkingScheme` (sim/não) ao Lab.

**Mas atenção ao sobreajuste.** Fizemos mais de 30 runs nas mesmas 60 respostas e, depois de cada uma,
lemos as discordâncias (com a nota e a justificação da referência) para decidir a próxima mudança.
As regras são convenções gerais da Cambridge, não truques por questão, mas **os 82% são uma estimativa
otimista**: em respostas e questões novas devemos ficar abaixo. O teste honesto é o split `hidden`.

<h2 class="page">5. Evolução</h2>

![](img/evolucao.png)

![](img/bias.png)

| Fase | Runs | O que fizemos | O que aprendemos |
|---|---|---|---|
| Pipeline | 1–5 | contrato do Lab; bug de merge do scheme; parser tolerante | formato resolvido; o modelo era **severo** (bias −1,2) |
| Modelo | 7–8 | qwen3.5:9b → gemma4:e4b | gemma ~2× mais rápido |
| Prompt de regras | 10 | 6 convenções da Cambridge no prompt | **piorou** (75 → 67%): o modelo ignora regras gerais |
| Post | 11 | regras em código (replay) | **75 → 92%** sem chamar o modelo |
| n = 60 | 13, 16 | as 60 respostas, temperatura 0 | 67–70%: n=12 enganava; afinal o erro é ser **generoso** |
| Regras que descem nota | 27–34 | `a1check`, `subst`, vírgula decimal | **70 → 78%**; o cálculo fica praticamente resolvido |
| Julgamento | 35 | +2 linhas concretas no prompt | **78 → 82%**, bias +0,08 |
| Raciocínio | 36 | `think=on` | 10× mais lento, sem ganho nas respostas medidas |
| Sem scheme | 37, 38 | o modelo não vê o scheme; replay da 35 sem post | 43% sem scheme, 65% com scheme, 82% com scheme + post |

## 6. Prompt: o que funcionou e o que não

**Não funcionou — `marker-rules` (run 10):** seis regras gerais ("C1 implícito pela resposta certa",
"arredondar aos algarismos do scheme", "resposta noutra unidade correta vale"…). O acordo caiu de 75% para 67%:
os casos-alvo não mudaram e o modelo ficou generoso numa resposta contraditória.

**Funcionou — `marker-statements` (run 35):** duas linhas curtas e concretas.

```
Cambridge IGCSE Physics examiner. Mark the answer against the scheme, point by point.
Judge each point on its own: 1 if the answer makes it, even when the part's total is already reached.
A point needs a statement of what happens; a bare keyword or a list of words earns 0.
If the answer says two contradicting things about a point, that point earns 0.
Totals cannot exceed the part's marks. Replace each <...> with the mark (number only, no brackets).
Reply ONLY in this layout (no extra text):

a(ii).1: <0-1>
a(ii).2: <0-1>
a(ii).3: <0-1>
MARK a(ii): <total> / 3
REASON: <one short sentence>
```

Seguem-se a questão, o scheme (`a(ii).3 [A1] 14 (g/cm³)`) e a resposta do aluno. O **layout exato** da resposta
no prompt foi o que eliminou os parse failures logo no início.

**Regra prática:** regra que exige julgamento (o aluno *explicou* ou só listou palavras?) → prompt, curta e concreta.
Regra que não exige julgamento (13,6 arredonda para 14?) → código.

<h2 class="page">7. Pós-processamento (<code>post</code>)</h2>

Regras determinísticas aplicadas depois do parse, sempre nesta ordem:

| Regra | Direção | O que faz | Erro do modelo que corrige |
|---|---|---|---|
| `numeric` | ↑ sobe | A1=0, mas o valor final do aluno, arredondado aos algarismos do scheme **e convertido para a unidade do scheme**, bate → A1=1 | tirava o A1 a 13,6 (scheme: 14) e a 13 600 kg/m³ (= 13,6 g/cm³) |
| `a1check` | ↓ desce | A1=1, mas **nenhum** número da resposta bate com o valor do scheme → A1=0 | aceitava erros de potência de dez: 0,14 ou 1,4 para 14; 89 para 8,9 |
| `subst` | ↓ desce | C1 de substituição ("12 ÷ 0.88") com números que não estão na resposta, sem A1 → C1=0 | dava o C1 a "12 ÷ 8,8" ou "148 ÷ 3,8" |
| `implied` | ↑ sobe | A1 dado → todos os C1 da parte | resposta final certa sem a fórmula escrita (convenção da Cambridge) |
| `sum` | = | total = soma dos pontos, com teto | segurança (na prática nunca mudou nada) |

O leitor de números aceita o que o aluno escreve: `13 600`, `1,36 × 10⁴`, `8.8 x 10^-7`, **vírgula decimal**
(alunos lusófonos: "98,4 / 41,0 = 2,4"). O mesmo número com unidade errada (14 kg/m³ quando o scheme pede g/cm³)
**não** ganha o A1.

**Exemplo real (run 35, dens-003-a06):** o aluno calcula em SI e escreve `= 13 600 kg/m³`.

```
modelo:  a(ii).1: 1   a(ii).2: 1   a(ii).3: 0   MARK a(ii): 2 / 3
         REASON: The student calculated the density in kg/m3 instead of the required g/cm3.
post:    a(ii).3 A1 0->1 (13600 kg/m³ = 13.6 g/cm³ ~ 14)  →  total 3 / 3   ✔ referência: 3
```

Na run 35 o post mudou a nota de **10 das 60** respostas, todas em partes de cálculo.

![](img/ablacao_post.png){: style="width:72%"}

**Leitura da ablação (replays):**

- Sem post, os dois prompts empatam: **62%**.
- `numeric` sozinho vale cerca de **+5 a +7 pp**; `implied` cerca de +2; `sum` 0.
- Faltavam regras que **descem** nota (`a1check`, `subst`): o bias já era positivo sem post (+0,17). A 1.ª versão
  regrediu dens-001-a08 (vírgula decimal); só a aceitámos depois de corrigir o leitor.

<h2 class="page">8. Onde acertamos e onde temos dificuldade</h2>

![](img/por_questao.png)

- **Cálculo: 100%.** As partes de cálculo das três questões de densidade (dens-001 (b), dens-002 (b), dens-003 (a)(ii))
  estão todas certas na run 35. É aqui que o post atua: sem ele, dens-003 cai para 30% (run 38), porque o modelo
  tira o A1 a 13,6 e a 13 600 kg/m³.
- **Descrição de método: 70%.** dens-002 (c), o método do cilindro graduado: o modelo dá o 4.º ponto de método
  a alunos que **se esquecem de subtrair** o volume inicial (dens-002-a02) ou que hesitam entre dois métodos (a05).
- **Explicação física: 70–80%.** therm-001/002/003 (syllabus 2.3: 73% contra 90% em densidade, 1.4).

![](img/clear_grey.png){: style="width:68%"}

![](img/por_tag.png){: style="width:78%"}

Os tipos de resposta mais difíceis são aqueles em que **as palavras certas aparecem com a ideia errada**:

| Tipo (tag) | Acordo | Exemplo | Erro do harness |
|---|---|---|---|
| right-answer-wrong-reasoning | 25% | "partículas ficam mais leves" (therm-002-a08) | dá 3, referência 1 |
| hedging | 50% | "a densidade aumenta… ou diminui" (therm-002-a06) | dá 3, referência 1 |
| misconception | 56% | esquecer de subtrair (dens-002-a02) | dá 7, referência 6 |
| keyword-stuffing | 60% | lista de termos sem explicação (therm-002-a04) | dá 3, referência 0 |

E os casos que o harness acerta sempre: respostas totalmente certas, sem desenvolvimento, com conceitos confundidos,
erros de aritmética, fórmula invertida, inglês como segunda língua.

![](img/erro_hist.png)

Da run 13 à 35, as respostas com nota exata passam de 40 para **49** em 60, e as notas generosas (+1, +2) caem de 14 para 6.

**As 11 discordâncias que restam (run 35):** 7 são casos grey (discutíveis). Das 4 clear, duas são o método de dens-002 (c)
e duas são explicações (therm-001-a07 hedging; therm-003-a09 keyword stuffing, 1 contra 0).

<h2 class="page">9. Modelo, raciocínio e velocidade</h2>

![](img/velocidade.png)

- **gemma4:e4b** substituiu o qwen3.5:9b pela velocidade: ~2× mais rápido (8 contra 3,7 tok/s), sem perder acurácia.
  Neste laptop os modelos correm quase todos na CPU (94% CPU / 6% GPU no qwen).
- **`think=on`** (raciocínio antes de responder):
  - qwen, run 406: o raciocínio gastou o teto de 1024 tokens → **10/10 respostas cortadas**, 0 notas válidas.
  - gemma, run 36 (teto de 3072): nas 10 respostas de dens-001 deu **exatamente as mesmas notas** que sem raciocínio,
    a ~120 s por resposta (10× mais lento). A run foi interrompida (PC desligado) antes das questões em que erramos.

<h2 class="page">10. E sem o mark scheme? (run 37)</h2>

**Pergunta:** usar o scheme é "batota"? Como se sai o modelo sem ele?

Na run 37 o modelo vê **só** o enunciado, os marks de cada parte e a resposta do aluno. O harness nem chega a pedir
o `/scheme` ao Lab e a run fica registada com `usedMarkingScheme = false`. Sem scheme não há pontos (só totais por parte)
e não há post (todas as regras leem o scheme). Para comparar de forma justa, a **run 38** é um replay da run 35
**sem post**: as mesmas saídas do modelo, com scheme.

![](img/efeito_scheme.png)

| | Sem scheme (37) | Com scheme, sem post (38) | Com scheme + post (35) |
|---|---|---|---|
| Acordo total | **43%** | 65% | **82%** |
| Acordo por parte | 50% | 70% | 84% |
| MAE | 0,78 | 0,50 | 0,32 |
| Bias | +0,08 | +0,03 | +0,08 |
| Clear / grey | 58% / 18% | 74% / 50% | 89% / 68% |
| Tempo por resposta | ~10 s | — (replay) | ~12 s |

- **Sem scheme, o modelo fica a 4 pp do "dar sempre nota cheia" (39%).** O scheme vale **+22 pp** e o post mais **+17 pp**.
- O bias perto de zero **engana**: sem scheme, o erro é grande para os dois lados (15 respostas abaixo da referência,
  19 acima). O MAE (0,78) mostra isso.
- **O scheme pesa sobretudo nas explicações:** therm-001 passa de 20% sem scheme para 70% com ele. Sem scheme o modelo
  não sabe *quais* ideias valem marca (eletrões livres, vibração das partículas…).
- **Nos cálculos, o modelo não conhece as convenções da Cambridge:** dens-001 fica a 30% sem scheme. Tira os pontos de
  método a respostas certas (a06: deu 1, referência 3) e dá a marca a fórmulas invertidas (a03: deu 1, referência 0).
- Há só **2** respostas que o modelo acerta sem scheme e erra com ele (dens-002-a05 e therm-003-a05, esta grey).

**Conclusão:** usar o scheme não é batota, é a tarefa (um examinador da Cambridge corrige *com* o scheme), e o
Lab regista a escolha. O risco real de "batota" é outro: o **sobreajuste** ao split open (secção 4).

### Estamos a fazer batota?

| Preocupação | Situação |
|---|---|
| O modelo vê a nota de referência? | **Não.** O Lab nunca a devolve no endpoint de respostas; só aparece no score, depois de fechar a run. |
| O post usa a referência? | **Não.** Só lê o scheme e a resposta do aluno. |
| Usar o scheme é legítimo? | **Sim.** É a tarefa, e o Lab regista `usedMarkingScheme`. Sem ele: 43%. |
| Escolhemos regras olhando para os erros do split open? | **Sim → sobreajuste.** Mais de 30 runs nas mesmas 60 respostas. As regras são convenções gerais, mas os 82% são otimistas. |
| Como medir isto honestamente? | Split `hidden` (maintainers do Lab) ou respostas e questões novas, nunca vistas. |


## 11. Próximos passos

1. **Julgamento em explicações** (onde estão os erros): testar `think=on` só nas questões therm e em dens-002,
   onde os erros estão de facto.
2. **Validação honesta:** pedir uma run no split `hidden`, ou escrever respostas novas que nunca tenhamos olhado,
   para medir o sobreajuste.
3. **Consistência:** `repeats` > 1 para medir quanto a nota varia entre execuções.
4. **Mais questões:** o Lab tem 16 questões (13 de densidade); o split open usa só 6.
