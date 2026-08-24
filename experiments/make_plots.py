"""Experimental plots. Written only under experiments/outputs/."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import precision_recall_curve, roc_curve

from common import OUT, load_panels
import global_neutral_test as gn

panels = load_panels(); feats, _ = gn.build(panels)

# 1. raw vs global-neutral around UK 2022 and the 2013 taper tantrum
fig, ax = plt.subplots(1, 2, figsize=(13, 4.4))
for a, (c, dte, ttl) in zip(ax, [("UK", "2022-09-23", "UK 2022 mini-budget"),
                                 ("US", "2013-05-22", "US taper tantrum 2013 (global shock)")]):
    f = feats[c]; t = pd.Timestamp(dte)
    seg = f[(f.index >= t - pd.Timedelta(days=90)) & (f.index <= t + pd.Timedelta(days=90))]
    a.plot(seg.index, seg.raw_core, label="Raw core stress", lw=1.8)
    a.plot(seg.index, seg.excess_median, label="Global-neutral excess", lw=1.8)
    a.axvline(t, color="red", ls="--", lw=1.2)
    a.axhline(0, color="k", lw=.7); a.set_title(ttl); a.grid(alpha=.3); a.legend(fontsize=8)
fig.tight_layout(); fig.savefig(OUT / "raw_vs_excess_events.png", dpi=110); plt.close(fig)

# 2. ROC / PR / calibration for the winning model
fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
for h in (5, 10, 20):
    pr = pd.read_parquet(OUT / f"preds_A_raw_only_h{h}.parquet")
    fpr, tpr, _ = roc_curve(pr.y, pr.p); ax[0].plot(fpr, tpr, label=f"h={h}")
    p_, r_, _ = precision_recall_curve(pr.y, pr.p); ax[1].plot(r_, p_, label=f"h={h}")
    ft, mp = calibration_curve(pr.y, pr.p, n_bins=10, strategy="quantile")
    ax[2].plot(mp, ft, marker="o", ms=4, label=f"h={h}")
ax[0].plot([0, 1], [0, 1], "k--", lw=.8); ax[0].set_title("ROC (Model A)"); ax[0].set_xlabel("FPR"); ax[0].set_ylabel("TPR")
ax[1].set_title("Precision–Recall"); ax[1].set_xlabel("recall"); ax[1].set_ylabel("precision")
ax[2].plot([0, 1], [0, 1], "k--", lw=.8); ax[2].set_title("Calibration (badly miscalibrated)")
ax[2].set_xlabel("mean predicted"); ax[2].set_ylabel("observed frequency")
for a in ax: a.grid(alpha=.3); a.legend(fontsize=8)
fig.tight_layout(); fig.savefig(OUT / "roc_pr_calibration.png", dpi=110); plt.close(fig)

# 3. model comparison bar
M = pd.read_csv(OUT / "oos_metrics.csv")
piv = M[M.model.str.match(r"^[A-D]_|Baseline2")].pivot(index="model", columns="h", values="PR_AUC")
ax = piv.plot.bar(figsize=(9, 4.2), rot=20)
ax.set_ylabel("OOS PR-AUC"); ax.set_title("Model comparison — raw level alone dominates")
ax.grid(alpha=.3, axis="y"); ax.figure.tight_layout()
ax.figure.savefig(OUT / "model_comparison.png", dpi=110); plt.close(ax.figure)
print("wrote 3 experimental plots")
