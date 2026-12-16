# tutor-cambridge

Harness de **marker** para Cambridge IGCSE Physics 0625: um modelo (GLM 5.3 Flash via
LiteLLM/Together, ou local via Ollama) corrige respostas de alunos contra o mark scheme, e o **Marking Lab** dá a nota
contra a referência. Cada participante tenta a sua abordagem; o Lab é o juiz comum.

> A versão anterior (tutor socrático, painel, UI do aluno) está guardada na tag
> `v0-tutor-completo`: `git checkout v0-tutor-completo` para ver/recuperar.

## Estrutura

```
harness/
  config.py   .env + perfis (profiles.toml)
  lab.py      cliente do Marking Lab
  llm.py      chamada ao Ollama ou ao LiteLLM (`together_ai/...`) + métricas (load, prefill, tok/s, TTFT, cut-off)
  prompt.py   render do prompt + parser da resposta (mesmo layout do Lab)
  post.py     regras determinísticas da Cambridge depois do parse (numeric, implied, sum)
  evaluate.py replay e avaliação local de saídas já guardadas, sem chamar o Lab ou o modelo
  run.py      CLI: faz a run, grava runs/<id>.json, imprime o resumo
prompts/      variantes de prompt (marker-compact.txt, marker-full.txt)
profiles.toml perfis de run (modelo, prompt, think, limit...)
runs/         um JSON por run (ignorado pelo git)
tests/        testes offline (Lab e modelo falsos)
docs/         contrato do Lab, diário de experimentos
```

## Instalação

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt     # só stdlib por enquanto; o arquivo fica pronto para deps
cp .env.example .env                # ponha a chave do Lab local (../marking-lab-server/local-keys.txt)
```

## Uso

1. Suba o Lab local (outro terminal): `cd ../marking-lab-server && npm run dev`
2. Modelo: o padrão (GLM) precisa de `LITELLM_KEY` no `.env`; para os perfis locais, `ollama ps`
3. Rode:

```bash
python -m harness.run                                   # perfil [default]: GLM, todas as respostas, 8 em paralelo
python -m harness.run --limit 2 --notes "teste rápido"
python -m harness.run --question dens-001               # só uma questão
python -m harness.run --profile gemma                    # local (Ollama), 5 respostas, sem paralelo
python -m harness.run --profile qwen --notes "qwen vs gemma, mesmo prompt"
python -m harness.run --prompt marker-full --notes "prompt full vs compact"
python -m harness.run list                              # tabela comparando as runs
python -m harness.run --post numeric,implied,sum        # regras em código: SÓ na fase 2 (fase 1 = só prompt)
python -m harness.run --profile gemma --b1-consensus --answer-ids dens-102-a10,therm-101-a08
python -m harness.run replay 9 --post implied           # re-marca a run 9 sem chamar o modelo
python -m unittest discover -s tests -t .               # testes (sem Lab/Ollama)
```

Durante a run aparece uma linha por resposta (marks, segundos, tok/s, `CUT-OFF`
se bateu em `max_tokens`). No fim: acordo total / por parte / por ponto, MAE,
bias, parse failures, tempo, e cada discordância com o raciocínio da referência.
O JSON em `runs/` guarda tudo: perfil, template, prompt e resposta crua de cada
resposta, métricas e o score completo do Lab. O painel do Lab
(http://localhost:3000) também mostra as runs.

`--b1-consensus` é experimental e desligado por padrão. Com `marker-check`, gera
uma segunda previsão `marker-statements` e conserva um ponto B1 apenas se ambas
as previsões o concederem; os demais pontos vêm da primeira previsão. Se a
segunda saída falhar no parse, mantém a primeira previsão e regista a falha.
Esta opção requer o scheme e duplica aproximadamente as chamadas ao modelo.
`--answer-ids` permite selecionar IDs exatos para comparações pareadas e ignora
`--limit`; ambos os parâmetros ficam registados na run.

### Replay offline de tooling

Para comparar regras de pós-processamento em uma run já salva, sem chamar o
modelo nem criar/submeter uma run no Marking Lab:

```bash
python -m harness.evaluate \
  --run runs/1209.json \
  --dataset data/online-v2.json \
  --post numeric,a1check,subst,implied,sum
```

O relatório compara as notas originais salvas com as notas após as regras,
usando o snapshot local indicado em `--dataset`. A versão do snapshot deve
corresponder à versão da run. O snapshot público não contém classificação
confiável de casos grey; por isso o replay offline não apresenta essa divisão.

## Modelo remoto (padrão)

`together_ai/zai-org/GLM-5.3-Flash` pelo proxy LiteLLM (`LITELLM_BASE`, `LITELLM_KEY`).
Aliases listados por `GET /v1/models` podem ser usados como
`--model litellm/<model-id>`; por exemplo, `--model litellm/gemma4-e4b` envia
`gemma4-e4b` sem alterações para o proxy. A chave LiteLLM vem do `.env`.
Prompt `marker-strong` (regras Cambridge completas). O GLM sempre raciocina (não há como
desligar pelo proxy): `max_tokens = 4096`; `think`, `num_ctx` e `keep_alive` são ignorados.
`--concurrency N` só vale para modelos remotos; o Ollama roda sempre uma chamada por vez.
Os perfis de variante de prompt (`check`, `statements`...) agora herdam o GLM; para rodá-los
localmente: `--profile gemma --prompt marker-check`.

## Hardware local (MX250, 2 GB de VRAM)

Modelo local: `gemma4:e4b` (perfil `gemma`) (~10 s/resposta, ~9 tok/s depois de carregado).
O `qwen3.5:9b` (perfil `qwen`) roda 94% na CPU: ~20 s/resposta, ~4 tok/s.
O primeiro carregamento de qualquer modelo demora de 1,5 a 5 min. Por isso: `limit = 5` por padrão,
`num_ctx = 4096`, `keep_alive = 10m` (evita recarregar entre respostas) e um
modelo por vez. Modelos menores (2–4B) cabem melhor na GPU e permitem iterar
mais rápido; teste-os com `--model <tag>`.

## Higiene de experimento

- Sempre `split: "open"` (o harness fixa isso).
- **Fase 1 = só prompt.** Regras em código (`--post`, `harness/post.py`) contam como tooling/cheating;
  nenhum perfil as liga. Ficam guardadas para a fase 2.
- Uma mudança por vez (modelo **ou** prompt **ou** think), descrita em `--notes`.
- Poucas respostas = muito ruído: compare runs com o mesmo `--limit`/`--question`.
- Registre cada conclusão em `docs/experiment-log.md`.
- Lab online (`102.202.45.215`) só para a avaliação final: troque no `.env`.
