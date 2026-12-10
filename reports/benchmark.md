# Benchmark de latence — german-credit, modèle v10

1000 appels par backend, après 10 appels de chauffe · x86_64 · Python 3.12.3

| Backend | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---|---|---|
| sklearn_pipeline | 8.858 | 16.246 | 23.155 |
| onnx_python | 0.180 | 0.416 | 4.365 |
| onnx_batch_100 | 0.453 | 3.815 | 11.248 |

Accélération ONNX vs scikit-learn (P50, 1 ligne) : x49.3
