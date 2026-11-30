# Contrato del proyecto TLP02-2026, Fase 2

Este documento fija las decisiones y las interfaces entre las partes de la Fase 2. Si algo de aquí cambia, se acuerda en el grupo antes de tocar código. El contrato de la Fase 1 (`CONTRATO.md`) queda como estaba: esa fase ya se entregó.

## 0. Punto de partida

La Fase 2 es el parser para un subconjunto del español y su comparación con herramientas de NLP y con un LLM. Vale 70% del proyecto y se entrega con informe y código, más una defensa ante el docente.

De la Fase 1 se reutilizan `Token`, `Node`, `LexicalError`, `SyntacticError`, la visualización con NLTK, el verificador LL(1) y la forma de escribir el parser: un método por no terminal, sin backtracking.

No hay analizador semántico. El enunciado lo recomienda para la concordancia, pero no lo exige; la concordancia va dentro de la gramática (sección 5).

## 1. Referencias del PDF

| Código | Objetivo |
|---|---|
| O1 | Parser propio para un subconjunto del español, con árboles visuales |
| O2 | Evaluar cuantitativamente el parser frente a herramientas de NLP |
| O3 | Medir si un LLM sigue reglas gramaticales formales cuando se le dan en el prompt |
| O4 | Hallazgos respaldados con datos, no con impresiones |

| Código | Actividad |
|---|---|
| A1 | Definir la CFG del español: SVO, modificadores, dos tiempos verbales, concordancia y vocabulario |
| A2 | Implementar el parser y la visualización de los árboles |
| A3 | Set de prueba de al menos 60 oraciones en tres niveles, con la salida esperada |
| A4 | Procesar el set con dos herramientas de NLP |
| A5 | Métricas: precisión, recall, tasa de rechazo correcto y clasificación de errores, en tablas y gráficas |
| A6 | Experimento con el LLM: si respeta las reglas, en qué acierta y falla, y zero-shot frente a few-shot |
| A7 | Analizar robustez, ambigüedad, escalabilidad, costo computacional y aplicabilidad de cada enfoque |

| Código | Entregable |
|---|---|
| E1 | Informe de 7 a 10 páginas |
| E2 | Código del parser, la visualización, el set de prueba, el script de comparación y los prompts con sus logs, en el repositorio, con un README que explique cómo reproducir los experimentos |
| E3 | Defensa ante el docente: cada quien explica su parte y corre los comandos que reproducen sus resultados |

## 2. Decisiones

| # | Tema | Decisión |
|---|---|---|
| 1 | Tipo de parser | Descendente recursivo sin backtracking sobre una gramática LL(1), igual que en la Fase 1. "LL(1)" es la propiedad de la gramática; "descendente recursivo" es cómo se implementa: un método por no terminal |
| 2 | Ambigüedad | La gramática del parser tiene un solo conflicto aceptado, `M[NpTail, PREP]`: una frase preposicional se pega al sustantivo más cercano, la misma decisión que el else colgante de la Fase 1. La ambigüedad del español se demuestra aparte, con la gramática natural (sección 5) |
| 3 | Concordancia | Dentro de la gramática, duplicando no terminales: número entre sujeto y verbo, y género y número entre determinante, sustantivo y adjetivos. No hay analizador semántico |
| 4 | Lexer | Parte la oración en palabras y busca cada una en el lexicón (sección 4). Una palabra que no está en el lexicón es un error léxico |
| 5 | Vocabulario | 98 palabras sin ambigüedad de categoría: cada palabra tiene un solo tipo de token. Sin contracciones (`del`, `al`), sin pronombres y sin adjetivos que no cambian de género (`grande`) |
| 6 | Tiempos verbales | Presente y pretérito indefinido (`come`, `comió`). La gramática no los distingue; el tiempo es un rasgo del lexicón |
| 7 | Árbol | Parse tree, igual que en la Fase 1, dibujado con `nltk.Tree` reutilizando `minicpp/visualization.py` |
| 8 | Set de prueba | Cada oración lleva dos etiquetas: si es español correcto (`spanish_ok`) y si la cubre la gramática (`in_grammar`). Las métricas se calculan contra las dos (sección 9) |
| 9 | Qué se compara | Tarea A: aceptar o rechazar. Tarea B: categoría gramatical (UPOS) de cada palabra. Tarea C: dónde se pega la frase preposicional en las oraciones ambiguas |
| 10 | Herramientas de NLP | spaCy con `es_core_news_md` y BETO ajustado para categorías, de HuggingFace (sección 10) |
| 11 | LLM | Claude Haiku 5.5 por la API de Anthropic, con respuesta en JSON. El modelo no acepta el parámetro de temperatura, así que cada oración se manda 3 veces y gana la mayoría (sección 11) |
| 12 | Defensa | El parser corre sin internet. Los resultados de spaCy, HuggingFace y el LLM se muestran desde los archivos ya guardados, y las métricas se recalculan con `uv run python -m experiments.metrics` |
| 13 | Idioma | Igual que en la Fase 1: código en inglés; documentación, datos del español, prompts y mensajes al usuario en español (sección 3) |
| 14 | Git y entorno | Igual que en la Fase 1: uv, PR a `develop`, Conventional Commits (sección 13) |

