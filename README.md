# rag4c - consistency checking of requirement documents

RAG4C checks natural-language requirement documents for consistency. An LLM
(through GraphRAG) extracts the systems, observables and requirements, and
proposes the relations that the text does not write down but that must hold
(whole and parts, totals, physical laws). RAG4C checks these relations against
dimensions and the system structure, joins records that denote the same thing,
converts all values to SI exactly, and checks the result with Z3. A conflict is
reported with one minimal unsatisfiable core: the requirements, the relations
and the uncertain merges that cause it.

The input files are merged into one document with a section per file; the system
description is put in front of every text unit. The approach is described in
`docs/design/implicit-relations.md`.

## Pipeline Stages

Each stage writes its output under the output directory:

1. **cleaning** (`01_cleaned/`, `01_merged.txt`): normalises and merges the
   input text files.
2. **vectorization** (`02_vector_space.json`, GraphRAG output): extracts the
   records with the prompt in `prompts/extract_graph_implicit.txt`, keeping
   GraphRAG's raw (unmerged) snapshot.
3. **graph_reading** (`03_reading.json`): systems, observables, requirements
   and relations; formulas are parsed and their names resolved. Whatever cannot
   be read is reported.
4. **units** (`04_dimensions.json`): the dimension of every observable;
   statements with inconsistent dimensions are rejected.
5. **alignment** (`05_alignment.json`): joins systems by the embedding of name
   and definition, limited by the part-of structure; checks the relations; joins
   observables of one system, unless their dimensions differ or a relation keeps
   them apart.
6. **smt_check** (`08_smt/`): Z3 checks per scenario with one minimal core. A
   conflict that depends on an uncertain merge is reported as conditional.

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
