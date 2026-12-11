Passages indexed: 73 | Questions: 53 | Semantic encoder: lsa | Query expansion: True

| Method | MRR | P@1 | P@3 | Hit@3 | Hit@5 |
|---|---|---|---|---|---|
| keyword | 0.761 | 0.698 | 0.296 | 0.811 | 0.849 |
| bm25 | 0.923 | 0.868 | 0.352 | 0.981 | 1.000 |
| semantic | 0.942 | 0.906 | 0.346 | 0.962 | 0.981 |
| hybrid | 0.943 | 0.906 | 0.346 | 0.962 | 1.000 |

MRR by question type:

| Type | n | keyword | bm25 | semantic | hybrid |
|---|---|---|---|---|---|
| admin | 2 | 1.000 | 1.000 | 1.000 | 1.000 |
| deadline | 10 | 0.800 | 0.808 | 0.825 | 0.825 |
| grading | 10 | 0.792 | 0.900 | 0.867 | 0.875 |
| logistics | 7 | 0.762 | 1.000 | 1.000 | 1.000 |
| policy | 9 | 0.889 | 1.000 | 1.000 | 1.000 |
| schedule | 2 | 1.000 | 1.000 | 1.000 | 1.000 |
| synonym | 13 | 0.545 | 0.910 | 1.000 | 1.000 |