### Decisiones que salen de la gramática

- **Estructura cubierta.** Sujeto, verbo, objeto opcional, un adverbio opcional después del objeto y frases preposicionales al final. El sujeto y el objeto siempre llevan determinante (`los niños comieron manzanas` queda fuera).
- **Orden fijo.** El adverbio va después del objeto. `el niño come rápidamente una manzana` queda fuera.
- **Punto final opcional.** `el perro duerme` y `el perro duerme.` son válidas.
- **Sin coma ni otros signos.** Cualquier otro signo es un error léxico.
- **La concordancia de tiempo no existe en esta gramática.** Solo se revisan género y número.

### Decisiones tomadas durante el desarrollo

| Decisión | Resultado |
|---|---|
| Modelo de HuggingFace | `mrm8488/bert-spanish-cased-finetuned-pos-16-tags` (BETO). Solo da categorías, así que solo participa en la Tarea B |
| Criterio de aceptación de spaCy | Solo una contradicción explícita de rasgos rechaza; un rasgo faltante no es error. `PROPN` cuenta como sustantivo y `AUX` como verbo. Las categorías de spaCy se usan sin traducir (sección 10) |
| Ejemplos del prompt con ejemplos | Cinco, fuera del set: tres aceptados y dos rechazados (sección 11) |
| Repeticiones por oración en el LLM | Tres, con voto de mayoría |
| Gráficas | Barras con el valor escrito, en dos versiones: pantalla e IEEE (sección 9) |
| Informe | En LaTeX con la plantilla IEEE, en `docs/informe/informe.tex` |

## 3. Idioma

| En inglés | En español |
|---|---|
| Identificadores, comentarios y docstrings | `CONTRATO_FASE2.md`, `README.md`, `docs/` e informe |
| Nombres de archivos, carpetas, ramas y commits | Oraciones del set y palabras del lexicón (son los datos del experimento) |
| Gramáticas (`.gram`, `.bnf`) y tipos de token | Prompts del LLM |
| Campos de los archivos JSONL y TSV | Mensajes de error y salida de la línea de comandos |

## 4. Lexicón y tokens

Archivo: `spanish/lexicon.tsv`, separado por tabuladores:

| Columna | Contenido | Ejemplo |
|---|---|---|
| `word` | La palabra en minúsculas, con tilde | `comió` |
| `type` | Tipo de token, que es el terminal de la gramática | `VERB_S` |
| `upos` | Categoría universal, para comparar con spaCy y HuggingFace | `VERB` |
| `lemma` | Forma base | `comer` |
| `gender` | `M`, `F` o vacío | |
| `number` | `S`, `P` o vacío | `S` |
| `tense` | `presente`, `preterito` o vacío | `preterito` |

### Tipos de token

