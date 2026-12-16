# Diário de experimentos — tutor-cambridge

Registro de **o que mudou, por quê, o que os resultados mostraram e se ajudou ou atrapalhou**.
Uma entrada **por run** (cada run analisada caso a caso). Regra do guia: mude **uma coisa por vez** entre runs
(modelo OU prompt OU parâmetro) e compare contra a run anterior no mesmo split (`open`).

Formato da entrada:

```
### Run N — título curto (data)
- **Config:** modelo · prompt · post · temp · think · n · commit
- **O que mudou (vs run X):** a única diferença em relação à run de comparação
- **Por quê:** a hipótese que motivou a mudança
- **Resultado:** acordo total / por parte / por ponto · MAE · bias · parse failures · tempo
- **Casos que viraram:** corrigidos ✅ / novos erros ❌ (answerId, nota do harness vs referência, G = grey)
- **Conclusão:** melhorou / piorou / neutro — e o que fazer em seguida
```

Números da run = **id da run no Lab** (`runs/<id>.json` a partir da 7; as anteriores
estão em `data/tutor.db`). "Discordância" aqui = **total** diferente da referência;
o Lab também lista casos em que o total bate mas algum ponto não (só afetam `pointAgreement`).
Runs `replay` re-marcam as saídas salvas de outra run **sem chamar o modelo**: só muda o `post`.

Métricas de referência do Lab: sempre dar nota cheia já acerta ~39% das clear
cases (baseline a bater). Scores detalhados só existem para run **open fechada**.

---

## Legenda de parâmetros (`profiles.toml` / CLI)

| Parâmetro                       | Controla                                         | Relevância                                                                                                                                  | Valor atual             | Quando mexer                                                                                   |
| -------------------------------- | ------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------- | ---------------------------------------------------------------------------------------------- |
| `model`                        | A tag exata do Ollama (ex.:`qwen3.5:9b`)       | Define tudo: qualidade do mark, velocidade, uso de RAM/VRAM. Um modelo de cada vez no laptop.                                                | `qwen3.5:9b` (6.6 GB) | Primeira alavanca: trocar modelo é o maior efeito.                                            |
| `prompt`                       | Variante do prompt (`tutor/prompts/*.txt`)     | Modelos pequenos pioram com prompt longo; instruções ambíguas → parse failure.                                                           | `marker-compact`      | Segunda alavanca, quando o modelo erra**formato** (parse) ou **critério** (bias). |
| `think`                        | Modo de raciocínio do modelo (`off`/`on`)   | Pode melhorar julgamento, mas gera centenas de tokens extras (tempo ↑↑) e pode cortar em`max_tokens`. O thinking nunca aparece ao aluno. | `off`                 | Testar quando o modelo erra**julgamento** com formato OK; subir `max_tokens` junto.    |
| `temperature`                  | Aleatoriedade da geração (0 = determinístico) | Para marcar, baixo é melhor (replicabilidade).                                                                                              | `0.2`                 | Quase nunca; 0.0 se quiser máxima consistência.                                              |
| `num_ctx`                      | Janela de contexto (tokens)                      | Prompt do marker usa ~250 tokens; 8192 é folga grande. Contexto maior = mais RAM.                                                           | `8192`                | Só se prompts crescerem muito (few-shot, tutor).                                              |
| `max_tokens` (`num_predict`) | Teto de tokens gerados                           | Se a resposta exceder → corte (`finish_reason=length`) → parse failure. O reply do marker é curto (~30–40 tokens).                     | `1024`                | Subir se ativar`think` (thinking conta no teto).                                             |
| `keep_alive`                   | Tempo com o modelo carregado entre chamadas      | Cold start do 9b:**~91 s**. Com o modelo quente, load ~0.                                                                              | `10m`                 | Runs longas: subir para`30m` evita recarregar no meio.                                       |
| `repeats`                      | Marca cada resposta N vezes                      | Mede consistência (`repeatConsistency` no score do Lab). Custo linear.                                                                    | `1`                   | Usar ao comparar modelos com`temperature` > 0.                                               |
| `limit`                        | Quantas respostas da run marcar                  | 0 = todas (60 no dataset v1).                                                                                                                | `0`                   | Smoke tests rápidos (3–5).                                                                   |

## Legenda de métricas

**Acurácia (do score do Lab, run fechada):**

| Métrica                | O que é                                     | Como ler                                                                                              |
| ----------------------- | -------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `exactTotalAgreement` | % de respostas cujo total = referência      | Métrica principal do marker. Baseline a bater: 39% (sempre nota cheia).                              |
| `lineAgreement`       | % de linhas (partes) com total = referência | Mostra onde o mark erra: por linha.                                                                   |
| `pointAgreement`      | % de pontos de mark que batem                | Só existe quando mandamos marks por ponto (com scheme). É a granularidade fina.                     |
| `meanAbsError`        | Média de\|nota − referência\|             | Tamanho do erro, sem direção.                                                                       |
| `bias`                | Média de (nota − referência)              | **Negativo = modelo severo demais; positivo = generoso.** O sinal diz qual instrução ajustar. |
| `parseFailures`       | Respostas que o parser não conseguiu ler    | Contam como errado. Cada falha tem motivo no trace.                                                   |

**Desempenho (do Ollama, por chamada):**

| Métrica                     | O que é                                 | Como ler                                                      |
| ---------------------------- | ---------------------------------------- | ------------------------------------------------------------- |
| `load_ms`                  | Cold start (carregar pesos)              | ~91 s no 9b neste laptop; quente ≈ 0.                        |
| `prefill_ms`               | Processar o prompt (antes de gerar)      | Cresce com o tamanho do prompt. ~8 s neste laptop.            |
| `gen_ms`, `tokens_per_s` | Geração e velocidade                   | ~4 tok/s no 9b aqui — hardware-bound.                        |
| `ttft_ms`                  | Tempo até o primeiro token (streaming)  | O que o aluno "sente" esperar no tutor.                       |
| `thinking_chars`           | Caracteres de raciocínio (`think=on`) | Só contagem; nunca exibido.                                  |
| p50 / p95                    | Mediana e cauda por etapa                | p95 alto = outliers (ex.: cold start) puxando a experiência. |

**Etapas do pipeline (spans):** `lab.fetch` (buscar questão/scheme/resposta) →
`render` (montar prompt) → `model.load` → `model.prefill` → `model.generate` →
`parse` → `lab.submit` → (fechar run) `lab.score`. Cada falha vira span com
`ok=false` — nada é escondido.

---

## Resumo — onde estamos

**Objetivo:** o melhor harness de marking para o Lab (split `open`, 60 respostas, 6 questões:
`dens-001..003` cálculo, `therm-001..003` explicação), rodando localmente num laptop
com MX250 (2 GB VRAM).

**Melhor config atual:** run 35 — `gemma4:e4b` · `marker-statements` · post
`numeric,a1check,subst,implied,sum` · temp 0 · think off → **81,7% acordo total (n=60)**,
por ponto 87,6%, MAE 0,32, bias +0,08, 0 parse failures, ~12 s/resposta.

