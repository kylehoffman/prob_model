"""Freeze native CatBoost bytes before any temperature calculation."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import catboost
import numpy as np

from .data import Block, support, vector, weights
from .maths import inverse_temperature, probabilities
from .policy import ARTIFACT, Binding, canonical, common_policy, local
from .settings import FIELDS, FINAL, FOLDS, MIN_TEMP, classifier, header, verify_model


def digest(data):
    return sha256(data).hexdigest()


def _unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate manifest or policy key")
    return obj


def ids(block):
    return digest(json.dumps([r.uid for r in block.rows]).encode())


def _load(blob, setting):
    model = catboost.CatBoostClassifier().load_model(blob=blob)
    verify_model(model, setting)
    return model


def _raw(model, x):
    return model.predict(x, prediction_type="RawFormulaVal", thread_count=1)


@dataclass(frozen=True)
class Frozen:
    fit: Block
    setting: tuple
    blob: bytes
    tree_hash: str
    policy: Binding

    @property
    def sha(self):
        return digest(self.blob)

    def logits(self, block):
        self.fit.before(block)
        if common_policy(block.rows) != self.policy:
            raise ValueError("incompatible prediction policy")
        return _raw(_load(self.blob, self.setting), block.x)


def train(block, setting):
    if not any(block.span == fold["fit"] for fold in FOLDS):
        raise ValueError("unregistered fit prefix")
    if min(support(block.rows)["class_days"]) < 30:
        raise ValueError("insufficient base class support")
    policy = common_policy(block.rows)
    if policy != local(policy.snapshot):
        raise ValueError("stale training policy")
    pool = catboost.Pool(block.x, block.y, weight=weights(block.rows),
                         feature_names=list(FIELDS), thread_count=1)
    model = classifier(setting).fit(pool)
    verify_model(model, setting)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "trees.cbm"
        model.save_model(str(path))
        blob = path.read_bytes()
        check = block.x[:16]
        np.testing.assert_allclose(_raw(model, check), _raw(_load(blob, setting), check),
                                   rtol=0, atol=1e-12)
        # Native metadata includes a changing timestamp and GUID. Hash the
        # predictive structure separately for deterministic rerun checks.
        model.save_model(str(path), format="json")
        tree = json.loads(path.read_text())
        del tree["model_info"]
        identity = digest(json.dumps(tree, sort_keys=True).encode())
    return Frozen(block, setting, blob, identity, policy)


@dataclass(frozen=True)
class Scale:
    model_sha: str
    temperature: float
    reason: str | None
    calibration_ids: str | None


def raw(base, reason="raw"):
    return Scale(base.sha, 1., reason, None)


def calibrate(base, block, *, final=False, ct=MIN_TEMP):
    base.fit.before(block)
    if final:
        start = FINAL["temp"].start
        valid = ct >= MIN_TEMP and base.fit.span == FINAL["fit"] and block.span == range(start, start+ct)
    else:
        valid = any(base.fit.span == f["fit"] and block.span == f["temp"] for f in FOLDS)
    if not valid:
        raise ValueError("wrong calibration window")
    stats = support(block.rows)
    if (stats["ticker_days"] < (300 if final else 150)
            or min(stats["class_days"]) < (30 if final else 10)
            or (final and min(stats["class_sessions"]) < 10)):
        return raw(base, "insufficient temperature support")
    beta, reason = inverse_temperature(base.logits(block), block.y, weights(block.rows))
    if reason:
        return raw(base, reason)
    return Scale(base.sha, 1./beta, None, ids(block))


def export(folder, base, scale):
    """Return the expected manifest SHA separately from the temporary files."""
    if scale.model_sha != base.sha:
        raise ValueError("temperature belongs to another model")
    if base.policy != common_policy(base.fit.rows) or base.policy != local(base.policy.snapshot):
        raise ValueError("incompatible fit policy")
    meta = dict(**header(), artifact=ARTIFACT, policy=json.loads(base.policy.payload),
                policy_sha256=base.policy.token, version=catboost.__version__, setting=base.setting,
                model_sha=base.sha, tree_hash=base.tree_hash, fit_ids=ids(base.fit),
                temperature=scale.temperature, calibration_ids=scale.calibration_ids,
                reason=scale.reason)
    payload = json.dumps(meta, sort_keys=True, allow_nan=False).encode()
    (folder / "model.cbm").write_bytes(base.blob)
    (folder / "manifest.json").write_bytes(payload)
    return digest(payload)


@dataclass(frozen=True)
class Scorer:
    _model: catboost.CatBoostClassifier
    temperature: float
    _policy_token: str

    @classmethod
    def load(cls, folder, expected, *, runtime=None):
        payload = (folder / "manifest.json").read_bytes()
        if type(expected) is not str or digest(payload) != expected:
            raise ValueError("wrong manifest")
        meta = json.loads(payload, object_pairs_hook=_unique_object)
        if type(meta) is not dict or "policy" not in meta or "policy_sha256" not in meta:
            raise ValueError("legacy or unbound artifact: missing policy")
        if meta.get("artifact") != ARTIFACT:
            raise ValueError("unsupported artifact version")
        bound = canonical(meta["policy"])
        if digest(bound) != meta["policy_sha256"]:
            raise ValueError("wrong policy digest")
        configured = local(runtime)
        if bound != configured.payload:
            raise ValueError("artifact policy disagrees with runtime or local code")
        blob = (folder / "model.cbm").read_bytes()
        t = meta["temperature"]
        if (any(meta.get(k) != v for k, v in header().items())
                or meta["version"] != catboost.__version__ or digest(blob) != meta["model_sha"]
                or type(t) not in (float, int) or not .1 <= t <= 10
                or (t != 1 and (not meta["calibration_ids"] or meta["reason"] is not None))):
            raise ValueError("incompatible model or temperature")
        return cls(_load(blob, tuple(meta["setting"])), t, configured.token)

    def score(self, meta, values, *, token=None):
        """Require eight named values plus the producer token. No cached predictions."""
        try:
            if type(token) is not str or token != self._policy_token:
                raise ValueError("missing or incompatible request policy token")
            row = vector(meta, values)
            z = _raw(self._model, [row])
            if np.shape(z) != (1, 3):
                raise ValueError("invalid output shape")
            return {"probabilities": probabilities(z, self.temperature)[0].tolist()}
        except (ValueError, TypeError, ArithmeticError, catboost.CatBoostError) as error:
            return {"unavailable": str(error)}