| Tipo | Palabras | UPOS |
|---|---|---|
| `DET_MS`, `DET_FS`, `DET_MP`, `DET_FP` | `el la los las un una unos unas` | `DET` |
| `NOUN_MS`, `NOUN_FS`, `NOUN_MP`, `NOUN_FP` | `niño perro gato libro maestro árbol parque`, `niña manzana casa mesa maestra carta escuela` y sus plurales | `NOUN` |
| `ADJ_MS`, `ADJ_FS`, `ADJ_MP`, `ADJ_FP` | `pequeño rojo alto viejo nuevo blanco` en sus cuatro formas | `ADJ` |
| `VERB_S`, `VERB_P` | `comer leer escribir ver buscar correr dormir`, en presente y pretérito, tercera persona singular y plural | `VERB` |
| `ADV` | `rápidamente lentamente ayer hoy siempre temprano` | `ADV` |
| `PREP` | `en con de sobre` | `ADP` |
| `PERIOD` | `.` | `PUNCT` |
| `EOF` | Fin de la oración, lexema vacío | |

En total, 98 palabras y el punto.

### Reglas del lexer

- `tokenize(sentence: str) -> list[Token]` en `spanish/lexer.py`. Reutiliza `Token` de `minicpp/tokens.py`; la línea siempre es 1 y la columna es la posición del primer carácter de la palabra.
- Pasa todo a minúsculas y a la forma Unicode NFC antes de buscar. Respeta las tildes: `arbol` sin tilde es un error léxico.
- Separa el punto aunque vaya pegado: `manzana.` da dos tokens.
- Una palabra que no está en el lexicón lanza `LexicalError` con el mensaje `palabra fuera del vocabulario 'gatas'`.
- La lista siempre termina con `EOF`.
- Un cambio en el lexicón se revisa contra la gramática y el set, porque cambia lo que el set puede usar.

## 5. Gramática del español

Tres archivos en `grammars/`, en el mismo formato que `cpp.gram`:

| Archivo | Qué es | Producciones | ¿LL(1)? |
|---|---|---|---|
| `es.gram` | La gramática del parser, con concordancia | 35 (22 no terminales, 17 terminales) | Sí, salvo `M[NpTail, PREP]` aceptado |
| `es_base.gram` | La misma estructura sin concordancia; acepta `los niño come` | 18 (12 no terminales, 7 terminales) | Sí, salvo el mismo conflicto |
| `es_natural.gram` | La gramática como se escribiría sin pensar en LL(1), con recursión izquierda | 9 | No: 2 conflictos sin aceptar |

`es.bnf` es `es.gram` en notación de clase. Se regenera con `uv run python -m verifier grammars/es.gram --class-notation -o grammars/es.bnf`.

### Lo que demuestra cada archivo

- **La concordancia hace crecer la gramática.** Pasar de `es_base.gram` a `es.gram` lleva las producciones de 18 a 35 y los no terminales de 12 a 22, solo con género y número. `experiments/grammar_growth.py` mide el crecimiento con más rasgos: cada rasgo nuevo duplica lo que se agrega. Con rasgos finitos, la concordancia cabe en una CFG, pero la gramática crece de forma exponencial.
- **El español es ambiguo.** Con `es_natural.gram`, la oración `el maestro lee la carta en la casa` tiene dos árboles: `en la casa` puede modificar a `carta` o a `lee`. Comprobado con `nltk.ChartParser` en `experiments/ambiguity_trees.py`. Una gramática LL(1) no puede ser ambigua, así que el parser elige una lectura (la frase se pega a `carta`).
- **Lo que no cabe en ninguna CFG.** Las dependencias cruzadas, como `Juan, Ana y Luis están cansado, cansada y cansado, respectivamente`. Esto no se programa: se demuestra en el informe con el lema de bombeo, y aparece en el set como oración de nivel 3.

### Gramática del parser (`es.gram`)

