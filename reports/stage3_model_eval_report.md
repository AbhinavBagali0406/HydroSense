# HydroSense — Stage 3 Model Training & Evaluation Report

**Best Model (by Validation ROC-AUC):** `RF_Baseline`

## 1. Validation Set (`val.csv`, n=1,300) Comparison

| Model | Accuracy | Precision | Recall | F1-score | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| `RF_Baseline` | 0.9731 | 0.961 | 0.9705 | 0.9657 | 0.9974 |
| `RF_Tuned` | 0.9785 | 0.9743 | 0.9705 | 0.9724 | 0.9966 |
| `XGB_Baseline` | 0.9554 | 0.9395 | 0.9469 | 0.9431 | 0.9867 |
| `XGB_Tuned` | 0.9754 | 0.9595 | 0.9783 | 0.9688 | 0.9915 |

## 2. Test Set (`test.csv`, n=1,301) Comparison

| Model | Accuracy | Precision | Recall | F1-score | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| `RF_Baseline` | 0.9677 | 0.9814 | 0.9352 | 0.9577 | 0.996 |
| `RF_Tuned` | 0.9716 | 0.9777 | 0.9489 | 0.9631 | 0.996 |
| `XGB_Baseline` | 0.96 | 0.9692 | 0.9273 | 0.9478 | 0.9843 |
| `XGB_Tuned` | 0.9662 | 0.9735 | 0.9391 | 0.956 | 0.9922 |

## 3. Tuned Hyperparameters

### Random Forest (`RF_Tuned`)
```json
{
  "n_estimators": 250,
  "min_samples_split": 2,
  "min_samples_leaf": 1,
  "max_depth": 20,
  "class_weight": "balanced"
}
```

### XGBoost (`XGB_Tuned`)
```json
{
  "subsample": 0.8,
  "scale_pos_weight": 1.0,
  "n_estimators": 150,
  "max_depth": 9,
  "learning_rate": 0.1,
  "colsample_bytree": 0.8
}
```

## 4. Saved Artifacts

- Models: `D:\RNSIT\5th SEM\MP\hydrosense\models` (`rf_baseline.joblib`, `rf_tuned.joblib`, `xgb_baseline.joblib`, `xgb_tuned.joblib`, `best_model.joblib`)
- Metrics JSON: `D:\RNSIT\5th SEM\MP\hydrosense\reports\stage3_metrics.json`
- Figures: `D:\RNSIT\5th SEM\MP\hydrosense\reports\figures` (`rf_tuned_confusion_matrix.png`, `xgb_tuned_confusion_matrix.png`, `rf_tuned_feature_importance.png`, `xgb_tuned_feature_importance.png`)