| Etapa                               | Runs          | Acordo total                    | O que aprendemos                                                             |
| ----------------------------------- | ------------- | ------------------------------- | ---------------------------------------------------------------------------- |
| Pipeline e formato (qwen 9b)        | 1–5, 406     | 0% → 55% (n≤20)               | bug de merge do scheme; parser tolerante;`think=on` estoura `max_tokens` |
| Troca de modelo                     | 7–8          | n=2 (ruído)                    | gemma4:e4b ~2× mais rápido → padrão                                      |
| Prompts × regras em código (n=12) | 9–12, 14–15 | 75% → 92%                      | modelo de 4B não segue regras gerais no prompt; o código sim               |
| Amostra completa (n=60)             | 13, 16–26    | 67% / 70%                       | n=12 enganava: o erro dominante é ser**generoso** (bias +)            |
| Regras que descem nota              | 27–34        | 68% → 78%                      | cálculo praticamente resolvido em código                                   |
| Julgamento de B1 no prompt          | 35            | **82%**                   | 2 linhas concretas funcionam; 6 regras gerais não                           |
| Raciocínio (`think=on`)          | 36            | incompleta                      | 10× mais lento; PC desligado na 11ª resposta                               |
| Sem mark scheme                     | 37–38        | 43% (sem) / 65% (com, sem post) | o scheme vale +22 pp e o post +17 pp                                         |

**O que sobra (11 discordâncias na run 35):** quase tudo julgamento em explicação:
hedging/contradição (therm-001-a07, therm-002-a06), keyword stuffing (therm-002-a04,
therm-003-a09), ciência errada com palavras certas (therm-002-a08), método de (c) em
dens-002 (a02, a05: o modelo dá o 4º ponto de método que a referência nega), e *grey*
(dens-002-a06, therm-001-a03, -a08, therm-003-a05). Clear cases: 89,5% (n=38); grey: 68,2% (n=22).

---

## Registro run a run

### Fase 1 — pipeline antigo (`tutor/`, SQLite), qwen3.5:9b — 2026-11-11

### Run 1 — smoke test do Lab, sem modelo

- **Config:** nota cheia fixa (fake), 3 respostas.
- **Por quê:** validar o contrato do Lab de ponta a ponta antes de gastar tempo de modelo.
- **Resultado:** criar run → buscar → submeter → fechar → score funcionou. 2/3 de acordo com nota cheia.
- **Conclusão:** Lab OK; fixtures salvas para os testes offline.

### Run 2 — primeira run real do marker (bug de merge)

- **Config:** qwen3.5:9b · `marker-compact` · sem post · temp 0,2 · think off · n=3.
- **O que mudou:** entrou o modelo de verdade.
- **Resultado:** o Lab recusou os resultados (400: *0 marks sent*) → `answersMarked = 0`.
- **Causa:** o parser lia os pontos da **questão pública** (que não traz `points`) em vez do scheme.
- **Conclusão:** bug corrigido com `merge_scheme` (questão + scheme antes de render/parse).
  Lição: `/questions/{id}` nunca traz pontos; sempre mesclar com `/scheme`.

### Run 3 — parser estrito vs. eco do template

- **Config:** igual à run 2, com o merge corrigido · n=3.
- **Resultado:** **3/3 parse failures** (`missing point b.1`). O modelo respondia só
  `MARK b: 3 / 3` sem as linhas `b.1..b.3`, ou ecoava o template (`b.1: <1>`).
- **Conclusão:** problema de **formato**, não de julgamento → ajustar prompt e parser.

### Run 4 — prompt e parser ajustados

- **O que mudou (vs run 3):** prompt diz *"Replace each `<...>` with the mark (number only)"*;
  parser aceita `<1>`/`[1]` mas **rejeita** o eco do range (`<0-1>`).
- **Resultado:** 0/3 parse failures; acordo 2/3 (67%), por ponto 78%, bias −0,67.
- **Conclusão:** **melhorou.** Tolerância a formato ≠ tolerância a conteúdo: eco literal do
  template continua sendo parse failure (correto, não é um mark).

### Run 5 — aceite do M2 (20 respostas)

- **Config:** qwen3.5:9b · `marker-compact` · temp 0,2 · think off · n=20.
- **Resultado:** 0 parse failures · acordo total **55%** · por parte 47% · por ponto **80%** ·
  MAE 1,2 · **bias −1,2** · 15,7 min (média ~41 s/resposta, máx. 195 s com o cold start; ~4 tok/s).
- **Leitura:** acima do baseline de nota cheia (39%), mas **severo demais**: o modelo não
  concede pontos de método que a referência dá quando a resposta final está certa.
- **Conclusão:** formato resolvido; o problema passa a ser **julgamento**.

### Run 405 — run completa abandonada

- **Config:** qwen3.5:9b · `marker-compact` · sem limite.
- **Resultado:** ficou `running` com 1 trace e nunca foi fechada (interrompida).
- **Conclusão:** sem dados. Lição: uma run de 60 no qwen 9b leva ~45 min neste laptop; usar `limit`.

### Run 406 — `marker-full` + `think=on`

- **Config:** qwen3.5:9b · `marker-full` · temp 0,2 · **think on** · `max_tokens` 1024 · n=10 (dens-001).
- **O que mudou (vs run 5):** prompt **e** think ao mesmo tempo (duas mudanças — não isola efeito).
- **Por quê:** testar as hipóteses (a) e (b) do aceite M2 contra o bias negativo.
- **Resultado:** **10/10 cortadas por `max_tokens`** → 10/10 parse failures (`missing point b.1`);
  ~290 s por resposta (48 min no total), ~3 300 caracteres de thinking cada.
- **Conclusão:** **piorou (inutilizável).** O thinking consome o teto de 1024 tokens antes da
  resposta. Se repetir `think=on`, subir `max_tokens` (≥2048) e mudar só o think.

### Fase 2 — harness simplificado (`harness/`, `runs/*.json`), Lab local — 2026-11-18

Mudança de infraestrutura entre as fases: só o marker (tutor/painel/UI fora da nota),
5 módulos em `harness/`, sem SQLite, `profiles.toml`, `--limit` espalhado por questões,
cut-off lido do `done_reason`. Versão anterior na tag `v0-tutor-completo`.

### Run 7 — smoke do harness novo (qwen)

- **Config:** qwen3.5:9b · `marker-compact` · sem post · temp 0,2 · n=2 (dens-001-a01, a02) · `bbcadf7` (sujo).
- **Resultado:** 0 parse failures · 1/2 de acordo · bias −1,5 · 20 s/resposta · 3,7 tok/s · modelo 94% CPU / 6% GPU.
- **Caso:** ❌ dens-001-a02 (*No working*): harness 0, referência 3 — o modelo tira os pontos de
  método quando a questão não pede "show your working" e a resposta final está certa (mesmo padrão da run 5).
- **Conclusão:** harness novo OK. Hipótese anotada para prompt: C1 implícito pela resposta certa.

### Run 8 — gemma4:e4b vs qwen3.5:9b

- **Config:** **gemma4:e4b** · resto igual à run 7 (mesmas 2 respostas).
- **O que mudou (vs run 7):** só o modelo.
- **Resultado:** 2/2 de acordo · ✅ dens-001-a02 · 9,1 tok/s (qwen 3,7) · ~10 s/resposta a quente ·
  cold load de **~5 min** (296 s, disco lento).
- **Conclusão:** gemma vira o padrão **pela velocidade** (2×). Acurácia com n=2 é ruído.

### Run 9 — baseline do gemma (12 respostas)

- **Config:** gemma4:e4b · `marker-compact` · sem post · temp 0,2 · n=12 (a01 e a06 de cada questão) · `227c806`.
- **Resultado:** acordo **75%** · por parte 71% · por ponto 72% · MAE 0,42 · bias −0,42 · 10,6 s/resposta (p50), 8 tok/s.
  Clear 88% (n=8), grey 50% (n=4).
