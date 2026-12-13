"""Entraîne un RandomForest sur Iris.

Usage : python src/train.py data/raw/iris.csv models/model.pkl
Les hyperparamètres sont lus dans params.yaml ; l'accuracy de test est écrite dans metrics.json.
"""
import json
import os
import sys

import joblib
import pandas as pd
import yaml
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split

in_file = sys.argv[1]      # data/raw/iris.csv
out_model = sys.argv[2]    # models/model.pkl

with open("params.yaml") as f:
    params = yaml.safe_load(f)["train"]

# Charger le dataset
df = pd.read_csv(in_file)
X = df.drop("species", axis=1)
y = df["species"]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=params["test_size"], random_state=params["random_state"], stratify=y
)

model = RandomForestClassifier(
    n_estimators=params["n_estimators"], random_state=params["random_state"]
)
model.fit(X_train, y_train)
accuracy = accuracy_score(y_test, model.predict(X_test))

os.makedirs(os.path.dirname(out_model), exist_ok=True)
joblib.dump(model, out_model)
with open("metrics.json", "w") as f:
    json.dump({"accuracy": round(accuracy, 4)}, f, indent=2)

print(f"Modèle entraîné et sauvegardé dans {out_model} (accuracy test = {accuracy:.4f})")