```
Sentence -> Clause EndMark
Clause -> NpSing VpSing | NpPlur VpPlur
EndMark -> PERIOD | ε
NounPhrase -> NpSing | NpPlur
NpSing -> NpMS | NpFS
NpPlur -> NpMP | NpFP
NpMS -> DET_MS NOUN_MS AdjListMS NpTail
NpFS -> DET_FS NOUN_FS AdjListFS NpTail
NpMP -> DET_MP NOUN_MP AdjListMP NpTail
NpFP -> DET_FP NOUN_FP AdjListFP NpTail
AdjListMS -> ADJ_MS AdjListMS | ε
AdjListFS -> ADJ_FS AdjListFS | ε
AdjListMP -> ADJ_MP AdjListMP | ε
AdjListFP -> ADJ_FP AdjListFP | ε
NpTail -> PrepPhrase NpTail | ε
PrepPhrase -> PREP NounPhrase
VpSing -> VERB_S VpTail
VpPlur -> VERB_P VpTail
VpTail -> Object AdvOpt PpList
Object -> NounPhrase | ε
AdvOpt -> ADV | ε
PpList -> PrepPhrase PpList | ε
```

## 6. Parser y árbol

- `spanish/parser.py`, clase `SpanishParser(tokens).parse() -> Node`, con raíz `Sentence`. Reutiliza `Node` y `SyntacticError` de `minicpp`.
- Las mismas convenciones de la Fase 1: un método por no terminal en snake_case (`np_ms`, `adj_list_ms`, `np_tail`), con la producción en la primera línea del docstring, y los auxiliares `current`, `check`, `consume`, `consume_one_of`, `epsilon` y `error`.
- `np_tail` elige `PrepPhrase NpTail` siempre que ve `PREP`, y su docstring explica el conflicto, igual que `else_part` en el parser de C++.
- `spanish.analyze(sentence) -> Node` une el lexer y el parser.
- Línea de comandos: `uv run python -m spanish "el niño come una manzana" --tree`, con las mismas opciones de vista que en la Fase 1 (`--view console`, `window` u `outline`), `--tokens` y `--compact`. Imprime "Oración válida" o el error.
- `experiments/run_parser.py` corre el parser sobre todo el set y escribe `results/parser.jsonl` (sección 8).

## 7. Set de prueba

Archivo: `data/test_set.jsonl`, una oración por línea:

```json
{"id": "L2-07", "level": 2, "sentence": "el maestro lee la carta en la casa", "spanish_ok": true, "in_grammar": true, "upos": ["DET", "NOUN", "VERB", "DET", "NOUN", "ADP", "DET", "NOUN"], "ambiguous": true, "attachment": "noun", "phenomena": ["pp", "ambigua"], "note": ""}
```

| Campo | Contenido |
|---|---|
| `id` | `L` + nivel + número: `L1-01`, `L3-15` |
| `level` | 1, 2 o 3 |
| `sentence` | La oración, en minúsculas, con punto final opcional |
| `spanish_ok` | ¿Es español correcto? |
| `in_grammar` | ¿La acepta `es.gram`? Se comprueba corriendo el parser |
| `upos` | Categoría esperada de cada palabra, sin el punto. `null` si la oración no es español correcto |
| `ambiguous` | ¿Tiene más de una lectura? |
| `attachment` | Solo en las ambiguas: `noun` o `verb`, según la lectura más natural |
| `phenomena` | Etiquetas de lo que prueba la oración (lista de abajo) |
| `note` | Comentario libre, por ejemplo por qué es agramatical |

Etiquetas de `phenomena`: `svo`, `intransitiva`, `adj`, `adv`, `pp`, `preterito`, `plural`, `concordancia_numero`, `concordancia_genero`, `orden`, `ambigua`, `subordinada`, `coordinacion`, `respectivamente`, `clitico`, `contraccion`, `fuera_de_vocabulario`.

### Composición

| Nivel | Oraciones | Qué tiene |
|---|---|---|
| 1 | 20 | Oraciones simples que la gramática acepta: sujeto, verbo y a veces objeto |
| 2 | 20 | Modificadores y variaciones: adjetivos, adverbios, frases preposicionales, pretérito, plurales, y errores de concordancia |
| 3 | 20 | Fenómenos que exceden la gramática: subordinadas, coordinación, `respectivamente`, clíticos, contracciones, otro orden de palabras |

El set tiene 16 oraciones con `spanish_ok: false` (sin ellas no se puede medir la tasa de rechazo correcto), 33 con `in_grammar: true`, 44 con categorías esperadas (252 palabras) y 6 ambiguas (3 `noun` y 3 `verb`).

