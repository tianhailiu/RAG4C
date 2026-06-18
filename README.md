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

- Python 3.11 or 3.12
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

RAG4C requires an OpenAI API key (or a compatible provider like DeepSeek) for GraphRAG and semantic embeddings.

1. Copy the example configuration or create a `config.yaml`:
   ```yaml
   api:
     chat_model_api_base: https://api.openai.com/v1
     chat_model_api_key: "YOUR_API_KEY"
     chat_model_name: gpt-4o
     embedding_model_api_base: https://api.openai.com/v1
     embedding_model_api_key: "YOUR_API_KEY"
     embedding_model_name: text-embedding-3-small
   ```

2. Adjust pipeline settings in `config.yaml` as needed (e.g., enabling/disabling stages).

## Usage

1. Prepare your input text files in a directory (default: `input/`).
2. Run the pipeline:

```bash
rag4c run -i input -o output -c config.yaml
```

Artifacts will be written to the specified output directory.

## Reproducing Paper Results

To reproduce the results presented in the RAG4C paper:

1. Use the datasets provided in `RAG4C-datasets/`.
2. Ensure `z3-solver` and `plantuml` (Python package and/or system binary) are installed.
3. Run the pipeline on the benchmark datasets:
   ```bash
   # Example for synthetic dataset
   rag4c run -i RAG4C-datasets/synthetic -o output_synthetic -c config.yaml
   ```
4. Analysis scripts like `plot_metrics.R` can be used to visualize results from the generated artifacts.

## Project Structure

- `src/rag4c/pipeline/stages/`: Implementation of each pipeline stage.
- `src/rag4c/rag4c_cli.py`: CLI entry point and command definitions.
- `config.yaml`: Global configuration for API keys and pipeline behavior.
- `RAG4C-datasets/`: Benchmarks used in the paper.
- `materials/`: Supporting scripts for validation and benchmarking.