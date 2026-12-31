import os
import joblib
import pandas as pd

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "ml", "risk_model.pkl")
ENCODERS_PATH = os.path.join(os.path.dirname(__file__), "..", "ml", "encoders.pkl")

_model = None
_encoders = None
_feature_cols = None


def _load():
    global _model, _encoders, _feature_cols
    if _model is None:
        _model = joblib.load(MODEL_PATH)
        data = joblib.load(ENCODERS_PATH)
        _encoders = data["encoders"]
        _feature_cols = data["feature_cols"]
    return _model, _encoders, _feature_cols


def predict_risk(viewed_explanation_before_quiz: bool):
    """Returns (risk_label, risk_probability) -- 'at_risk' or 'on_track'."""
    model, encoders, feature_cols = _load()

    defaults = {
        "gender": "female",
        "race/ethnicity": "group C",
        "parental level of education": "some college",
        "lunch": "standard",
        "test preparation course": "completed" if viewed_explanation_before_quiz else "none",
    }

    row = pd.DataFrame([defaults])[feature_cols]
    for col in feature_cols:
        row[col] = encoders[col].transform(row[col])

    prob_at_risk = model.predict_proba(row)[0][1]
    label = "at_risk" if prob_at_risk >= 0.5 else "on_track"
    return label, round(float(prob_at_risk), 3)