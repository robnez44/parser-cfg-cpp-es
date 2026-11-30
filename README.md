# parser-cfg-cpp-es

Proyecto de Teoría de Lenguajes de Programación, UCA, ciclo 02-2026. Grupo "Chomsky vs. Transformers".

En la Fase 2 construimos un parser para un subconjunto del español, a partir de una gramática libre de contexto LL(1) que incluye la concordancia de género y número, y lo comparamos con tres enfoques de NLP sobre el mismo set de 60 oraciones:

| Herramienta | Qué es | Tareas |
|---|---|---|
| Parser (CFG) | Descendente recursivo sin backtracking sobre `grammars/es.gram` | Aceptar o rechazar, categorías y ambigüedad |
| spaCy | `es_core_news_md`, con un criterio de concordancia sobre sus dependencias | Aceptar o rechazar, categorías y ambigüedad |
| HuggingFace | BETO ajustado para categorías (`mrm8488/bert-spanish-cased-finetuned-pos-16-tags`) | Categorías |
| LLM | Claude Haiku, con la gramática en el prompt, sin ejemplos y con ejemplos | Aceptar o rechazar, categorías y ambigüedad |

Las decisiones del grupo están en [CONTRATO_FASE2.md](CONTRATO_FASE2.md). El informe está en [docs/informe/](docs/informe/). La Fase 1 (lexer, parser y analizador semántico para un subconjunto de C++) tiene su propio README: [README_F1.md](README_F1.md).

## Instalación

Usamos [uv](https://docs.astral.sh/uv/) para el entorno y las dependencias.

1. Instalar uv, una sola vez:

   - Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   - Mac o Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`

2. Clonar el repositorio y crear el entorno:

   ```
   git clone https://github.com/robnez44/parser-cfg-cpp-es.git
   cd parser-cfg-cpp-es
   uv sync
   ```

   `uv sync` instala las versiones exactas de `uv.lock`, incluido el modelo de spaCy y PyTorch para CPU. El modelo de HuggingFace (unos 440 MB) se descarga la primera vez que se corre `run_nlp`.

Para llamar a la API del LLM hace falta una clave en un archivo `.env` (`ANTHROPIC_API_KEY=...`), que no se sube al repositorio. Para reproducir los resultados no hace falta: las respuestas ya están en `logs/llm/`.

## Uso del parser

```
uv run python -m spanish "el niño come la manzana"
uv run python -m spanish --tokens "el niño come la manzana"
uv run python -m spanish --tree "el maestro lee la carta en la casa"
```

Si la oración no está en la gramática, el parser dice en qué palabra falla y qué esperaba.

## Reproducir los experimentos

En este orden. Cada script reescribe sus archivos desde cero.

| # | Comando | Qué hace | Escribe |
|---|---|---|---|
| 1 | `uv run python -m verifier grammars/es.gram` | Revisa que la gramática sea LL(1) salvo el conflicto aceptado `M[NpTail, PREP]` | (en la terminal) |
| 2 | `uv run python -m experiments.ambiguity_trees` | Los dos árboles de la oración ambigua | `docs/informe/figures/ambiguity_*.svg` |
| 3 | `uv run python -m experiments.grammar_growth` | Cuánto crece la gramática al agregar concordancia | `results/grammar_growth.md` |
| 4 | `uv run python -m experiments.run_parser` | Corre el parser sobre el set | `results/parser.jsonl` |
| 5 | `uv run python -m experiments.run_nlp` | Corre spaCy y BETO sobre el set | `results/spacy.jsonl`, `results/hf.jsonl` |
| 6 | `uv run python -m experiments.run_llm --offline` | Arma los resultados del LLM desde sus logs, sin llamar a la API | `results/llm_zero.jsonl`, `results/llm_few.jsonl` |
| 7 | `uv run python -m experiments.metrics` | Calcula todas las métricas | `results/metrics.csv`, `results/upos_confusion.csv` |
| 8 | `uv run python -m experiments.classify_errors` | Clasifica cada error por tipo y fenómeno | `results/errors.csv` |
| 9 | `uv run python -m experiments.cost` | Mide el tiempo, el tamaño y el costo de cada herramienta | `results/cost.csv`, `results/scaling.csv`, `results/machine.txt` |
| 10 | `uv run python -m experiments.visualization` | Dibuja las gráficas | `docs/informe/figures/png/` y `pdf/` |

El parser, spaCy y BETO dan la misma salida en cada corrida, y el paso 6 reconstruye exactamente las respuestas del LLM. Los tiempos del paso 9 dependen de la máquina; `results/machine.txt` dice dónde se midieron.

Los resultados se presentan en el notebook `experiments/analysis.ipynb`: abrirlo con el entorno del proyecto (`uv run jupyter lab`, o en VS Code eligiendo `.venv` como kernel) y correr todo.

## Pruebas

```
uv run pytest
```

Ninguna prueba descarga modelos ni llama a la API.

## Estructura

| Carpeta | Contenido |
|---|---|
| `grammars/` | `es.gram` (la gramática del parser), `es.bnf`, `es_base.gram` (sin concordancia) y `es_natural.gram` (sin pensar en LL(1)) |
| `spanish/` | Lexer, lexicón y parser del español, y su línea de comandos |
| `data/` | El set de prueba, `test_set.jsonl` |
| `experiments/` | Los scripts de la tabla de arriba y el notebook de análisis |
| `prompts/` y `logs/llm/` | Los prompts del LLM y todas sus respuestas |
| `results/` | Lo que escribe cada script |
| `docs/informe/` | El informe y sus figuras |
| `minicpp/`, `verifier/` | La Fase 1 y el verificador LL(1), que también se usa en la Fase 2 |
| `tests/` | Pruebas con pytest |
