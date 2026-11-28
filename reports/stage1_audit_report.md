# HydroSense — Stage 1 Dataset Audit Report

**Dataset:** `D:\RNSIT\5th SEM\MP\hydrosense\water_potability-updated.csv`
**Shape:** 9154 rows × 10 columns
**Duplicate Rows:** 483

## 1. Columns & Data Types

| Column | Dtype |
|---|---|
| `ph` | `float64` |
| `Hardness` | `float64` |
| `Solids` | `float64` |
| `Chloramines` | `float64` |
| `Sulfate` | `float64` |
| `Conductivity` | `float64` |
| `Organic_carbon` | `float64` |
| `Trihalomethanes` | `float64` |
| `Turbidity` | `float64` |
| `Potability` | `int64` |

## 2. First 5 Rows

|      ph |   Hardness |   Solids |   Chloramines |   Sulfate |   Conductivity |   Organic_carbon |   Trihalomethanes |   Turbidity |   Potability |
|--------:|-----------:|---------:|--------------:|----------:|---------------:|-----------------:|------------------:|------------:|-------------:|
| 7.08079 |    219.674 |  22210.6 |       5.87504 |   333.776 |        398.518 |          11.5023 |          112.412  |     2.99426 |            0 |
| 6.78389 |    193.654 |  13677.1 |       5.17145 |   323.729 |        477.855 |          15.0561 |           66.3963 |     3.25002 |            0 |
| 6.01062 |    184.559 |  15940.6 |       8.16522 |   421.486 |        314.53  |          20.3146 |           83.7079 |     4.86729 |            1 |
| 8.09745 |    218.992 |  18112.3 |       6.19695 |   333.776 |        376.57  |          17.7463 |           59.9099 |     4.27908 |            1 |
| 8.07261 |    210.27  |  16843.4 |       8.79346 |   359.516 |        559.168 |          17.2636 |           68.739  |     5.08221 |            0 |

## 3. Missing Values

|                 |   Missing Count |   Missing % |
|:----------------|----------------:|------------:|
| ph              |               0 |           0 |
| Hardness        |               0 |           0 |
| Solids          |               0 |           0 |
| Chloramines     |               0 |           0 |
| Sulfate         |               0 |           0 |
| Conductivity    |               0 |           0 |
| Organic_carbon  |               0 |           0 |
| Trihalomethanes |               0 |           0 |
| Turbidity       |               0 |           0 |
| Potability      |               0 |           0 |

## 4. Summary Statistics

|                 |   count |       mean |       std |      min |        25% |        50% |        75% |       max |
|:----------------|--------:|-----------:|----------:|---------:|-----------:|-----------:|-----------:|----------:|
| ph              |    9154 |     7.0802 |    1.5006 |   0      |     6.2176 |     7.0808 |     7.8965 |    14     |
| Hardness        |    9154 |   196.644  |   32.2753 |  47.432  |   177.386  |   197.375  |   216.674  |   317.338 |
| Solids          |    9154 | 21991.5    | 8602.09   | 320.943  | 15808.8    | 21038.4    | 27279.8    | 56488.7   |
| Chloramines     |    9154 |     7.1248 |    1.5821 |   0.5304 |     6.1364 |     7.1295 |     8.0981 |    13.127 |
| Sulfate         |    9154 |   333.502  |   37.554  | 129      |   314.457  |   333.776  |   352.338  |   481.031 |
| Conductivity    |    9154 |   426.011  |   80.557  | 201.62   |   365.273  |   421.625  |   481.446  |   753.343 |
| Organic_carbon  |    9154 |    14.2831 |    3.3249 |   2.2    |    12.066  |    14.1913 |    16.5484 |    28.3   |
| Trihalomethanes |    9154 |    66.3658 |   15.9526 |   0.738  |    56.3484 |    66.3963 |    77.1235 |   124     |
| Turbidity       |    9154 |     3.964  |    0.7813 |   1.45   |     3.439  |     3.9558 |     4.5105 |     6.739 |
| Potability      |    9154 |     0.391  |    0.488  |   0      |     0      |     0      |     1      |     1     |

## 5. Target Variable (`Potability`) Class Balance

|   Potability |   Count |   Percentage % |
|-------------:|--------:|---------------:|
|            0 |    5575 |           60.9 |
|            1 |    3579 |           39.1 |

## 6. Domain & Range Sanity Checks

| Check | Count |
|---|---|
| ph outside [0, 14] | 2 |
| ph < 0 (negative) | 0 |
| Hardness < 0 (negative) | 0 |
| Solids < 0 (negative) | 0 |
| Chloramines < 0 (negative) | 0 |
| Sulfate < 0 (negative) | 0 |
| Conductivity < 0 (negative) | 0 |
| Organic_carbon < 0 (negative) | 0 |
| Trihalomethanes < 0 (negative) | 0 |
| Turbidity < 0 (negative) | 0 |

### Extreme Outliers (3 × IQR Rule)

| Feature | Lower Bound | Upper Bound | Extreme Outlier Count |
|---|---:|---:|---:|
| `ph` | 1.181 | 12.933 | 21 |
| `Hardness` | 59.524 | 334.536 | 3 |
| `Solids` | -18604.281 | 61692.915 | 0 |
| `Chloramines` | 0.251 | 13.983 | 0 |
| `Sulfate` | 200.816 | 465.979 | 33 |
| `Conductivity` | 16.754 | 829.965 | 0 |
| `Organic_carbon` | -1.381 | 29.996 | 0 |
| `Trihalomethanes` | -5.977 | 139.449 | 0 |
| `Turbidity` | 0.224 | 7.725 | 0 |