- **Discordâncias de total (3):** dens-001-a06 (G, 2 vs 3: C1 implícito), dens-002-a06 (G, 2 vs 5),
  dens-003-a01 (2 vs 3: 13,6 não arredondado para 14). Mais 4 só de ponto (therm-001-a01, -a06, therm-002-a01, -a06:
  pontos além do teto marcados 0).
- **Conclusão:** linha de base para as próximas comparações em n=12.

### Run 10 — `marker-rules` (convenções da Cambridge no prompt)

- **O que mudou (vs run 9):** só o prompt (6 regras gerais: C1 implícito, arredondamento, unidades…). Prompt 331 → 470 tokens.
- **Por quê:** os 3 padrões de erro da run 9 são convenções da Cambridge.
- **Resultado:** acordo 75% → **67%** · por ponto 72% → 68% · bias −0,42 → −0,25.
- **Casos:** os casos-alvo **não mudaram** (dens-001-a06 e dens-003-a01 continuam 2/3; pontos extras continuam 0);
  ❌ therm-002-a06 (G, *Hedging on density*): 3 vs 1 — ficou generoso numa contradição.
- **Conclusão:** **piorou.** Um modelo de 4B não aplica regras gerais escritas no prompt.
  Convenções que não exigem julgamento devem ir para **código** → `harness/post.py`.

### Run 11 — replay da 9 com `numeric,implied,sum`

- **O que mudou (vs run 9):** só o pós-processamento (mesmas saídas do modelo).
  `numeric`: A1=0 mas o último número, arredondado aos algarismos do scheme, bate → A1=1.
  `implied`: A1 dado → todos os C1 da parte. `sum`: total = soma dos pontos com teto.
- **Resultado:** acordo 75% → **92%** · por parte 71% → 86% · por ponto 72% → 76% · MAE 0,42 → 0,25. Clear 100%.
- **Casos:** ✅ dens-001-a06 (C1 implícito) · ✅ dens-003-a01 (13,6 ~ 14). Resta dens-002-a06 (G, 2 vs 5).
- **Conclusão:** **melhorou muito, custo zero de modelo.** Divisão de trabalho: o modelo julga
  ponto a ponto, o código faz a contabilidade da Cambridge.

### Run 12 — `marker-points` (+ post)

- **O que mudou (vs run 11):** só o prompt: *"Judge each point on its own, even when the part's total is already reached"*.
- **Por quê:** os pontos além do teto marcados 0 derrubam `pointAgreement`.
- **Resultado:** por ponto 76% → **80%**, mas acordo total 92% → **75%** · bias −0,25 → −0,17.
- **Casos:** ✅ pontos de therm-002-a01 (5/5) · ❌ therm-002-a06 (G, 3 vs 1: generoso na contradição) ·
  ❌ dens-003-a06 (G, 2 vs 3: 13 600 kg/m³ em vez de 13,6 g/cm³ — o `numeric` não converte unidade).
- **Conclusão:** **inconclusivo.** Com n=12, uma virada move 8 pp. Hipótese: `numeric` com conversão de unidade.

### Run 13 — compact + post, 60 respostas, temp 0

- **Config:** gemma4:e4b · `marker-compact` · `numeric,implied,sum` (**numeric antigo**, sem unidades) · **temp 0** · n=60 · 12 min.
- **O que mudou (vs run 11):** n=12 → 60 e temp 0,2 → 0 (não comparável diretamente; é a nova base).
- **Resultado:** acordo **67%** · por parte 67% · por ponto 77% · MAE 0,50 · **bias +0,27**. Clear 71% (n=38), grey 59% (n=22).
  Histograma: 40 certas, 15 acima da referência, 5 abaixo.
- **Discordâncias (20):** cálculo generoso (dens-001-a09, -a10, dens-002-a02, -a04, -a05, -a09, dens-003-a05, -a08),
  unidade errada premiada (dens-001-a07, G), explicações (therm-001-a03, -a04, -a07, -a08, therm-002-a04, -a06, -a08, -a09,
  therm-003-a05, -a09), dens-002-a06 (G).
- **Conclusão:** a amostra de 12 (quase só respostas certas) escondia que o erro dominante é ser
  **generoso** com respostas erradas. Daqui em diante, decisões só com as 60.

### Run 14 — replay da 9 com `numeric` com conversão de unidades

- **O que mudou (vs run 11):** só a versão do `numeric` (lê "13 600", "1,36 × 10⁴", "8.8 x 10^-7" e converte a unidade
  do aluno para a do scheme; unidade errada da mesma grandeza **não** ganha A1). Bug evitado: ler "600" de "13 600".
- **Resultado:** 92%, idêntico à run 11.
- **Conclusão:** **neutro — nada regrediu** (era o teste de não-regressão).

### Run 15 — replay da 12 com `numeric` com unidades

- **O que mudou (vs run 12):** só a versão do `numeric`.
- **Resultado:** acordo 75% → **83%** · por ponto 80% → 82% · bias −0,17 → −0,08.
- **Casos:** ✅ dens-003-a06 (13 600 kg/m³ = 13,6 g/cm³ ~ 14).
- **Conclusão:** **melhorou** (regra geral da Cambridge, não específica da questão).

### Run 16 — points + post, 60 respostas, temp 0

- **Config:** gemma4:e4b · `marker-points` · `numeric,implied,sum` (**numeric novo**, com unidades — commit `e172c4c`) · temp 0 · n=60.
- **O que mudou (vs run 13):** prompt **e** versão do `numeric`. A comparação justa é com a **run 21**
  (replay da 13 com o mesmo código): 68,3% → 70,0%.
- **Resultado:** acordo **70%** · por parte 73% · por ponto 82% · MAE 0,48 · **bias +0,32**. Clear 74%, grey 64%.
- **Casos (vs 13):** ✅ dens-001-a07, dens-001-a09, therm-002-a09, therm-003-a05 · ❌ therm-001-a05 (G, 3 vs 2),
  therm-001-a10 (1 vs 0) · therm-002-a06 2 → 3 (ref 1, mais longe).
- **Conclusão:** points ganha +1,7 pp de acordo e +4 pp por ponto, mas é **mais generoso**.

### Runs 17–21 — ablação do post sobre as saídas da run 13 (compact)

Todas são replays da run 13 com o código de `e172c4c`; só muda a lista de regras.

| Run | post                    | Acordo | Bias  | Casos vs run 17 (sem post)                                                |
| --- | ----------------------- | ------ | ----- | ------------------------------------------------------------------------- |
| 17  | nenhum                  | 61,7%  | +0,17 | — (saída crua do modelo)                                                |
| 18  | `numeric`             | 66,7%  | +0,22 | ✅ dens-003-a01, -a07, -a10 (arredondamento / resposta certa sem método) |
| 19  | `implied`             | 63,3%  | +0,20 | ✅ dens-001-a06 · dens-003-a05 2 → 3 (ref 1, mais longe)                |
| 20  | `sum`                 | 61,7%  | +0,17 | nenhum (o modelo já somava certo)                                        |
| 21  | `numeric,implied,sum` | 68,3%  | +0,25 | ✅ os 4 acima                                                             |

- **Comparação 13 vs 21 (só muda a versão do `numeric`):** 66,7% → 68,3% — ✅ dens-001-a07 (*Wrong unit*):
  o numeric antigo dava A1 a um número certo com unidade errada.
- **Conclusão:** `numeric` vale +5 pp, `implied` +1,7, `sum` 0. **O bias já é positivo sem post** (+0,17):
  a generosidade vem do modelo, não das regras. As regras atuais só **sobem** nota → faltam regras que **desçam**.

