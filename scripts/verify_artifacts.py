"""Validate that committed artifacts form a self-consistent paper package."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "cifer_results"
DATA = ROOT / "data"
REPOSITORY_URL = "https://github.com/NJUWallSpider/SystemModeling"
METHODS = {
    "equal_weight",
    "mv",
    "yang_ga",
    "yang_exact",
    "reg_exact",
    "dro_exact",
}
REQUIRED_RESULTS = {
    "bootstrap.csv",
    "manifest.json",
    "monthly_results.csv",
    "performance.csv",
    "probability_diagnostics.csv",
    "sensitivity.csv",
    "solver_audit.csv",
    "weights.csv",
    "yang_replication.csv",
    "yang_replication_metadata.json",
}
REQUIRED_FIGURES = {
    "fig1_cumulative_wealth_column.pdf",
    "fig2_solver_audit.pdf",
    "fig3_probability_shift_column.pdf",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65_536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    missing = sorted(
        name for name in REQUIRED_RESULTS | REQUIRED_FIGURES if not (RESULTS / name).is_file()
    )
    require(not missing, f"missing committed artifacts: {missing}")

    manifest = json.loads((RESULTS / "manifest.json").read_text(encoding="utf-8"))
    require(manifest.get("repository") == REPOSITORY_URL, "manifest repository URL differs")
    require(manifest.get("months") == 429, "unexpected full-sample length")
    require(manifest.get("out_of_sample_months") == 369, "unexpected test length")
    require(manifest["config"]["random_seed"] == 20260808, "unexpected experiment seed")
    for name, expected_hash in manifest["data_sha256"].items():
        require(sha256(DATA / name) == expected_hash, f"input hash differs for {name}")

    performance = pd.read_csv(RESULTS / "performance.csv")
    require(set(performance["method"]) == METHODS, "performance method set differs")
    require(np.isfinite(performance.select_dtypes(include="number")).all().all(), "nonfinite metric")

    monthly = pd.read_csv(RESULTS / "monthly_results.csv")
    require(len(monthly) == 369, "monthly results do not contain 369 test months")

    audit = pd.read_csv(RESULTS / "solver_audit.csv")
    require(len(audit) == 369, "solver audit does not contain 369 windows")
    require((audit["exact_minus_ga"] >= -1e-10).all(), "GA exceeds exact objective")

    bootstrap = pd.read_csv(RESULTS / "bootstrap.csv")
    require(set(bootstrap["baseline"]) == METHODS - {"dro_exact"}, "bootstrap baselines differ")
    require((bootstrap["sharpe_ci_low"] <= bootstrap["sharpe_ci_high"]).all(), "invalid Sharpe CI")

    sensitivity = pd.read_csv(RESULTS / "sensitivity.csv")
    gamma = set(sensitivity.loc[sensitivity["parameter"] == "gamma", "value"])
    confidence = set(sensitivity.loc[sensitivity["parameter"] == "confidence", "value"])
    require(gamma == {0.0, 1e-4, 1e-3, 1e-2}, "gamma grid differs")
    require(confidence == {0.90, 0.95, 0.99}, "confidence grid differs")

    replication = pd.read_csv(RESULTS / "yang_replication.csv")
    require(len(replication) == 4, "Yang replication must contain four methods")
    replication_meta = json.loads(
        (RESULTS / "yang_replication_metadata.json").read_text(encoding="utf-8")
    )
    require(replication_meta.get("repository") == REPOSITORY_URL, "replication URL differs")
    require(
        replication_meta["maximum_absolute_covariance_error"] < 1e-14,
        "moment-matched covariance audit failed",
    )

    require((ROOT / "paper/cifer2026_paper.tex").is_file(), "paper source missing")
    require((ROOT / "paper/cifer2026_paper.pdf").is_file(), "compiled paper missing")
    print("Artifact verification passed: inputs, outputs, figures, and paper are consistent.")


if __name__ == "__main__":
    main()