`tests/test_test_set.py` revisa el formato y los mínimos: que cada línea tenga todos los campos, que `upos` tenga una etiqueta por palabra y que `in_grammar` coincida con el parser.

## 8. Formato común de resultados

Cada herramienta escribe `results/<herramienta>.jsonl`, con una línea por oración del set:

```json
{"id": "L2-07", "tool": "spacy", "accepted": true, "upos": ["DET", "NOUN", "VERB", "DET", "NOUN", "ADP", "DET", "NOUN"], "attachment": "verb", "tree": null, "error": null}
```

| Campo | Contenido |
|---|---|
| `tool` | `parser`, `spacy`, `hf`, `llm_zero` o `llm_few` |
| `accepted` | `true` o `false`; `null` si la herramienta no hace esa tarea |
| `upos` | Lista de categorías, una por palabra y sin el punto; `null` si no hay salida |
| `attachment` | `noun`, `verb` o `null` |
| `tree` | El árbol en formato de corchetes (el de `nltk.Tree`), si la herramienta lo da |
| `error` | El mensaje de error del parser o del LLM, si hubo |
| `valid_tree` | Solo en los resultados del LLM: si el árbol pasa el validador (sección 11) |

Para el parser, `upos` sale del lexicón cuando acepta la oración, y es `null` cuando la rechaza.

## 9. Métricas

Script: `experiments/metrics.py`, que lee `data/test_set.jsonl`, todos los `results/*.jsonl` y los logs del LLM, y escribe `results/metrics.csv` y `results/upos_confusion.csv`. Se corre con `uv run python -m experiments.metrics`; cada corrida reescribe los archivos desde cero, y con los mismos datos da siempre los mismos números. Las gráficas las dibuja aparte `experiments/visualization.py` (abajo).

- **`results/metrics.csv`** está en formato largo, un número por fila, con las columnas `task`, `reference`, `tool`, `level`, `metric` y `value`. `level` es `total`, `1`, `2` o `3`. `reference` es `in_grammar` o `spanish_ok` en las métricas de la Tarea A que dependen de la referencia, y queda vacía en las demás.
- Las tasas van redondeadas a 3 decimales, y los conteos son enteros. Una tasa indefinida (0 entre 0) queda como celda vacía, no como 0; en las tablas se muestra como "—".
- **Sin respuesta.** Una herramienta con `null` en **todas** las oraciones de una tarea no participa en esa tarea, y la tabla lo indica. Si tiene `null` solo en **algunas**, cada una cuenta como error y se reporta la cobertura de esa tarea.
- Antes de calcular, el script revisa que cada herramienta tenga resultado para todas las oraciones del set.
- Los cálculos viven en `metrics.py` y tienen pruebas. El notebook `experiments/analysis.ipynb` muestra las tablas y las gráficas a partir de `metrics.csv`; no calcula nada por su cuenta.
- **Gráficas.** `experiments/visualization.py` lee `results/metrics.csv` y, si existen, `results/cost.csv` y `results/scaling.csv` (no recalcula nada), y dibuja 10 gráficas en dos versiones. En PNG (`docs/informe/figures/png/`, para GitHub y el notebook), grandes y con título. En PDF vectorial (`docs/informe/figures/pdf/`, para el informe en formato IEEE), al ancho exacto de una columna (3.5 pulgadas) o de la página (7.16 pulgadas), con letra de 8 puntos tipo Times y sin título, porque en IEEE el título va en el `\caption`. Las gráficas son: la Tarea A contra cada referencia, la Tarea A por nivel, las matrices de confusión contra cada referencia, la Tarea B, la Tarea C, la estabilidad del LLM entre repeticiones, el tiempo por oración (escala logarítmica) y la escalabilidad (tiempo según el largo de la oración). Las dos últimas solo se dibujan si se corrió `experiments/cost.py`. Se corre con `uv run python -m experiments.visualization`, después de `metrics.py`. Cada corrida borra las gráficas viejas y las dibuja de nuevo.
- Las gráficas son para un lector que no participó: barras con el valor escrito sobre cada barra, cada herramienta con el mismo nombre y el mismo color en todas las figuras (paleta validada para daltonismo), y cada métrica explicada en palabras.