### Runs 22–26 — ablação do post sobre as saídas da run 16 (points)

| Run | post                    | Acordo | Por ponto | Bias  | Casos vs run 22 (sem post)                     |
| --- | ----------------------- | ------ | --------- | ----- | ---------------------------------------------- |
| 22  | nenhum                  | 61,7%  | 80,0%     | +0,22 | —                                             |
| 23  | `numeric`             | 68,3%  | 81,6%     | +0,28 | ✅ dens-003-a01, -a06, -a07, -a10              |
| 24  | `implied`             | 63,3%  | 80,0%     | +0,25 | ✅ dens-001-a06 · dens-003-a05 2 → 3 (ref 1) |
| 25  | `sum`                 | 61,7%  | 80,0%     | +0,22 | nenhum                                         |
| 26  | `numeric,implied,sum` | 70,0%  | 81,6%     | +0,32 | ✅ os 5 acima (= run 16, confirma o replay)    |

- **Conclusão:** sem post, compact e points empatam no total (61,7%); points ganha por ponto (76,4% → 80,0%).
  Mesmo padrão de ablação. `implied` piora dens-003-a05 nos dois (ver regras que descem nota).

### Run 27 — replay da 13, base para as regras novas

- **O que mudou:** nada de regra (`numeric,implied,sum`, árvore suja com o código novo carregado).
- **Resultado:** 68,3%, idêntico à run 21. **Neutro**: confirma que só adicionar código não muda nada.

### Fase 3 — regras que descem nota

Diagnóstico das runs 13/16: nos cálculos o modelo dá A1 com o número final errado por potência de dez
(0,14 / 1,4 para 14; 89 para 8,9; 0,024 para 2,4) e dá o C1 de substituição com os números errados
(12 ÷ 8,8; 0,984 ÷ 41; 148 ÷ 3,8). Regras novas:
`a1check` (A1=1 mas **nenhum** número da resposta bate com o valor do scheme → A1=0) e
`subst` (C1 que é só substituição numérica, A1 não dado e algum número ausente da resposta → C1=0).
Ordem: numeric → a1check → subst → implied → sum.

### Run 28 — replay 13 + `a1check` (compact)

- **O que mudou (vs run 27):** + `a1check`.
- **Resultado:** acordo 68,3% (igual) · por ponto 77,6% → 79,2% · bias +0,25 → **+0,15**.
- **Casos:** ✅ dens-002-a04 (potência de dez), dens-003-a05 · dens-003-a08 3 → 2 (ref 1, mais perto) ·
  ❌ dens-001-a08 (G, 2 vs 3 — **regressão**: vírgula decimal "8,9" não lida) · ❌ dens-002-a08 (G, 2 vs 3).
- **Conclusão:** ganhos anulados por regressões → investigar a vírgula decimal.

### Run 29 — replay 13 + `a1check,subst` (compact)

- **O que mudou (vs run 28):** + `subst`.
- **Resultado:** acordo 68,3% → **71,7%** · bias +0,15 → **+0,05**.
- **Casos:** ✅ dens-001-a10, dens-002-a09, dens-003-a08 · ❌ dens-002-a04 (5 vs 6: agora severo demais) ·
  dens-001-a08 2 → 1 e dens-002-a08 2 → 1 (as regressões pioram).
- **Conclusão:** direção certa, mas com bug de leitura de número → corrigir antes de aceitar.

### Run 30 — replay 16, base points

- **Resultado:** 70,0%, idêntico às runs 16/26. **Neutro** (base).

### Run 31 — replay 16 + `a1check` (points)

- **O que mudou (vs run 30):** + `a1check`.
- **Resultado:** 70,0% → **71,7%** · por ponto 81,6% → 82,8% · bias +0,32 → +0,23.
- **Casos:** ✅ dens-002-a04, dens-003-a05 · dens-003-a08 3 → 2 · ❌ dens-001-a08 (G, vírgula decimal).

### Run 32 — replay 16 + `a1check,subst` (points)

- **O que mudou (vs run 31):** + `subst`.
- **Resultado:** 71,7% → **75,0%** · bias +0,23 → +0,15.
- **Casos:** ✅ dens-001-a10, dens-002-a09, dens-003-a08 · ❌ dens-002-a04 (5 vs 6) · dens-001-a08 2 → 1.

### Run 33 — replay 13 com as correções de leitura (compact)

- **O que mudou (vs run 29):** só o leitor de números: **vírgula decimal** ("98,4 / 41,0 = 2,4"; "13,600" ambíguo →
  regras que sobem nota leem milhar, regras que descem consideram as duas leituras) e bug de "148/16.6"
  (a unidade engolia "/16.6").
- **Resultado:** 71,7% → **75,0%** · por ponto 81,2% · MAE 0,40 · bias +0,10.
- **Casos:** ✅ dens-001-a08, dens-002-a04 (as duas regressões).
- **Saldo vs run 27 (sem as regras novas):** ✅ dens-001-a10, dens-002-a04, dens-002-a09, dens-003-a05, dens-003-a08 ·
  ❌ **dens-002-a08** (G, *Gives up, vague method*: 1 vs 3) — continua como regressão no compact.
- **Conclusão:** **melhorou** +6,7 pp, mas com 1 regressão em caso grey.

### Run 34 — replay 16 com as correções de leitura (points)

- **O que mudou (vs run 32):** só o leitor de números (igual à run 33).
- **Resultado:** 75,0% → **78,3%** · por parte 80,0% · por ponto 84,4% · MAE 0,37 · bias +0,20.
- **Casos:** ✅ dens-001-a08, dens-002-a04. Saldo vs run 30: ✅ os mesmos 5 da run 33 e **nenhuma regressão**.
- **Conclusão:** **melhorou.** Cálculo praticamente resolvido em código. Melhor config até aqui:
  `marker-points` + `numeric,a1check,subst,implied,sum`, temp 0 → 78%.
  O que sobra é julgamento em B1: keyword stuffing, hedging/contradição, ciência errada com palavras certas.

### Fase 4 — julgamento em explicações

### Run 35 — `marker-statements` (points + 2 linhas de julgamento) ⭐ melhor

- **Config:** gemma4:e4b · `marker-statements` · `numeric,a1check,subst,implied,sum` · temp 0 · n=60 · `62069e3` (limpo) · 12 min.
- **O que mudou (vs run 34):** só o prompt, +2 linhas:
  *"A point needs a statement of what happens; a bare keyword or a list of words earns 0."* e
  *"If the answer says two contradicting things about a point, that point earns 0."*
- **Por quê:** keyword stuffing e contradições eram a maior fatia das discordâncias restantes (therm-*).
- **Resultado:** acordo 78,3% → **81,7%** · por parte 80,0% → 84,3% · por ponto 84,4% → **87,6%** · MAE 0,37 → 0,32 ·
  bias +0,20 → **+0,08** · 0 parse failures · 12 s/resposta. Clear **89,5%** (n=38), grey 68,2% (n=22, bias 0).
- **Casos:** ✅ therm-001-a04 (keyword stuffing), therm-001-a05 (G, *Cold flows in*), therm-001-a10 (partículas erradas) ·
  ❌ therm-003-a05 (G, *Shiny means good absorber*: 0 vs 1) · therm-003-a09 2 → 1 (ref 0, mais perto) ·
  dens-002-a06 2 → 1 (G, ref 5, mais longe).
- **Restam 11:** dens-002-a02, -a05 (7 vs 6: método de (c)), dens-002-a06 (G), therm-001-a03 (G), -a07 (hedging),
  -a08 (G), therm-002-a04 (G, keyword stuffing, 3 vs 0), -a06 (G, hedging), -a08 (G, *Particles get lighter*),
  therm-003-a05 (G), -a09 (keyword stuffing, 1 vs 0).
