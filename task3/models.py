"""Models, exact convex L2 multinomial logistic regression, and walk-forward evaluation."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from core import FEATURE_COLS_FULL, FEATURE_COLS_TS, TARGET_CLASS, STOP_CLASS, UNRESOLVED_CLASS

K = 3
EPS = 1e-15

# (fit_end_incl, buffer_idx, eval_start_incl, eval_end_incl) over 72 sessions (0..71).
WALK_FORWARD_FOLDS = (
    (30, 31, 32, 41),
    (40, 41, 42, 51),
    (50, 51, 52, 61),
    (60, 61, 62, 71),
)

TIME_BUCKETS = ("[09:35,09:40)", "[09:40,10:00)", "[10:00,10:30)")
SIDES = (1, -1)


def _log_softmax(logits: np.ndarray) -> np.ndarray:
    m = logits.max(axis=1, keepdims=True)
    shifted = logits - m
    return shifted - np.log(np.exp(shifted).sum(axis=1, keepdims=True))


def _softmax(logits: np.ndarray) -> np.ndarray:
    return np.exp(_log_softmax(logits))


def _zero_sum_basis(k: int = K) -> np.ndarray:
    """Orthonormal (k, k-1) basis M whose columns satisfy sum_j M[j, c] = 0."""
    # Helmert contrast matrix columns
    m = np.zeros((k, k - 1), dtype=np.float64)
    for c in range(k - 1):
        val = 1.0 / np.sqrt((c + 1) * (c + 2))
        m[: c + 1, c] = val
        m[c + 1, c] = -(c + 1) * val
    return m


ZERO_SUM_M = _zero_sum_basis(K)


def fit_prior(y: np.ndarray) -> np.ndarray:
    """Training class frequencies with +1 pseudocount per class."""
    counts = np.bincount(y.astype(int), minlength=K).astype(np.float64)
    return (counts + 1.0) / (counts.sum() + K)


def predict_prior(probs: np.ndarray, n: int) -> np.ndarray:
    return np.broadcast_to(probs[None, :], (n, K)).copy()


def fit_time_side(df_fit: pd.DataFrame, y_col: str) -> dict[str, Any]:
    """Time-by-side frequencies with +1 pseudocount per class and global backoff."""
    global_p = fit_prior(df_fit[y_col].to_numpy(dtype=int))
    table: dict[tuple[str, int], np.ndarray] = {}
    for bucket in TIME_BUCKETS:
        for side in SIDES:
            sub = df_fit[(df_fit["decision_bucket"] == bucket) & (df_fit["direction"] == side)]
            if len(sub) == 0:
                table[(bucket, side)] = global_p
            else:
                table[(bucket, side)] = fit_prior(sub[y_col].to_numpy(dtype=int))
    return {"global": global_p, "table": table}


def predict_time_side(model: dict[str, Any], df_eval: pd.DataFrame) -> np.ndarray:
    out = np.empty((len(df_eval), K), dtype=np.float64)
    table = model["table"]
    fallback = model["global"]
    for i, (bucket, side) in enumerate(zip(df_eval["decision_bucket"], df_eval["direction"])):
        out[i] = table.get((bucket, int(side)), fallback)
    return out


@dataclass
class MultinomialLogReg:
    """L2-regularized multinomial logistic regression (sklearn-compatible objective)."""

    C: float = 1.0
    tol: float = 1e-12
    max_iter: int = 100
    mean_: np.ndarray | None = None
    scale_: np.ndarray | None = None
    W_: np.ndarray | None = None
    b_: np.ndarray | None = None
    grad_inf_norm_: float = float("nan")
    n_iter_: int = 0

    def _standardize_fit(self, X: np.ndarray) -> np.ndarray:
        self.mean_ = X.mean(axis=0)
        std = X.std(axis=0, ddof=0)
        self.scale_ = np.where(std > 0.0, std, 1.0)
        return (X - self.mean_) / self.scale_

    def _standardize_apply(self, X: np.ndarray) -> np.ndarray:
        assert self.mean_ is not None and self.scale_ is not None
        return (X - self.mean_) / self.scale_

    def objective_and_grad(
        self,
        theta: np.ndarray,
        X_std: np.ndarray,
        Y_onehot: np.ndarray,
    ) -> tuple[float, np.ndarray, np.ndarray]:
        """Return (loss, grad_theta, probs) for reduced parameter vector theta."""
        n, p = X_std.shape
        n_w = K * p
        W = theta[:n_w].reshape(K, p)
        b_red = theta[n_w:]
        b = ZERO_SUM_M @ b_red

        logits = X_std @ W.T + b[None, :]
        log_p = _log_softmax(logits)
        P = np.exp(log_p)

        nll_sum = float(-np.sum(Y_onehot * log_p))
        reg = 0.5 / self.C * float(np.sum(W * W))
        loss = nll_sum + reg

        R = P - Y_onehot
        grad_W = R.T @ X_std + (1.0 / self.C) * W
        grad_b = R.sum(axis=0) @ ZERO_SUM_M
        grad = np.concatenate([grad_W.ravel(), grad_b])
        return loss, grad, P

    def _hessian(self, X_std: np.ndarray, P: np.ndarray) -> np.ndarray:
        """Exact Hessian matrix wrt reduced parameter vector theta."""
        n, p = X_std.shape
        X_aug = np.column_stack([X_std, np.ones(n, dtype=np.float64)])
        q = p + 1
        H_full = np.zeros((K * q, K * q), dtype=np.float64)

        for k in range(K):
            pk = P[:, k]
            for l in range(k, K):
                pl = P[:, l]
                w = pk * ((1.0 if k == l else 0.0) - pl)
                block = (X_aug * w[:, None]).T @ X_aug
                if k == l:
                    block[:p, :p] += (1.0 / self.C) * np.eye(p, dtype=np.float64)
                r0, c0 = k * q, l * q
                H_full[r0 : r0 + q, c0 : c0 + q] = block
                if k != l:
                    H_full[c0 : c0 + q, r0 : r0 + q] = block.T

        # Map full [W_0, b_0, ..., W_{K-1}, b_{K-1}] to reduced [W_flat, b_red].
        n_w = K * p
        U = np.zeros((K * q, n_w + (K - 1)), dtype=np.float64)
        for k in range(K):
            U[k * q : k * q + p, k * p : (k + 1) * p] = np.eye(p, dtype=np.float64)
            U[k * q + p, n_w:] = ZERO_SUM_M[k]
        return U.T @ H_full @ U

    def fit(self, X: np.ndarray, y: np.ndarray) -> "MultinomialLogReg":
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y, dtype=int)
        X_std = self._standardize_fit(X)
        n, p = X_std.shape
        Y_onehot = np.eye(K, dtype=np.float64)[y]

        theta = np.zeros(K * p + (K - 1), dtype=np.float64)
        for it in range(1, self.max_iter + 1):
            loss, grad, P = self.objective_and_grad(theta, X_std, Y_onehot)
            gnorm = float(np.max(np.abs(grad)))
            if gnorm <= self.tol:
                self.n_iter_ = it - 1
                self.grad_inf_norm_ = gnorm
                break

            H = self._hessian(X_std, P)
            step = -np.linalg.solve(H, grad)
            slope = float(grad @ step)
            alpha = 1.0
            while alpha >= 1e-12:
                cand = theta + alpha * step
                cand_loss, _, _ = self.objective_and_grad(cand, X_std, Y_onehot)
                if cand_loss <= loss + 1e-4 * alpha * slope:
                    theta = cand
                    break
                alpha *= 0.5
            else:
                theta = theta + alpha * step
        else:
            _, grad, _ = self.objective_and_grad(theta, X_std, Y_onehot)
            self.n_iter_ = self.max_iter
            self.grad_inf_norm_ = float(np.max(np.abs(grad)))

        n_w = K * p
        self.W_ = theta[:n_w].reshape(K, p)
        self.b_ = ZERO_SUM_M @ theta[n_w:]
        return self

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        assert self.W_ is not None and self.b_ is not None
        X_std = self._standardize_apply(np.asarray(X, dtype=np.float64))
        logits = X_std @ self.W_.T + self.b_[None, :]
        return _softmax(logits)


def multiclass_nll_vec(probs: np.ndarray, y: np.ndarray) -> np.ndarray:
    p_true = np.clip(probs[np.arange(len(y)), y.astype(int)], EPS, 1.0)
    return -np.log(p_true)


def brier_vec(probs: np.ndarray, y: np.ndarray) -> np.ndarray:
    onehot = np.eye(K, dtype=np.float64)[y.astype(int)]
    return np.sum((probs - onehot) ** 2, axis=1)


def resolved_binary_nll_vec(probs: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return (resolved_mask, binary_nll_on_resolved) for q = p_target / (p_target + p_stop)."""
    y_int = y.astype(int)
    res_mask = (y_int == TARGET_CLASS) | (y_int == STOP_CLASS)
    p_res = probs[res_mask, TARGET_CLASS] + probs[res_mask, STOP_CLASS]
    q = np.where(p_res > 0.0, probs[res_mask, TARGET_CLASS] / np.where(p_res > 0.0, p_res, 1.0), 0.5)
    q = np.clip(q, EPS, 1.0 - EPS)
    y_bin = (y_int[res_mask] == TARGET_CLASS).astype(np.float64)
    loss = -(y_bin * np.log(q) + (1.0 - y_bin) * np.log(1.0 - q))
    return res_mask, loss