### Tarea A: aceptar o rechazar

La clase positiva es "aceptar". Con VP, FP, VN y FN como verdaderos y falsos positivos y negativos:

$$\text{precisión} = \frac{VP}{VP + FP} \qquad \text{recall} = \frac{VP}{VP + FN} \qquad \text{rechazo correcto} = \frac{VN}{VN + FP}$$

Se calcula dos veces, contra dos referencias:

- **Contra `in_grammar`:** qué tanto sigue cada herramienta la gramática formal.
- **Contra `spanish_ok`:** qué tanto distingue el español correcto del incorrecto.

Las dos referencias no coinciden en las oraciones de nivel 3, que son español correcto pero están fuera de la gramática. Ahí se ve la diferencia entre un parser formal y una herramienta estadística.

Todo se reporta en total y por nivel. En `metrics.csv` salen los conteos (`VP`, `FP`, `VN`, `FN`), las tres tasas (`precision`, `recall`, `correct_rejection`) y la cobertura (`coverage`). Una respuesta `null` cuenta como FN si la oración debía aceptarse y como FP si debía rechazarse.

Para el LLM hay métricas propias:

- `deviation_rate`: de las oraciones correctas que están fuera de la gramática, la fracción que acepta. Muestra cuándo se guía por su conocimiento del español en vez de las reglas.
- `invalid_tree_rate`: de todas las oraciones, la fracción cuya respuesta trae un árbol que no pasa el validador (sección 11). Divide entre las oraciones, no entre los árboles.
- **Acuerdo entre repeticiones** (robustez): de las oraciones, en cuántas las 3 repeticiones dijeron lo mismo. Se calcula desde `logs/llm/` en tres campos: la decisión (`repeat_agreement`, Tarea A), las categorías (`repeat_agreement`, Tarea B) y el árbol (`repeat_agreement_tree`, Tarea A). El árbol solo cuenta las oraciones donde alguna repetición dio un árbol, y dos árboles que difieren solo en espacios cuentan como iguales. Una respuesta ilegible nunca coincide con una legible.

### Tarea B: categorías

Exactitud de UPOS por palabra, sobre las oraciones con `upos` esperado. Una herramienta sin salida para una oración cuenta como error en todas sus palabras, y se reporta aparte su cobertura (qué fracción de oraciones etiquetó). En total y por nivel:

| Métrica | Qué mide |
|---|---|
| `accuracy` | Palabras bien etiquetadas entre todas las palabras calificadas |
| `accuracy_covered` | Lo mismo, pero solo en las oraciones que la herramienta etiquetó. Separa "etiqueta mal" de "no etiqueta" |
| `coverage` | Fracción de oraciones etiquetadas |
| `length_mismatch` | Oraciones donde la herramienta dio otra cantidad de etiquetas que palabras. Cuentan como no etiquetadas: no se comparan posición por posición |

La matriz de confusión de categorías se guarda en `results/upos_confusion.csv`, con las columnas `tool`, `expected`, `predicted` y `count`, solo con las oraciones etiquetadas.

### Tarea C: ambigüedad

En las oraciones con `ambiguous: true`, cuántas veces cada herramienta pega la frase preposicional al sustantivo y cuántas al verbo, y cuántas coinciden con `attachment`. En `metrics.csv`: `noun`, `verb`, `no_answer`, `matches` y `match_rate`. `match_rate` divide entre todas las oraciones ambiguas, así que no dar respuesta cuenta como fallar.

### Clasificación de errores

`experiments/classify_errors.py` clasifica cada error de cada herramienta como falso positivo (acepta algo que debía rechazar), falso negativo (rechaza algo que debía aceptar) o error de etiquetado (categoría equivocada), con los fenómenos de la oración. Sale en `results/errors.csv`.

### Costo y escalabilidad

`experiments/cost.py` mide el tiempo por oración del parser, spaCy y BETO (mediana de 5 mediciones), el tiempo de carga y el tamaño de cada modelo, y el tiempo con oraciones de 11 a 401 palabras. Del LLM lee los tokens y estima el tiempo por llamada desde sus logs, sin llamar a la API. Escribe `results/cost.csv`, `results/scaling.csv` y `results/machine.txt`, que dice en qué máquina se midió. Los tiempos cambian un poco en cada corrida y en cada máquina.

