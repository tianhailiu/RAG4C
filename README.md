# rag4c - consistency checking of requirement documents

RAG4C checks natural-language requirement documents for consistency. An LLM
(through GraphRAG) extracts the systems, observable occurrences, requirements
and stated relations of each document; deterministic stages then align them
across documents, normalise units, add the relations implied by units and by
the system's composition, and check the result with Z3. A conflict is reported
with the requirements and assumptions that cause it (a minimal unsatisfiable
core). The approach is described in `docs/design/units-and-implicit-relations.md`.

Input assumption: the documents are unambiguous (each statement has one
reading); one of them is a system description with the system's parts
(`alignment.system_descriptions`), and a glossary defines the terms the
documents use (`alignment.glossaries`; optional). Both are read by GraphRAG
like the other files; the glossary's records only define terms, so
occurrences of the same term are merged and cited as `GLOSS-...` in conflicts.

## Pipeline Stages

Each stage writes its output under the output directory:

1. **cleaning** (`01_cleaned/`): normalises the input text files.
2. **vectorization** (`02_vector_space.json`, GraphRAG output): extracts
   entities and relationships with the prompt in `prompts/extract_graph.txt`,
   keeping GraphRAG's raw (unmerged) snapshot.
3. **graph_reading** (`03_*.json`): observable occurrences, the system
   structure, requirements and stated relations, each with its source
   sentence; formulas are parsed and their names resolved.
4. **units** (`04_units.json`): units, kinds of quantity and dimensions; the
   dimension of an occurrence without a unit is inferred from the formulas.
5. **alignment** (`05_alignment.json`): maps systems to the system
   description and groups occurrences that denote the same quantity
   (embeddings plus must-link and cannot-link rules).
6. **constraints** (`06_constraints.json`): solver variables and all literals
   in exact SI.
7. **relations** (`07_relations.json`): stated relations plus the implied
   ones: aggregation over identical parts, composition of extensive
   quantities over the parts list, definitional relations of ISO 80000.
8. **smt_check** (`08_smt/`): Z3 checks per scenario; minimal cores, the
   source of each core label, and a witness in the units as written.

Optional: **visualization** (`09_visualization/`) draws GraphRAG's merged graph
as a PlantUML class diagram (it uses the public PlantUML server).

## Installation

### Prerequisites

- Python 3.11 or 3.12. GraphRAG 3.3.0 requires Python below 3.14.
- [Poetry](https://python-poetry.org/docs/#installation) (recommended) or pip

### Using Poetry

```bash
git clone <repository-url>
cd rag4c
poetry install
```

### Using pip

```bash
pip install -e .
```

## Configuration

RAG4C requires API credentials for GraphRAG and semantic embeddings.

1. Copy the example configuration:
   ```bash
   cp config.example.yaml config.yaml
   ```
2. Set `OPENAI_API_KEY` in your environment. The example uses GPT-6.2 Sol for GraphRAG and `text-embedding-3-small` for embeddings. `configs/gpt-6-luna.yaml` is the same with the cheaper GPT-6 Luna.
3. Adjust pipeline settings or provider details in your local `config.yaml` as needed. Git ignores this file.

## Usage

1. Prepare your input text files in a directory (default: `input/`).
2. Run the pipeline:

```bash
rag4c run -i input -o output -c config.yaml
```

Artifacts will be written to the specified output directory. Its existing
contents are removed at the start of each run so artifacts cannot be mixed
with results from an earlier run.

The terminal summary, `00_pipeline_status.json`, and the consistency report
(`08_smt/report.txt`) include estimated API token costs in USD. RAG4C uses published OpenAI Standard
rates for supported models and reports a known subtotal when it cannot price
every response. [OpenAI API pricing](https://developers.openai.com/api/docs/pricing)

## Related Publications

```bibtex
@inproceedings{liu2026observable,
  author    = {Liu, Tianhai and Tyszberowicz, Shmuel and Beckert, Bernhard},
  title     = {Observable Consistency Checking across Requirements and Models},
  booktitle = {Proceedings of the 21st International Conference on Evaluation of Novel Approaches to Software Engineering (ENASE)},
  year      = {2026},
  volume    = {1},
  pages     = {50--63},
  publisher = {SciTePress},
  doi       = {10.5220/0014719400004015},
  note      = {Best Paper Award}
}

@unpublished{liu-semantic-consistency,
  author = {Liu, Tianhai and Tyszberowicz, Shmuel and Beckert, Bernhard},
  title  = {Semantic Consistency Analysis of Heterogeneous Engineering Artefacts},
  note   = {Accepted for publication in Springer's Communications in Computer and Information Science (CCIS). Extended version of the ENASE 2026 paper. Expected publication on 4 March 2027}
}
```

## Reproducing Paper Results

The ENASE evaluation archive includes the benchmark datasets, intermediate outputs, final metrics, and the scripts used for the published tables and figures. Use the data and scripts from the same archive when reproducing those results. [RAG4C evaluation archive on Zenodo](https://doi.org/10.5281/zenodo.18351040)

To run the current pipeline on the included synthetic datasets:

```bash
rag4c run -i evaluation/datasets/synthetic -o output_synthetic -c config.yaml
```

## Project Structure

- `src/rag4c/pipeline/stages/`: Implementation of each pipeline stage.
- `src/rag4c/rag4c_cli.py`: CLI entry point and command definitions.
- `config.example.yaml`: Template for the local pipeline configuration.
- `evaluation/datasets/synthetic/`: Synthetic requirements used in the evaluation.
- `scripts/`: Supporting scripts for validation and benchmarking.
