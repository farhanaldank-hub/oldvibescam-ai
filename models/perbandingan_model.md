# Perbandingan model (data DS + AE)

- **Data latih yang dibandingkan:** `AE` = 400 skenario sintetis AE; `DS` = 70% skenario `customer_needs` dari DS (532 skenario); `DS+AE` = keduanya.
- **Uji DS:** 228 skenario DS yang disisihkan (dibagi per skenario, tidak pernah dilatih).
- **Uji AE:** 80 skenario validasi berlabel AE dengan aturan berbeda (budget keras, zoom konser, stok M10).
- Metrik ranking dihitung pada skenario yang punya >=1 kamera cocok. `skor` = rata-rata precision@3 dan ndcg@3 di kedua data uji (isi top-3 dan urutannya sama penting).

| data latih   | model                    | fitur    |   p@3 DS |   hit@1 DS |   ndcg@3 DS |   p@3 AE |   hit@1 AE |   ndcg@3 AE |   di atas budget AE |   skor |
|:-------------|:-------------------------|:---------|---------:|-----------:|------------:|---------:|-----------:|------------:|--------------------:|-------:|
| -            | Baseline: acak           | -        |    0.435 |      0.317 |       0.389 |    0.464 |      0.348 |       0.408 |               0.288 |  0.424 |
| -            | Baseline: paling populer | -        |    0.341 |      0.206 |       0.297 |    0.524 |      0.304 |       0.445 |               0.471 |  0.402 |
| AE           | Random Forest            | rekayasa |    0.696 |      0.683 |       0.688 |    0.932 |      0.942 |       0.928 |               0.142 |  0.811 |
| AE           | Logistic Regression      | rekayasa |    0.7   |      0.656 |       0.681 |    0.94  |      0.855 |       0.89  |               0.142 |  0.803 |
| AE           | Random Forest            | dasar    |    0.68  |      0.647 |       0.662 |    0.855 |      0.797 |       0.83  |               0.154 |  0.757 |
| AE           | Logistic Regression      | dasar    |    0.45  |      0.44  |       0.443 |    0.585 |      0.536 |       0.552 |               0.142 |  0.507 |
| DS           | Random Forest            | rekayasa |    0.91  |      0.931 |       0.913 |    0.845 |      0.565 |       0.76  |               0.142 |  0.857 |
| DS           | Logistic Regression      | rekayasa |    0.791 |      0.812 |       0.79  |    0.911 |      0.565 |       0.798 |               0.142 |  0.822 |
| DS           | Random Forest            | dasar    |    0.898 |      0.936 |       0.905 |    0.64  |      0.406 |       0.569 |               0.142 |  0.753 |
| DS           | Logistic Regression      | dasar    |    0.511 |      0.509 |       0.484 |    0.551 |      0.159 |       0.42  |               0.142 |  0.491 |
| DS+AE        | Random Forest            | rekayasa |    0.886 |      0.913 |       0.894 |    0.865 |      0.783 |       0.828 |               0.142 |  0.868 |
| DS+AE        | Logistic Regression      | rekayasa |    0.793 |      0.711 |       0.767 |    0.911 |      0.913 |       0.904 |               0.142 |  0.844 |
| DS+AE        | Random Forest            | dasar    |    0.873 |      0.913 |       0.882 |    0.812 |      0.71  |       0.775 |               0.154 |  0.835 |
| DS+AE        | Logistic Regression      | dasar    |    0.511 |      0.44  |       0.477 |    0.551 |      0.536 |       0.549 |               0.142 |  0.522 |

**Model terpilih:** Random Forest, fitur `rekayasa`, data latih `DS+AE` (skor 0.868). Parameter: `{'clf__max_depth': None, 'clf__min_samples_leaf': 5, 'clf__n_estimators': 200}`. Dilatih ulang dengan 1240 skenario. Versi: `rf-rekayasa-dsae-20261208`.
