# Disseny i estat actual d’Iqana

Aquest document descriu l’arquitectura implementada avui i separa les seves
limitacions de les possibles millores. El repte demana un workflow multi-agent
que analitzi les dades subministrades, calculi mètriques amb eines Python,
generi informes traçables, documenti les assumpcions i tingui una proposta de
migració a AWS. L’avaluació prioritza l’enginyeria del sistema per sobre de
l’encert financer de les conclusions.

## Com executar-lo

Des de l’arrel del repositori:

```bash
make setup
make test
make btc-futures
```

Per a la interfície web, instal·la les dependències del frontend amb
`make frontend-install`; després executa `make api` i `make frontend` en dos
terminals diferents. Els detalls i la configuració de proveïdor són al
[`README.md`](README.md).

## Arquitectura actual

```text
CSV → perfilat i contexter → planner → calculadora Python
                                      ↓
                           data analyst → insight generator
                                      ↓
                        critic revisa les etapes aplicables
                                      ↓
                                reporter → outputs/<run_id>/
```

El codi controla l’ordre del workflow, els límits i els reintents. Els agents
reben informació estructurada i retornen sortides validades. El planner tria
mètriques del registre; el calculador determinista és invocat per
l’orquestrador i no executa codi proposat pel model. L’analista pot demanar un
únic drill-down limitat: planner → mètriques → segona anàlisi.

Els adapters dels agents són a `src/iqana/modules/dataset/infrastructure/agents/`.
El cas d’ús i el `StepRunner` són a
`src/iqana/modules/dataset/application/analyze/`. Els models de context, pla,
mètriques i resultats són a `src/iqana/modules/dataset/domain/market.py`.

### Responsabilitats dels agents

| Agent | Responsabilitat | No fa |
|---|---|---|
| Contexter | Perfila la font, interpreta les observacions de context, defineix l’objectiu i les preguntes que les dades poden respondre. | No calcula les mètriques del pla. |
| Planner | Converteix l’objectiu en preguntes, mètriques i finestres del registre; declara què queda fora de cobertura. | No calcula valors ni inventa mètriques. |
| Data analyst | Interpreta la matriu calculada, respon l’objectiu i pot demanar el drill-down limitat. | No escriu l’informe final ni ha de produir sempre un senyal de trading. |
| Insight generator | Connecta evidències i sintetitza conclusions diferents de la lectura mètrica directa. | No recalcula mètriques ni substitueix la conclusió de l’analista. |
| Critic | Revisa context, pla, anàlisi i insights; pot rebutjar amb objeccions concretes. | No canvia directament els resultats. |
| Reporter | Redacta l’informe a partir del context, la matriu, l’anàlisi i els insights. | No ha d’afegir afirmacions noves. |

El nombre d’agents separa la comprensió de la font, la selecció de dades, la
interpretació, la síntesi, la revisió i la redacció. Les etapes són
orquestrades pel codi; això manté els càlculs i els bucles previsibles. Els
agents no fan invocacions arbitràries d’eines dins d’un bucle propi: la decisió
del planner determina el pla i l’aplicació crida el calculador.

## Fonts, registre i supòsits

El sistema admet els tres fitxers del repte:

- **Binance BTCUSDT close:** timestamps horaris d’obertura UTC; es conserva el
  darrer tancament horari disponible de cada dia. El fitxer no té OHLC, així
  que no permet calcular metxes ni màxims/mínims intradia.
- **Binance BTCUSDT quote volume:** es conserva l’última mostra horària
  disponible de cada dia. No és el volum total diari i no serveix, per si sol,
  per inferir direcció del preu.
- **Glassnode:** el perfilador cataloga les columnes numèriques i la cobertura.
  El registre només exposa camps documentats amb cobertura mínima del 50%; els
  camps desconeguts són visibles al perfil però no es poden planificar.
  `btc_mvrv_z_score` serveix d’àncora de context; les mètriques registrades
  poden provenir de diferents famílies on-chain.

Les cel·les buides són dades no disponibles, no zeros. Les fonts són
instantànies estàtiques, no feeds en temps real. La unitat i el significat de
cada camp Glassnode provenen del diccionari subministrat; els camps sense
definició no es promocionen al registre.