- **Conclusão:** **melhorou.** Ao contrário do `marker-rules` (6 regras gerais), duas linhas curtas e
  concretas funcionam no gemma de 4B. **Nova melhor config.**

### Run 36 — `think=on` sobre a melhor config (incompleta)

- **Config:** igual à run 35, mas **think on** · `max_tokens` 3072 · `num_ctx` 6144 (só tetos, para não cortar).
- **O que mudou (vs run 35):** só o think (os tetos não afetam a saída se não houver corte).
- **Por quê:** os erros restantes são de julgamento com formato OK — o caso em que raciocinar pode ajudar.
- **Resultado:** **interrompida na 12ª resposta (PC desligado a meio da run), nunca fechada** (sem score do Lab).
  - dens-001-a01..a10: as 10 notas **idênticas** às da run 35 (que já acertava 100% de dens-001), 0 cortes.
  - Custo: ~120 s/resposta (**~10×** a run 35), ~750 tokens gerados e ~2 300 caracteres de thinking por resposta.
  - dens-002-a01: 259 s e saída vazia (parse failure `missing point b.1`); dens-002-a02: *Ollama not responding*
    (conexão recusada) — efeito do desligamento do PC, não falha do modelo.
- **Conclusão:** **inconclusiva.** Nas respostas medidas não mudou nada, a 10× o custo. Repetir com as 60
  (~2 h) ou só onde estão os erros (`--question therm-001`, `therm-002`, `therm-003`, dens-002).
  A run 36 ficou **aberta** no Lab.

### Fase 5 — o que vale o mark scheme

### Run 37 — sem mark scheme (`--profile noscheme`)

- **Config:** gemma4:e4b · `marker-noscheme` · **scheme off** · sem post · temp 0 · think off · n=60 · `e82948e` (sujo: código do modo sem scheme ainda por commitar).
- **O que mudou (vs run 35):** o modelo não vê o scheme (enunciado + marks por parte + resposta). Implica também prompt
  sem as frases que citam o scheme, layout só com totais e post desligado (todas as regras leem o scheme).
  O harness nem pede `/scheme` ao Lab; a run vai com `usedMarkingScheme=false`.
- **Por quê:** saber se usar o scheme é "batota" e quanto ele vale.
- **Resultado:** acordo total **43,3%** · por parte 50% · MAE 0,78 · bias +0,08 · 0 parse failures · ~10 s/resposta.
  Clear 58% (n=38), grey 18% (n=22). Por questão: dens-001 30%, dens-002 40%, dens-003 60%, therm-001 20%, therm-002 40%, therm-003 70%.
  Erro dos dois lados: 15 abaixo, 26 certas, 19 acima (o bias ≈ 0 engana).
- **Casos:** 34 discordâncias. Erra 25 que a run 35 acerta, por exemplo dens-001-a03 (fórmula invertida: 1 vs 0),
  dens-001-a06 (resposta certa com método errado: 1 vs 3), dens-003-a03 (sem desenvolvimento: 0 vs 3) e
  therm-001-a06 (inglês como 2.ª língua: 1 vs 3). Acerta só 2 que a run 35 erra (dens-002-a05; therm-003-a05, G).
- **Conclusão:** sem scheme fica a 4 pp do "dar sempre nota cheia" (39%). O modelo não conhece as convenções da
  Cambridge (C1/A1) nem que ideias valem marca nas explicações. Usar o scheme é a tarefa, não batota.

### Run 38 — replay da 35 sem post

- **O que mudou (vs run 35):** só o post (desligado); mesmas saídas do modelo.
- **Por quê:** isolar o efeito do scheme. A 37 não pode ter post, por isso a comparação justa é 37 vs 38.
- **Resultado:** acordo total **65%** · por parte 70% · por ponto 83% · MAE 0,50 · bias +0,03. Clear 74%, grey 50%.
  dens-003 cai para 30% (sem `numeric`, o modelo tira o A1 a 13,6 e a 13 600 kg/m³).
- **Conclusão:** decomposição com o mesmo modelo e as mesmas 60 respostas: nota cheia 39% → sem scheme 43% →
  **scheme +22 pp** (65%) → **post +17 pp** (82%).

### Fase 6 — só prompt (fase 1 da avaliação)

### Run 40 — `marker-calc` (statements + 2 linhas A1/C1 em texto)

- **Config:** gemma4:e4b · `marker-calc` · sem post · temp 0 · think off · n=60 · `27dc013` (limpo) · 13 min.
- **O que mudou (vs run 38):** só o prompt, +2 linhas: A1 vale se arredonda ao valor do scheme ou é a mesma grandeza
  noutra unidade (0 se difere, mesmo por potência de dez); A1 dado → todos os C1; C1 de substituição exige os números do scheme.
  Exemplos com ferro (7,9 g/cm³), fora do dataset.
- **Resultado:** acordo total **65%** (= run 38) · por parte 69% · por ponto 83% · MAE 0,50 · bias +0,03 · 0 parse failures.
- **Casos:** ✅ dens-003-a05, dens-003-a06, therm-003-a09 · ❌ dens-002-a08, therm-003-a02, therm-003-a03.
  Continua a negar A1 a 13,6 (dens-003-a01, -a09, -a10) e a não aplicar o C1 implícito (dens-001-a06, dens-003-a07).
- **Conclusão:** **neutro.** Confirma o [10]: o gemma de 4B não aplica regras de marking escritas como regra.

### Run 41 — `marker-check` (linha CHECK explícita para cada A1)

- **Config:** como a run 40 · `marker-check` · `c7559fa`.
- **O que mudou (vs run 40):** antes das notas o modelo escreve `CHECK <A1 key>: student <v> -> rounded <v> | scheme <v> | equal: yes/no`;
  "se igual: A1=1 e todos os C1=1; se não: A1=0".
- **Resultado:** acordo total **53%** · por ponto **86%** (83% na 40) · **15 parse failures** (todos `missing point <A1>`).
  Nas 45 parseadas, 71% de acordo.
- **Casos:** as CHECK estão certas (13,6 → 14 → yes; 0,14 → no). O modelo achou que a CHECK substituía a linha do A1 e omitiu-a,
  mas os totais saíram certos (dens-003-a01 3/3, dens-002-a04 2/3). Erra ainda dens-003-a06 (não converte kg/m³).
- **Conclusão:** **promissor, formato a corrigir.** A conta explícita funciona onde a regra escrita (run 40) não funcionou.
  Próxima: CHECK sem a chave do ponto e "escreva TODAS as linhas, inclusive A1".

### Run 42 — `marker-check` v2 (CHECK sem chave + "escreva TODAS as linhas") ⭐ melhor da fase 1

- **Config:** como a run 41 · `4073983` (limpo) · 15 min (15 s/resposta, +3 s pela linha CHECK).
- **O que mudou (vs run 41):** só o formato: `CHECK:` sem chave de ponto e "write EVERY row of the layout, the A1 rows too".
- **Resultado:** acordo total **70%** (65% na 38) · por parte 73% · por ponto **88%** · MAE 0,38 · bias −0,02 · **0 parse failures**.
- **Casos vs run 38:** ✅ dens-002-a02, dens-003-a01, -a05, -a07, -a09, -a10, therm-002-a04, therm-003-a09 ·
  ❌ dens-001-a09 (hesita "2.4 or 0.42": a CHECK pegou só o 2.4), dens-002-a08 (G), therm-003-a02, -a03, -a04.