## 10. Herramientas de NLP

Script: `experiments/run_nlp.py`, que escribe `results/spacy.jsonl` y `results/hf.jsonl`. La extracción de cada modelo y la conversión al formato común van en pasos separados, para que las pruebas trabajen con datos escritos a mano y nunca carguen un modelo.

- **spaCy** con `es_core_news_md`. Da UPOS, rasgos morfológicos (`Gender`, `Number`) y dependencias.
  - Tarea A: spaCy nunca rechaza una oración, así que se le aplica un criterio fijo. Rechaza si un determinante o un adjetivo contradice en género o número al sustantivo del que depende, o si el sujeto (`nsubj`) contradice en número a su verbo. Solo una contradicción explícita rechaza: un rasgo faltante no cuenta como error. `PROPN` cuenta como sustantivo y `AUX` como verbo.
  - Tarea B: las categorías de spaCy se usan sin traducir.
  - Tarea C: se toma la primera preposición después del verbo. Si la frase que encabeza depende de un sustantivo, la respuesta es `noun`; si depende de un verbo, `verb`. Es la misma regla que usa el validador del LLM.
- **HuggingFace**: `mrm8488/bert-spanish-cased-finetuned-pos-16-tags` (BETO ajustado para 16 categorías). No da rasgos morfológicos, así que solo participa en la Tarea B. Se le pasan las palabras ya separadas y se toma la etiqueta del primer pedazo de cada palabra. La única traducción es `CONJ` a `CCONJ`.
- Las palabras de cada herramienta se alinean con las del set, sin contar el punto final.
- El modelo de spaCy se agrega con la URL de su `.whl`, porque `spacy download` no funciona dentro de un entorno de uv. Su versión tiene que coincidir con la de spaCy.
- `torch` se instala en su versión solo para CPU, desde el índice de PyTorch configurado en `pyproject.toml`.

## 11. Experimento con el LLM

- **Modelo:** Claude Haiku 5.5 (`claude-haiku-5-5`) por la API de Anthropic (paquete `anthropic`). El identificador exacto del modelo queda guardado en cada log.
- **Clave:** en la variable de entorno `ANTHROPIC_API_KEY`, nunca en el código. `.env` va en el `.gitignore`.
- **Parámetros:** el modelo no acepta `temperature`, así que cada oración se manda 3 veces y gana la respuesta de la mayoría. El razonamiento del modelo queda activado (`thinking: adaptive`, su configuración por defecto): sin razonar, el modelo se comprometía con la decisión antes de derivar el árbol.
- **Prompts** en `prompts/`, en español:
  - `zero_shot.txt`: las 35 producciones de `es.gram`, el lexicón agrupado por tipo de token, los pasos para analizar y el formato de la respuesta.
  - `few_shot.txt`: lo mismo, más 5 ejemplos resueltos que **no** están en el set: 3 aceptados y 2 rechazados.
  - Ningún prompt dice a dónde pegar una frase preposicional ambigua: la Tarea C mide qué elige el modelo por su cuenta.
- **Respuesta pedida**, en JSON:

  ```json
  {"accepted": true, "tree": "(Sentence (Clause (NpSing ...)))", "upos": ["DET", "NOUN", "VERB"], "violated_rule": null}
  ```

- **Validador** (`experiments/llm_validator.py`): revisa que la raíz sea `Sentence`, que cada nodo use una producción de `es.gram`, que cada palabra cuelgue del tipo de token que le da el lexicón y que las hojas sean exactamente las palabras de la oración. Un árbol que no pasa el validador cuenta como desviación de las reglas aunque la respuesta `accepted` acierte.
- **Logs** en `logs/llm/<modo>.jsonl`: fecha, modelo, modo, `id` de la oración, repetición, prompt completo, respuesta cruda, uso de tokens y resultado del validador. Se suben al repositorio.
- `experiments/run_llm.py` escribe `results/llm_zero.jsonl` y `results/llm_few.jsonl` a partir de los logs. Solo llama a la API para lo que falta, y con `--offline` nunca la llama.