Els catàlegs vigents són a
`src/iqana/modules/dataset/infrastructure/metrics/metric_catalog.py` i
`csv_dataset_profiler.py`. Les mètriques de preu, volum i on-chain són
específiques de cada tipus de sèrie. Els càlculs retornen també disponibilitat,
motiu, data de referència i observacions quan pertoqui.

### Objectiu i senyal

El contexter determina l’objectiu a partir del fitxer, la cobertura i les
observacions. El planner, l’analista i l’insighter reben aquest objectiu i
n’han de respectar l’abast. `trade_signal_applicable` només s’activa quan
l’objectiu demana explícitament una direcció per a la pròxima candle i un
senyal direccional, i les dades ho poden sustentar. Una anàlisi històrica de
tendència, reversió o volatilitat no implica una predicció futura. Les dades
de volum i on-chain no es converteixen automàticament en senyals de preu.

## Revisió, errors i events

El `StepRunner` aplica fins a dos reintents després de la primera resposta
rebutjada. Les objeccions i les revisions s’associen a l’etapa que revisa el
critic. Si el critic no accepta l’etapa després dels intents, el run falla i
no arriba a generar l’informe final; l’historial conserva l’estat de fallada i
els events disponibles.

Els events es guarden a `outputs/<run_id>/run.jsonl`. Inclouen inici i
finalització del run, etapes, resultats estructurats, valors de mètriques,
revisions del critic, reintents i errors observables. La lectura del detall
retorna els events de pipeline amb l’informe en una sola consulta; el lector
condensa els events interns de step per mostrar milestones comprensibles.
No s’hi desa el raonament intern privat del model ni un dump íntegre de cada
prompt; la traça és la dels inputs/output rellevants que el workflow publica,
les decisions explícites i els esdeveniments d’execució.

En una execució reeixida, `outputs/<run_id>/` conté:

- `informe.md`: informe final;
- `matriu.json`: valors i disponibilitat de les mètriques;
- `run.jsonl`: events estructurats;
- `visor.html`: visor estàtic de l’informe.

## Tests

Els tests segueixen les capes DDD sota `tests/`: domain, application,
infrastructure i integration. Inclouen càrrega i càlculs, validació d’agents,
pipeline amb mocks, persistència de logs i events del `StepRunner` i de la
vista d’historial. S’executen amb `make test`.

## Límits i millores pendents

- Si una etapa no supera la revisió del critic, avui no es genera un informe
  parcial; el run queda marcat com a fallit i es conserven els events.
- Les crides són orquestrades pel codi; els agents no decideixen lliurement
  invocar eines Python durant una conversa agentic.
- Els reintents són limitats, però encara no hi ha represa idempotent del run,
  pressupost de tokens per run ni fallback automàtic entre proveïdors.
- El perfil Glassnode només exposa mètriques documentades i prou cobertes; es
  pot ampliar quan les definicions i unitats estiguin verificades.
- Les dades de volum són mostres horàries diàries, no totals diaris.

## Proposta de migració AWS

La migració és una proposta, no una implementació actual:

| Necessitat | Servei possible | Motiu |
|---|---|---|
| Datasets, informes i logs | S3 amb versionat | Emmagatzematge durable i desacoblament. |
| Orquestració | Step Functions | Etapes, retries i errors visibles. |
| Execució | ECS Fargate o Lambda | Execució aïllada per run o etapa. |
| Cua i fallades | SQS i DLQ | Absorbir pics i retenir execucions fallides. |
| Estat i idempotència | DynamoDB | Estat indexat per `run_id`. |
| Proveïdor LLM i secrets | Bedrock o proveïdor extern; Secrets Manager | Clau fora del codi i límits configurables. |
| Observabilitat | CloudWatch i X-Ray/OpenTelemetry | Logs, mètriques i traça distribuïda. |
| Infraestructura | CDK o Terraform | Entorn reproduïble i revisable. |

Un pas intermedi seria empaquetar el servei actual en un contenidor i moure
datasets/outputs a S3, mantenint la mateixa interfície de cas d’ús.

## Eines d’IA

El README llista les eines i el seu ús: OpenAI Agents SDK i el model configurat
per a execucions reals; el mock gateway per a desenvolupament local i tests
deterministes.