- **Por que as therm-003:** a questão não tem A1, mas o modelo escreve uma CHECK inventada
  ("student 0 | scheme 1 | equal: no") e zera os pontos.
- **Conclusão:** **melhorou** +5 pp. Fazer a conta à vista funciona; enunciar a regra (run 40) não. Ainda falta converter
  kg/m³ (dens-003-a06) e o C1 implícito com fórmula errada (dens-001-a06, G).

### Run 44 — `marker-check` v3 (CHECK só com A1; "x or y" não é igual) ⭐ melhor da fase 1

- **Config:** perfil `check` · `a21022b` (limpo) · 17 min. A run 43 (mesma config) foi cortada na resposta 45 (PC desligado), sem score.
- **O que mudou (vs run 42):** 2 frases na instrução da CHECK: "só se o scheme tem A1" e "dois valores finais diferentes não são iguais".
- **Resultado:** acordo total **75%** · por parte 77% · por ponto 88% · MAE 0,35 · bias +0,05 · 0 parse failures.
- **Casos vs run 42:** ✅ dens-001-a09 (`2.4 or 0.42 … equal: no`), therm-001-a07, therm-003-a02, -a03, -a04 ·
  ❌ dens-002-a09 (C1 de substituição com números errados), therm-002-a04 (G, keyword stuffing, oscila entre runs).
- **Nota:** a therm-003 ainda escreve CHECK (a linha está fixa no layout), mas agora "0 | 0", inofensiva.
- **Restam no cálculo:** dens-003-a06 (`13600 kg/m³ -> 13600 kg/m³ | equal: no`: não converte) e dens-001-a06
  (CHECK `equal: yes`, mas C1 = 0: a consequência numa frase à parte não pega).

### Run 45 — `marker-check` v4 (conversão de unidade + consequência na linha CHECK)

- **Config:** perfil `check` · `bc8f314` (limpo) · 17 min.
- **O que mudou (vs run 44):** a CHECK ganhou `-> in scheme unit <v>` e `-> A1 = <1/0>, every C1 = 1 if yes`.
- **Resultado:** acordo total **67%** (75% na 44) · por ponto 86% · 0 parse failures.
- **Casos vs run 44:** ✅ dens-003-a06 (converte 13600 kg/m³ → 13,6), therm-002-a04 (G) ·
  ❌ dens-003-a01, -a05, -a07, therm-001-a04, -a05, therm-003-a03, -a06.
- **Por quê:** o passo "in scheme unit" virou "corrigir para o valor do scheme" (`89 -> 8.9 | equal: yes`, `0.14 -> 14 | equal: yes`);
  na linha mais longa o modelo perde o fio (`13.6 -> 14 | equal: no`); `every C1 = 0` contamina as therm.
  dens-001-a06 continua com C1 = 0 mesmo com `every C1 = 1` escrito.
- **Conclusão:** **piorou. Revertido para a v3.** A CHECK tem de ser curta; um modelo de 4B não aguenta um raciocínio de 4 passos numa linha.

### Run 46 — `marker-subst` (check v3 + linha SUBST quando o A1 não bate)

- **Config:** perfil `subst` · `1214f0c` (limpo) · 14 min.
- **O que mudou (vs run 44):** quando `equal: no`, o modelo escreve `SUBST: student <números> | scheme <números> | same: yes/no`;
  o C1 de substituição só vale com os mesmos números.
- **Resultado:** acordo total **57%** (75% na 44) · por ponto 80% · MAE 0,63 · bias **+0,21** · 3 parse failures.
- **Casos vs run 44:** ✅ dens-002-a09, therm-003-a05 · ❌ 13, a maioria **therm** (sem CHECK nem SUBST: o texto extra deixou
  o modelo mais generoso nos B1) e dens-001-a09 (`2.4 or 0.42 … equal: yes` outra vez).
- **A SUBST em si:** acerta muitas comparações, mas o modelo não as segue (dens-003-a08 `same: no` e C1 = 1) e erra
  outras (dens-001-a10 `0.984 | 98.4 | same: yes`). Em 3 respostas copiou o `SUBST (only if not equal)` do template e falhou o parse.
- **Conclusão:** **piorou. Descartado; o `marker-check` v3 continua o melhor (75%).**
  Lição: com temp 0, uma frase sobre cálculo mexe nas notas das explicações. O prompt é muito sensível,
  por isso diferenças de ±5 pp entre variantes estão perto do ruído.

---

## Correções ao diário anterior (feitas ao reorganizar run a run)

- Run 9: o diário dizia "6 discordâncias"; são **3 de total** + 4 só de ponto.
- Run 16 usou o `numeric` **novo** (commit `e172c4c`), não o antigo; a comparação justa com o compact é a run 21, não a 13.
- Fase 3 (compact): o diário dizia "nenhuma nova discordância"; no compact há 1 (dens-002-a08, grey). No points, de fato nenhuma.
- Run 406 (`marker-full` + think, 10/10 cortadas) não estava registrada.

## Mudanças sem run (infraestrutura, 2026-11-11)

- **Perfis em `profiles.toml`:** CLI `--profile` + overrides; perfil, temperatura, num_ctx, think e prompt completo gravados na run.
- **M4 backend do tutor:** escada de pistas (tentativa 1→nível 0 … 4+/reveal→3), leak check determinístico
  (valor final A1 com nível<3; n-grama de 6 palavras do scheme; linha "MARK SCHEME") com 1 regeneração e fallback,
  streaming NDJSON, teste de contrato (nenhuma rota do aluno devolve scheme). Smoke real: o leak check pegou um
  vazamento ao vivo e a regeneração entregou feedback limpo.
- **M5 UI do aluno:** JS puro, streaming, marks ocultas até o nível 3. Fórmulas vêm com LaTeX cru.
- Tutor/painel/UI saíram do escopo na Fase 2 (não entram na nota); código preservado na tag `v0-tutor-completo`.
- Higiene: não usar schemes de questões avaliadas como exemplos few-shot.

## Decisão: fase 1 só com prompt (2026-12-09)

- Tooling (regras determinísticas do `post.py`) é considerado cheating na primeira fase: o marking tem de vir
  todo do prompt. `post` saiu dos perfis `points` e `statements`.
- Linha de base honesta da fase 1: **run 38 (statements sem post) = 65%**, não os 82% da run 35.
  Os +17 pp do post só contam na fase 2. Ganhos agora têm de vir do prompt (ex.: pôr as convenções
  numeric/implied/sum em texto no prompt).

## Novo objetivo: modelos pequenos + tooling (2026-12-16)

O objetivo mudou: maximizar o desempenho do tutor com um modelo pequeno (Gemma 4B)
e permitir tooling em código. O Marking Lab local é apenas uma cópia de referência;
o código e os dados do servidor ficam fora do escopo de alteração. Neste primeiro
passo, os testes usam apenas runs e snapshots já salvos. Toda a implementação fica
em `tutor-cambridge`.

### Baseline Gemma — run 1209 (dataset v2)

- **Config:** `gemma4:e4b` · `marker-check` · sem post · temp 0 · think off · n=60.
- **Lab:** acordo total 65,0% · por linha 80,7% · por ponto 88,8% · MAE 0,559 · bias +0,356 · 1 parse failure.
- **Divisão do score original:** claros 74,5% (n=47); grey 30,8% (n=13). A maior oportunidade continua sendo julgamento de respostas explicativas/ambíguas.
- Esta run usa dataset v2 e questões diferentes das runs v1; não comparar os 65% diretamente com os 75% da run 44 como se fosse uma regressão do modelo.
- O snapshot público `data/online-v2.json` não preserva os rótulos grey: o replay offline não pode reproduzir com segurança essa divisão.
- Análise por clear/grey, questão, parte, código de ponto e exemplos: [`run-1209-error-analysis.md`](./run-1209-error-analysis.md).

