# rag4c - AI Ontology and Constraints Generation Tool

RAG4C is an AI-powered tool for processing requirement documents through a multi-stage pipeline to extract observables, detect synonyms, generate ontologies, and validate architectural constraints. It leverages GraphRAG for deep semantic understanding of the source text.

## Pipeline Stages

The pipeline consists of the following stages:

1. **Text Cleaning**: Normalizes input text files, stripping BOM, and standardizing whitespace.
2. **Vectorization (GraphRAG)**: Processes cleaned text through GraphRAG to build a semantic vector space, extracting entities and relationships.
3. **Observable Extraction**: Identifies and extracts "observables" (system variables/states) from the GraphRAG entities.
4. **Synonym Detection**: Clusters extracted observables using various algorithms (Agglomerative, FAISS, K-Means) to identify semantically equivalent terms.
5. **Ontology Generation**: Maps synonym clusters to a unified ontology, providing a canonical representation for each term.
6. **Consistency & Equivalence (SMT)**: Translates requirements into SMT-LIB format and uses Z3 to check for logical consistency and document equivalence.
7. **Visualization**: Generates PlantUML class diagrams showing systems, their compositions, and the observables they produce or consume.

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
2. Set `OPENAI_API_KEY` in your environment. The example uses GPT-6.2 Sol for GraphRAG and `text-embedding-3-small` for embeddings.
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
include estimated API token costs in USD. RAG4C uses published OpenAI Standard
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