def expiry_binary_nll_vec(probs: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Binary NLL for resolved (y in {0,1}) vs unresolved (y == 2)."""
    y_res = (y.astype(int) != UNRESOLVED_CLASS).astype(np.float64)
    p_res = np.clip(probs[:, TARGET_CLASS] + probs[:, STOP_CLASS], EPS, 1.0 - EPS)
    return -(y_res * np.log(p_res) + (1.0 - y_res) * np.log(1.0 - p_res))


def paired_session_bootstrap(
    session_ids: np.ndarray,
    cand_vec: np.ndarray,
    base_vec: np.ndarray,
    n_boot: int = 2000,
    seed: int = 42,
) -> dict[str, float]:
    """Paired session cluster bootstrap for (cand - base) event-weighted and session-equal."""
    diff = cand_vec - base_vec
    unique_sessions = np.unique(session_ids)
    n_sess = len(unique_sessions)
    if n_sess == 0:
        return {k: float("nan") for k in ("event_diff", "event_lo", "event_hi", "sess_diff", "sess_lo", "sess_hi")}

    # Pre-group indices by session for fast resampling.
    sess_diffs = [diff[session_ids == s] for s in unique_sessions]
    sess_means = np.array([d.mean() for d in sess_diffs], dtype=np.float64)
    sess_sums = np.array([d.sum() for d in sess_diffs], dtype=np.float64)
    sess_counts = np.array([len(d) for d in sess_diffs], dtype=np.float64)

    event_point = float(diff.mean())
    sess_point = float(sess_means.mean())

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_sess, size=(n_boot, n_sess))
    boot_event = sess_sums[idx].sum(axis=1) / sess_counts[idx].sum(axis=1)
    boot_sess = sess_means[idx].mean(axis=1)

    ev_lo, ev_hi = np.percentile(boot_event, [2.5, 97.5])
    ss_lo, ss_hi = np.percentile(boot_sess, [2.5, 97.5])
    return {
        "event_diff": event_point,
        "event_lo": float(ev_lo),
        "event_hi": float(ev_hi),
        "sess_diff": sess_point,
        "sess_lo": float(ss_lo),
        "sess_hi": float(ss_hi),
    }


def run_walk_forward(
    df: pd.DataFrame,
    y_col: str,
    C: float = 1.0,
) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Run expanding 4-fold walk-forward evaluation on complete-feature, labeled rows."""
    valid = df[df["complete_features"] & df[y_col].notna()].copy()
    valid[y_col] = valid[y_col].astype(int)

    pred_frames: list[pd.DataFrame] = []
    fold_stats: list[dict[str, Any]] = []

    for fold_num, (fit_end, buf_idx, eval_start, eval_end) in enumerate(WALK_FORWARD_FOLDS, start=1):
        fit_df = valid[valid["session_idx"] <= fit_end].copy()
        eval_df = valid[(valid["session_idx"] >= eval_start) & (valid["session_idx"] <= eval_end)].copy()
        assert set(fit_df["session_idx"]).isdisjoint(set(eval_df["session_idx"]))
        assert buf_idx not in set(fit_df["session_idx"]) and buf_idx not in set(eval_df["session_idx"])

        y_fit = fit_df[y_col].to_numpy(dtype=int)
        y_eval = eval_df[y_col].to_numpy(dtype=int)

        p_prior_fit = fit_prior(y_fit)
        p_prior_eval = predict_prior(p_prior_fit, len(eval_df))

        ts_model = fit_time_side(fit_df, y_col)
        p_ts_eval = predict_time_side(ts_model, eval_df)

        lr_ts = MultinomialLogReg(C=C).fit(fit_df[list(FEATURE_COLS_TS)].to_numpy(), y_fit)
        p_lr_ts_eval = lr_ts.predict_proba(eval_df[list(FEATURE_COLS_TS)].to_numpy())

        lr_full = MultinomialLogReg(C=C).fit(fit_df[list(FEATURE_COLS_FULL)].to_numpy(), y_fit)
        p_lr_full_eval = lr_full.predict_proba(eval_df[list(FEATURE_COLS_FULL)].to_numpy())

        out = eval_df[
            [
                "session_idx",
                "date",
                "symbol",
                "decision_bucket",
                "direction",
                "is_0935_bar",
                y_col,
                *FEATURE_COLS_FULL,
            ]
        ].copy()
        out["fold"] = fold_num
        out = out.rename(columns={y_col: "y"})

        for name, probs in (
            ("prior", p_prior_eval),
            ("time_side", p_ts_eval),
            ("logreg_ts", p_lr_ts_eval),
            ("logreg_full", p_lr_full_eval),
        ):
            assert np.all(np.isfinite(probs))
            assert np.allclose(probs.sum(axis=1), 1.0, atol=1e-12)
            out[f"{name}_p0"] = probs[:, 0]
            out[f"{name}_p1"] = probs[:, 1]
            out[f"{name}_p2"] = probs[:, 2]
            out[f"{name}_nll"] = multiclass_nll_vec(probs, y_eval)
            out[f"{name}_brier"] = brier_vec(probs, y_eval)
            out[f"{name}_expiry_nll"] = expiry_binary_nll_vec(probs, y_eval)
            res_mask, bin_loss = resolved_binary_nll_vec(probs, y_eval)
            bin_col = np.full(len(eval_df), np.nan, dtype=np.float64)
            bin_col[res_mask] = bin_loss
            out[f"{name}_resolved_nll"] = bin_col

        fit_counts = np.bincount(y_fit, minlength=K)
        eval_counts = np.bincount(y_eval, minlength=K)
        fold_stats.append(
            {
                "fold": fold_num,
                "fit_sessions": int(fit_end + 1),
                "fit_n": int(len(fit_df)),
                "fit_counts": fit_counts.tolist(),
                "eval_sessions": int(eval_end - eval_start + 1),
                "eval_n": int(len(eval_df)),
                "eval_counts": eval_counts.tolist(),
                "lr_ts_grad_inf": lr_ts.grad_inf_norm_,
                "lr_full_grad_inf": lr_full.grad_inf_norm_,
            }
        )
        pred_frames.append(out)

    return pd.concat(pred_frames, ignore_index=True), fold_stats


def summarize_predictions(pred_df: pd.DataFrame) -> dict[str, Any]:
    """Compute per-fold, pooled, session-equal, bootstrap, and slice summaries."""
    models = ("prior", "time_side", "logreg_ts", "logreg_full")
    summary: dict[str, Any] = {"n_eval": int(len(pred_df)), "n_sessions": int(pred_df["session_idx"].nunique())}

    y = pred_df["y"].to_numpy(dtype=int)
    summary["eval_counts"] = np.bincount(y, minlength=K).tolist()
    res_df = pred_df[pred_df["y"] != UNRESOLVED_CLASS]
    summary["n_resolved"] = int(len(res_df))
    summary["n_resolved_sessions"] = int(res_df["session_idx"].nunique())

    # Absolute metrics pooled
    abs_metrics: dict[str, dict[str, float]] = {}
    for m in models:
        sess_nll = pred_df.groupby("session_idx")[f"{m}_nll"].mean()
        sess_brier = pred_df.groupby("session_idx")[f"{m}_brier"].mean()
        sess_exp = pred_df.groupby("session_idx")[f"{m}_expiry_nll"].mean()
        sess_res = res_df.groupby("session_idx")[f"{m}_resolved_nll"].mean()
        abs_metrics[m] = {
            "nll": float(pred_df[f"{m}_nll"].mean()),
            "nll_sess": float(sess_nll.mean()),
            "brier": float(pred_df[f"{m}_brier"].mean()),
            "brier_sess": float(sess_brier.mean()),
            "expiry_nll": float(pred_df[f"{m}_expiry_nll"].mean()),
            "expiry_nll_sess": float(sess_exp.mean()),
            "resolved_nll": float(res_df[f"{m}_resolved_nll"].mean()),
            "resolved_nll_sess": float(sess_res.mean()),
        }
    summary["abs_metrics"] = abs_metrics

    # Paired differences vs time_side (pooled + bootstrap)
    paired_vs_ts: dict[str, dict[str, Any]] = {}
    sess_all = pred_df["session_idx"].to_numpy()
    sess_res = res_df["session_idx"].to_numpy()
    for m in ("prior", "logreg_ts", "logreg_full"):
        paired_vs_ts[m] = {
            "nll": paired_session_bootstrap(sess_all, pred_df[f"{m}_nll"].to_numpy(), pred_df["time_side_nll"].to_numpy()),
            "brier": paired_session_bootstrap(sess_all, pred_df[f"{m}_brier"].to_numpy(), pred_df["time_side_brier"].to_numpy()),
            "expiry_nll": paired_session_bootstrap(
                sess_all, pred_df[f"{m}_expiry_nll"].to_numpy(), pred_df["time_side_expiry_nll"].to_numpy()
            ),
            "resolved_nll": paired_session_bootstrap(
                sess_res, res_df[f"{m}_resolved_nll"].to_numpy(), res_df["time_side_resolved_nll"].to_numpy()
            ),
        }
    summary["paired_vs_time_side"] = paired_vs_ts

    # Also logreg_full vs logreg_ts (value of bar features beyond continuous time+side)
    summary["full_vs_logreg_ts"] = {
        "nll": paired_session_bootstrap(
            sess_all, pred_df["logreg_full_nll"].to_numpy(), pred_df["logreg_ts_nll"].to_numpy()
        ),
        "brier": paired_session_bootstrap(
            sess_all, pred_df["logreg_full_brier"].to_numpy(), pred_df["logreg_ts_brier"].to_numpy()
        ),
        "expiry_nll": paired_session_bootstrap(
            sess_all, pred_df["logreg_full_expiry_nll"].to_numpy(), pred_df["logreg_ts_expiry_nll"].to_numpy()
        ),
        "resolved_nll": paired_session_bootstrap(
            sess_res, res_df["logreg_full_resolved_nll"].to_numpy(), res_df["time_side_resolved_nll"].to_numpy()
        ),
    }
    # Fix full_vs_logreg_ts resolved_nll comparator to logreg_ts_resolved_nll
    summary["full_vs_logreg_ts"]["resolved_nll"] = paired_session_bootstrap(
        sess_res, res_df["logreg_full_resolved_nll"].to_numpy(), res_df["logreg_ts_resolved_nll"].to_numpy()
    )

    # Per-fold table
    per_fold = []
    for fold_num, fdf in pred_df.groupby("fold"):
        f_res = fdf[fdf["y"] != UNRESOLVED_CLASS]
        row: dict[str, Any] = {
            "fold": int(fold_num),
            "n": int(len(fdf)),
            "n_res": int(len(f_res)),
            "counts": np.bincount(fdf["y"].to_numpy(dtype=int), minlength=K).tolist(),
        }
        for m in models:
            row[f"{m}_nll"] = float(fdf[f"{m}_nll"].mean())
            row[f"{m}_brier"] = float(fdf[f"{m}_brier"].mean())
            row[f"{m}_resolved_nll"] = float(f_res[f"{m}_resolved_nll"].mean()) if len(f_res) else float("nan")
        row["full_minus_ts_nll"] = row["logreg_full_nll"] - row["time_side_nll"]
        row["full_minus_ts_brier"] = row["logreg_full_brier"] - row["time_side_brier"]
        row["full_minus_ts_resolved_nll"] = row["logreg_full_resolved_nll"] - row["time_side_resolved_nll"]
        per_fold.append(row)
    summary["per_fold"] = per_fold

    # Slice checks: side and time bucket
    slices: dict[str, Any] = {}
    for label, mask in (
        ("long", pred_df["direction"] == 1),
        ("short", pred_df["direction"] == -1),
        ("t_0935_0940", pred_df["decision_bucket"] == "[09:35,09:40)"),
        ("t_0940_1000", pred_df["decision_bucket"] == "[09:40,10:00)"),
        ("t_1000_1030", pred_df["decision_bucket"] == "[10:00,10:30)"),
        ("excl_0935_bar", ~pred_df["is_0935_bar"]),
    ):
        sdf = pred_df[mask]
        s_res = sdf[sdf["y"] != UNRESOLVED_CLASS]
        slices[label] = {
            "n": int(len(sdf)),
            "n_res": int(len(s_res)),
            "counts": np.bincount(sdf["y"].to_numpy(dtype=int), minlength=K).tolist() if len(sdf) else [0, 0, 0],
            "time_side_nll": float(sdf["time_side_nll"].mean()) if len(sdf) else float("nan"),
            "logreg_ts_nll": float(sdf["logreg_ts_nll"].mean()) if len(sdf) else float("nan"),
            "logreg_full_nll": float(sdf["logreg_full_nll"].mean()) if len(sdf) else float("nan"),
            "time_side_resolved_nll": float(s_res["time_side_resolved_nll"].mean()) if len(s_res) else float("nan"),
            "logreg_full_resolved_nll": float(s_res["logreg_full_resolved_nll"].mean()) if len(s_res) else float("nan"),
        }
    summary["slices"] = slices
    return summary
