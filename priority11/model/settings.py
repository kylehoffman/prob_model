"""P10.1 controls for the shared P11 fixture."""
import json
from pathlib import Path

import catboost
from prob_model.priority10 import power

SCHEMA = "p11-synthetic-v1"
CLASSES = ("target", "stop", "unresolved")
FIELDS = ("seconds_left", "side", "or_atr", "signed_vwap_atr", "log_open_rvol",
          "log_minute_rvol", "log_rvol_change", "extension_r")
GRID = ((4, 100), (4, 300), (6, 100), (6, 300))
FIXED = GRID[:1]
PREFIX = 120
MIN_TEMP = 80
SLOTS = PREFIX + 3*82 + 2 + MIN_TEMP + power.CAP
FOLDS, FINAL = power.splits(SLOTS, power.CAP, MIN_TEMP)


def header():
    return dict(schema=SCHEMA, feature_order=list(FIELDS), class_order=list(CLASSES))


def classifier(setting):
    if setting not in GRID or catboost.__version__ != "1.2.10":
        raise ValueError("unregistered setting or CatBoost version")
    depth, iterations = setting
    return catboost.CatBoostClassifier(
        depth=depth, iterations=iterations, learning_rate=0.05, l2_leaf_reg=3,
        loss_function="MultiClass", task_type="CPU", thread_count=1,
        random_seed=power.SEED, has_time=True, bootstrap_type="No",
        allow_writing_files=False, verbose=False, use_best_model=False,
    )


def verify_model(model, setting):
    expected = json.loads(Path(__file__).with_name("defaults.json").read_text())
    expected.update(depth=setting[0], iterations=setting[1], max_leaves=2**setting[0])
    if (setting not in GRID or model.tree_count_ != setting[1]
            or model.feature_names_ != list(FIELDS) or model.classes_.tolist() != [0, 1, 2]
            or model.get_all_params() != expected):
        raise ValueError("unexpected CatBoost structure, classes or parameters")
