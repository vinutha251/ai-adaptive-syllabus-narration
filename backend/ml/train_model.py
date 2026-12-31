"""
Trains a "risk of low performance" classifier on the Kaggle
Students Performance in Exams dataset, and saves it as a reusable model.

This is the ML training artifact for the project report -- run this
once (or whenever you want to retrain), it prints real evaluation
metrics (accuracy, confusion matrix) and saves risk_model.pkl.
"""

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, classification_report
import joblib
import os

DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "StudentsPerformance.csv")
MODEL_PATH = os.path.join(os.path.dirname(__file__), "risk_model.pkl")
ENCODERS_PATH = os.path.join(os.path.dirname(__file__), "encoders.pkl")

print("Loading dataset...")
df = pd.read_csv(DATA_PATH)
print(f"Loaded {len(df)} student records")

# Target: is this student "at risk" (average score below 60)?
df["average_score"] = df[["math score", "reading score", "writing score"]].mean(axis=1)
df["at_risk"] = (df["average_score"] < 60).astype(int)

# Features: things a school/system would realistically know in advance
feature_cols = ["gender", "race/ethnicity", "parental level of education", "lunch", "test preparation course"]

encoders = {}
X = pd.DataFrame()
for col in feature_cols:
    le = LabelEncoder()
    X[col] = le.fit_transform(df[col])
    encoders[col] = le

y = df["at_risk"]

X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42, stratify=y)

print("Training RandomForestClassifier...")
model = RandomForestClassifier(n_estimators=100, max_depth=6, random_state=42)
model.fit(X_train, y_train)

preds = model.predict(X_test)
acc = accuracy_score(y_test, preds)

print("\n" + "=" * 50)
print(f"Accuracy: {acc:.3f}")
print("\nConfusion Matrix:")
print(confusion_matrix(y_test, preds))
print("\nClassification Report:")
print(classification_report(y_test, preds, target_names=["Not at risk", "At risk"]))
print("=" * 50)

joblib.dump(model, MODEL_PATH)
joblib.dump({"encoders": encoders, "feature_cols": feature_cols}, ENCODERS_PATH)
print(f"\nSaved model to {MODEL_PATH}")
print(f"Saved encoders to {ENCODERS_PATH}")