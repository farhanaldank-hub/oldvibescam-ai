# Perbandingan model (gabungan)

Data uji: 80 skenario yang disisihkan (tidak dipakai saat training). Metrik ranking dihitung pada skenario yang punya >=1 kamera cocok.

| model                    | fitur    |   precision@3 |   hit@1 |   ndcg@3 |   top3_di_atas_budget |   roc_auc |    f1 |
|:-------------------------|:---------|--------------:|--------:|---------:|----------------------:|----------:|------:|
| Baseline: acak           | -        |         0.495 |   0.406 |    0.457 |                 0.296 |     0.554 | 0.383 |
| Baseline: paling populer | -        |         0.524 |   0.304 |    0.445 |                 0.471 |     0.547 | 0.377 |
| Logistic Regression      | dasar    |         0.585 |   0.536 |    0.573 |                 0.142 |     0.672 | 0.45  |
| Logistic Regression      | rekayasa |         0.882 |   0.884 |    0.879 |                 0.142 |     0.92  | 0.777 |
| Random Forest            | dasar    |         0.872 |   0.783 |    0.835 |                 0.154 |     0.887 | 0.693 |
| Random Forest            | rekayasa |         0.947 |   0.928 |    0.929 |                 0.142 |     0.911 | 0.74  |

**Model terpilih:** Random Forest dengan fitur `rekayasa` (precision@3 tertinggi). Versi: `rf-rekayasa-gabungan-20261202`.