### Replay offline das regras existentes

Criado `harness.evaluate`, que compara `model_parsed` da run salva com o
pós-processamento aplicado localmente contra `data/online-v2.json`. Não chama
Ollama nem o Marking Lab; a baseline reproduz as métricas overall da run 1209.

| Regras                               |    Acordo total |       Por linha |       Por ponto | Alterações principais                                              |
| ------------------------------------ | --------------: | --------------: | --------------: | -------------------------------------------------------------------- |
| nenhuma (baseline)                   |           65,0% |           80,7% |           88,8% | —                                                                   |
| `numeric`                          |           65,0% |           81,3% |           89,1% | reconhece`2900 J` como A1 alternativo em `work-101-a05`          |
| `a1check`                          |           65,0% |           80,7% |           88,8% | nenhuma                                                              |
| `ecf`                              |           65,0% |           82,7% |           90,4% | recupera pontos ECF em`work-101-a03`, -a05 e -a07                  |
| `numeric,ecf,implied,sum`          | **66,7%** | **83,3%** | **90,6%** | corrige dois totais clear; um total grey exato deixa de coincidir    |
| `numeric,conflict,ecf,implied,sum` | **66,7%** | **83,3%** | **90,9%** | remove A1 contraditório em`work-101-a10`; n=60                    |
| `subst`                            |           65,0% |           80,7% |           88,6% | remove C1 de`dens-102-a04`                                         |
| todas, incluindo`subst`            |           65,0% |           82,7% |           90,4% | o ganho clear de ECF é anulado no total pela regressão de`subst` |

O caso `work-101-a07` merece atenção: o ECF é correto por ponto, mas o modelo
já tinha sobre-marcado a parte (a), então restaurar (b) transforma um total
exato em 5 vs 3. No combinado sem `subst`, clear sobe de 74,5% (35/47) para
78,7% (37/47); grey cai de 30,8% (4/13) para 23,1% (3/13). O controle
`dens-003-a08` continua sem resgate por ECF.

Decisão: o perfil `[gemma]` passa a usar `numeric,ecf,implied,sum`, que melhora
acordo total e por ponto neste replay. `subst` continua fora: o erro
`dens-102-a04` (0,045 copiado como 0,45) é ambíguo e a regra piora o resultado.
Os dados clear/grey são do score original; o snapshot local não preserva os
rótulos grey.

### Prompt explícito vs. regra determinística de contradição

Uma comparação controlada no Gemma (`marker-check`, temp 0, think off) trocou
somente a frase genérica sobre contradições por uma instrução mais explícita.
Em seis respostas `open` marcadas como hedging, nenhuma nota mudou: acordo
total 33,3%, por linha 73,3% e por ponto 79,5%, antes e depois. A mudança de
prompt foi descartada.

Um protótipo determinístico para B1, baseado em pares de palavras opostas,
identificou as duas marcas indevidas de `therm-101-a08`, mas também removeu a
marca válida de “warm air rises”: não distinguiu os sujeitos das duas ideias.
O protótipo foi descartado. Não ativar um filtro lexical de contradição sem
resolver a referência ao sujeito e validar falsos positivos em outros casos.

Como alternativa de tooling, `harness.post` ganhou a regra `conflict`: remove
o A1 quando respostas numéricas explicitamente ligadas por `or` terminam em
valores finais diferentes e comparáveis. No replay completo da run 1209,
adicionar a regra a `numeric,ecf,implied,sum` manteve acordo total em 66,7% e
por linha em 83,3%, e elevou acordo por ponto de 90,6% para 90,9%. O único caso
afetado foi `work-101-a10` (2880 J ou 7200 J): o A1 indevido foi removido,
diminuindo o erro total da resposta de 3 para 2 marcas, mas sem tornar seu
total correto. O perfil `[gemma]` inclui `conflict`; o resultado é promissor,
mas ainda baseado em um caso e precisa de validação em outro snapshot.

### Prompt experimental B1 com evidência citada

Criada a variante `marker-b1-evidence`, que exige uma citação literal da
resposta do aluno para cada B1. O teste usou 17 respostas `open` com
discordância B1 e cinco controles sem discordância B1, todas da run 1209
(22 respostas, 108 pontos B1). A comparação aplicou as mesmas regras locais
`numeric,conflict,ecf,implied,sum` à baseline e ao novo output.

| Métrica na amostra focada |       Baseline |     Evidência |
| -------------------------- | -------------: | -------------: |
| Totais exatos              |   8/22 (36,4%) |   9/22 (40,9%) |
| Pontos B1 exatos           | 83/108 (76,9%) | 84/108 (77,8%) |
| Falhas de parse            |           0/22 |           1/22 |
| Controles com total exato  |            5/5 |            5/5 |

O total de `dens-102-a03` foi corrigido (6 → 5, referência 5). A variante
também melhorou algumas decisões B1, mas a mudança líquida foi de apenas um
ponto em 108. Em `therm-101-a08`, o modelo devolveu os totais e todas as linhas
de evidência, mas omitiu as linhas de marcas por ponto; o parser rejeitou
corretamente a resposta. Em outros casos, a presença de uma citação não evitou
sobre-marcas quando a evidência era só uma palavra ou não satisfazia o critério
(por exemplo, uma causa não explicada).

Decisão: manter o prompt como variante experimental, sem ativá-lo no perfil.
O pequeno ganho nesta amostra direcionada não justifica a falha de formato nem
é suficiente para inferir progresso geral rumo aos 80%. Próxima iteração deve
priorizar preservar o layout e exigir evidência semanticamente suficiente; a
avaliação continua limitada ao split `open`.

### Validação live no Marking Lab local

Com o servidor local disponível, rodei a variante em todas as 10 respostas
`open` de `therm-101`, dataset v2, Gemma 4B, temp 0 e as mesmas regras de
pós-processamento. A run local **59** completou o ciclo criar → buscar → marcar
→ enviar → fechar → score; resultados e outputs estão em
[`runs/0059.json`](../runs/0059.json).

Comparação com os outputs salvos da run 1209 para os mesmos IDs, reaplicando
`numeric,conflict,ecf,implied,sum`:

| Métrica         | Baseline run 1209 | Evidência, run local 59 |
| ---------------- | ----------------: | -----------------------: |
| Acordo total     |        6/10 (60%) |               5/10 (50%) |
| Acordo por parte |       15/20 (75%) |              13/20 (65%) |
| Acordo por ponto |     40/45 (88,9%) |              34/40 (85%) |
| Falhas de parse  |              1/10 |                     2/10 |

`therm-101-a08`, o modelo omitiu as linhas de marcas por ponto e o parser
rejeitou a saída; em ambos, escreveu apenas totais e linhas de evidência. A
variante fica desativada. A chave correta do Lab local foi lida apenas em
memória de `marking-lab-server/local-keys.txt`; não alterei `.env` nem o código
do servidor.

### Run 1315 — Gemma 4B via LiteLLM no Lab online (2026-12-16)

- **Config:** `litellm/gemma4-e4b` · `marker-check` ·
  `numeric,conflict,ecf,implied,sum` · temp 0 · think off · max tokens 1024 ·
  concorrência 1 · split `open` · dataset v4 · n=30.
