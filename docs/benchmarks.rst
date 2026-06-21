Retrieval Evaluation and Benchmarks
===================================

The repository includes a small deterministic benchmark harness that compares
BM25 lexical retrieval, vector retrieval, and reciprocal-rank-fusion hybrid
retrieval. It reports Precision@K, Recall@K, MRR, and nDCG@K, with per-query
rankings and a SHA-256 fingerprint of the input dataset.

Run the bundled smoke-test dataset from the repository root:

.. code-block:: bash

   python -m benchmarks.run_retrieval_benchmark --k 5 --output benchmark-results.json

The bundled corpus is synthetic and intentionally small. It validates the
benchmark pipeline; its scores must not be treated as evidence of production
retrieval quality or compared with published benchmarks.

For meaningful evaluation, create a JSON dataset with a ``documents`` array
containing unique ``id``, ``source`` and ``content`` fields, and a ``queries``
array containing unique ``id``, ``text`` and a ``relevant`` mapping from
relevant document IDs to non-negative graded relevance values. See
``benchmarks/data/sample_retrieval.json`` for the schema.

The Python API accepts any implementation of ``EmbeddingBackend`` so teams can
run the same judged dataset against local or hosted embedding models:

.. code-block:: python

   from benchmarks.retrieval_benchmark import run_benchmark_file
   from automated_document_parser import HashingEmbedder

   report = run_benchmark_file(
       "my-domain-evaluation.json",
       embedder=HashingEmbedder(dimensions=384),
       k=5,
   )

For production evaluations, use representative and permission-cleared
corpora, multiple query intents, human-reviewed relevance judgements, and
separate train/tuning and held-out test queries. Record the embedding model,
model version, preprocessing/chunking settings, retrieval parameters, dataset
fingerprint, and relevance-judgement version alongside every result. Evaluate
retrieval quality and operational factors such as latency, cost, throughput,
index build time, and update behavior separately. Do not select a model based
on the bundled sample dataset.