## 12. Formato de las pruebas

| Componente | Archivo |
|---|---|
| Gramáticas del español | `tests/test_es_grammars.py`: `es.gram` y `es_base.gram` solo tienen el conflicto aceptado, y `es_natural.gram` no es LL(1) |
| Lexer del español | `tests/test_es_lexer.py` |
| Parser del español y su línea de comandos | `tests/test_es_parser.py`, `tests/test_es_cli.py` y `tests/test_run_parser.py` |
| Set de prueba | `tests/test_test_set.py` |
| Métricas, conversión de salidas, gráficas y costo | `tests/test_metrics.py`, `tests/test_nlp_convert.py`, `tests/test_figures.py` y `tests/test_cost.py` |
| Validador del LLM | `tests/test_llm_validator.py` |

- Las pruebas nunca llaman a la API ni descargan modelos: usan respuestas guardadas o salidas de ejemplo.
- Los nombres siguen la regla de la Fase 1: empiezan con el no terminal, la regla o el tema que prueban (`test_np_tail_...`, `test_out_of_vocabulary_...`, `test_precision_...`).
- Las pruebas de la Fase 1 tienen que seguir pasando.

## 13. Estructura del repositorio

Lo nuevo de la Fase 2:

```
.
├── README.md                     cómo instalar, usar y reproducir la Fase 2
├── README_F1.md                  el README de la Fase 1
├── CONTRATO_FASE2.md
├── grammars/
│   ├── es.gram                   la gramática del parser
│   ├── es.bnf                    se genera de es.gram
│   ├── es_base.gram
│   └── es_natural.gram
├── spanish/
│   ├── __init__.py               analyze()
│   ├── __main__.py               línea de comandos
│   ├── lexicon.tsv
│   ├── lexer.py
│   └── parser.py
├── data/
│   └── test_set.jsonl
├── experiments/
│   ├── run_parser.py
│   ├── run_nlp.py                spaCy y HuggingFace
│   ├── run_llm.py
│   ├── llm_validator.py
│   ├── metrics.py
│   ├── classify_errors.py
│   ├── cost.py                   costo y escalabilidad
│   ├── visualization.py          gráficas desde results/
│   ├── ambiguity_trees.py
│   ├── grammar_growth.py
│   └── analysis.ipynb            muestra los resultados; no calcula nada
├── prompts/
├── logs/llm/
├── results/                      los genera cada script
├── docs/
│   ├── informe/                  informe.tex, informe.pdf, referencias.bib y las secciones en .md
│   │   └── figures/              png/ y pdf/ de visualization.py y los árboles de ambigüedad
│   └── fase1/                    los documentos de la Fase 1
└── tests/                        los archivos de la sección 12
```

### Entorno y Git

Igual que en la Fase 1:

- uv para todo. Las dependencias se agregan con `uv add`, y se regenera `requirements.txt` en el mismo commit.
- Todos los pull requests van a `develop`. `main` no se toca hasta la entrega.
- Una rama por parte del proyecto, con el prefijo de Conventional Commits (`feat/es-grammar`, `feat/es-parser`, `feat/test-set`, `feat/nlp-metrics`, `feat/llm`).
- Conventional Commits. Alcances: `es-grammar`, `es-lexer`, `es-parser`, `test-set`, `nlp`, `metrics`, `llm`, `report`.
- Antes de cada pull request, `uv run pytest` pasa completo.

## 14. Cierre de la Fase 2

1. **Informe.** `docs/informe/informe.tex`, en LaTeX con la plantilla IEEE, integra las secciones de `docs/informe/`. Se compila con `latexmk` desde `docs/informe/`, y el PDF queda en `docs/informe/informe.pdf`.
2. **Ensayo de la defensa:** el parser en vivo, `uv run pytest` y las métricas recalculadas desde los archivos de `results/`.
3. **Recorrido de módulos:** cada quien explica su parte al grupo y prepara 5 preguntas sobre un módulo que no es suyo.
4. **README:** cómo reproducir cada experimento, en orden.
5. Al final, `develop` se une a `main` con un pull request.