- **O que mudou:** execução do setup Gemma ativo através do alias LiteLLM,
  contra o servidor online. O endpoint disponibilizou 30 respostas: 10 cada
  de `elec-101-v4`, `moti-101-v4` e `radi-101-v4` (não 60).
- **Resultado:** acordo total **53,3% (16/30)** · por parte 71,1% · por ponto
  85,7% · MAE 0,655 · bias +0,172 · 1 falha de parse · 1,8 s/resposta ·
  74,5 tok/s. Acordo total por questão: eletricidade 60%, movimento 40%,
  radiação 60%.
- **Falha de parse:** `moti-101-c02-v4`, por omitir `MARK c:`.
- **Conclusão:** LiteLLM e o alias `gemma4-e4b` funcionam de ponta a ponta. O
  score é abaixo do resultado v2 do perfil Gemma, mas as questões e o dataset
  são diferentes; não é uma comparação pareada nem evidência de regressão.
  Guardar a run [1315](../runs/1315.json) como baseline v4 antes de ajustar o
  prompt ou as regras neste dataset.

### Runs 1347, 1349 e 1350 — `a1check` com validação de unidades

- **Run 1347:** acrescentar `a1check` ao pós-processamento da 1315, mantendo
  prompt, modelo e dataset. Resultado idêntico à baseline: **53,3% (16/30)**,
  por parte 71,1%, por ponto 85,7%, MAE 0,655, bias +0,172 e 1 falha de parse.
  A regra não alterou nenhuma resposta: a verificação de fallback aceitava
  qualquer ocorrência numérica, mesmo com unidade incompatível.
- **Correção:** o `a1check` agora valida cada valor escrito contra a unidade do
  scheme; conversões compatíveis continuam aceites, mas `24 V` não satisfaz
  `24 Ω`. Incluído teste para unidade incompatível e valor sem unidade.
- **Run 1349:** replay dos mesmos outputs crus da 1347, com o `a1check`
  corrigido; não houve novas chamadas ao modelo. **60,0% (18/30)** · por parte
  73,3% · por ponto 86,7% · MAE 0,586 · bias +0,103 · 1 falha de parse.
  Recuperou `elec-101-c06-v4` (A1 com unidade errada) e
  `moti-101-c07-v4` (unidade `m/s` em vez de `m/s²`), sem perder acordos.
- **Run 1350:** execução nova do Gemma, mesma configuração corrigida. Repetiu
  **60,0% (18/30)** e todas as métricas da 1349; os mesmos dois casos passaram
  a acordo, sem acordos perdidos. Manteve 1 falha de parse
  (`moti-101-c02-v4`). Tempo total 330,9 s; `elec-101-c08-v4` levou 224,2 s,
  uma latência atípica a investigar separadamente.
- **Conclusão:** o ganho de **+6,7 pp** contra a baseline v4 repetiu-se numa run
  com geração nova e no replay controlado. `a1check` com verificação de
  unidades é a melhor configuração medida neste dataset até agora. Ver
  [1347](../runs/1347.json), [1349](../runs/1349.json) e
  [1350](../runs/1350.json).

### Run 1356 — `marker-statements` + post no v4 online

- **Config:** `litellm/gemma4-e4b` · `marker-statements` ·
  `numeric,conflict,a1check,ecf,implied,sum` · temp 0 · split `open` · n=30.
  Só o prompt mudou em relação à run 1350.
- **Resultado:** acordo total **53,3% (16/30)** · por parte 70,0% · por ponto
  87,3% · MAE 0,667 · bias -0,074 · 3 falhas de parse.
- **Comparação com 1350 (`marker-check` + o mesmo post):** -6,7 pp de acordo
  total, por parte -3,3 pp, por ponto +0,6 pp e duas falhas de parse adicionais.
  `elec-101-c06-v4` e `moti-101-c07-v4` continuam recuperadas pelo `a1check`,
  mas `radi-101-c08-v4` perdeu acordo. As falhas de parse são
  `moti-101-c02-v4`, `moti-101-c03-v4` e `moti-101-c05-v4`
  (ausente `MARK c:`).
- **Conclusão:** `marker-statements` com post não supera `marker-check` neste
  conjunto; manter `marker-check` como melhor setup medido. Ver
  [1356](../runs/1356.json).

### Runs 1368 e 1373 — comparação de prompts no v6 online

- **Dataset:** v6, split `open`, 56 respostas. Ambos os runs usaram
  `litellm/gemma4-e4b`, temp 0 e
  `numeric,conflict,a1check,ecf,implied,sum`.
- **Run 1368 (`marker-check`):** o prompt inclui instruções reforçadas para
  agrupar todos os CHECKs antes do layout e copiar todas as linhas numeradas
  e totais MARK, inclusive quando a nota é zero. **55,4% (31/56)** de acordo
  total · por linha 74,4% · por ponto 86,5% · MAE 0,625 · bias +0,232 ·
  0 falhas de parse.
- **Run 1373 (`marker-statements`):** **62,5% (35/56)** · por linha 76,0% ·
  por ponto 87,1% · MAE 0,500 · bias +0,071 · 0 falhas de parse.
- **Comparação:** mesmos IDs de resposta; `marker-statements` obteve +4
  respostas em acordo total (+7,1 pp) e melhorou também linha, ponto, MAE e
  bias. A comparação é do setup efetivamente testado: o `marker-check` recebeu
  as instruções adicionais de formato; `marker-statements` manteve seu template.
- **Conclusão:** no primeiro teste v6, `marker-statements` + post supera o
  `marker-check` reforçado. A run 1361 foi interrompida durante a troca do
  dataset (23 respostas do v4, sem score) e não entra na comparação. Ver
  [1368](../runs/1368.json) e [1373](../runs/1373.json).

### Runs 1378 e 1383 — precisão B1 no v6

- **Run 1378:** `marker-statements` com uma instrução adicional para respeitar
  exclusões explícitas do scheme e não inferir qualificadores ausentes.
  **64,3% (36/56)** de acordo total · por linha 75,2% · por ponto 86,8% ·
  MAE 0,446 · bias +0,018 · 0 parse failures. Contra 1373, ganhou 1 resposta
  em acordo total e corrigiu `dens-102-p02` e `spac-001-p02`, mas perdeu
  `magn-001-p02`; a concordância por ponto caiu 0,3 pp. Sobre-notas B1
  diminuíram de 19 para 16, mas continuam numerosas.
- **Run 1383:** variante `marker-b1-evidence`, exigindo uma citação exata para
  cada B1. **58,9% (33/56)** · por linha 76,0% · por ponto 89,4% · MAE 0,500 ·
  bias +0,278 · 2 falhas de parse (`therm-001-p02`, `therm-101-p02`) ·
  296,6 s. O maior acordo por ponto não se traduziu em mais totais corretos;
  os outputs continuaram a sobre-marcar alguns pontos e a citação aumentou
  custo e fragilidade de formato.
- **Conclusão:** manter `marker-statements` com a instrução de exclusões como
  melhor resultado total observado no v6, mas o ganho sobre a 1373 é de apenas
  1/56 e precisa de repetição. Não ativar `marker-b1-evidence` como padrão:
  melhorou acordo por ponto, mas piorou acordo total e teve parse failures.
  Próxima oportunidade: reduzir sobre-notas B1 com critérios explícitos sem
  obrigar linhas extras de evidência. Ver [1378](../runs/1378.json) e
  [1383](../runs/1383.json).

---

*Próximas runs entram no fim do "Registro run a run", com a comparação run vs. run e os casos que viraram.*
