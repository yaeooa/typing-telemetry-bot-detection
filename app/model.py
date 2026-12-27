from pathlib import Path

import joblib
import pandas as pd

from schemas import TypingSample

model = joblib.load(Path(__file__).with_name("model.joblib"))
THRESHOLD = 0.5


def predict(sample: TypingSample) -> float:
    ht = pd.Series(sample.ht)
    # У первой клавиши нет предыдущего нажатия. В LSIA это пропуск.
    ft = pd.Series([None, *sample.ft], dtype=float)

    features = {
        "ht_mean": ht.mean(), "ht_median": ht.median(), "ht_std": ht.std(),
        "ft_mean": ft.mean(), "ft_median": ft.median(), "ft_std": ft.std(),
        "ht_p90": ht.quantile(0.9), "ft_p90": ft.quantile(0.9),
        "zero_ht_pct": ht.eq(0).mean() * 100,
        "zero_ft_pct": ft.eq(0).mean() * 100,
    }
    return float(model.predict_proba(pd.DataFrame([features]))[0, 1])
