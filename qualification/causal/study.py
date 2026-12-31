"""Private offline comparison of two Amarth adapters and a PLR comparator."""

from fractions import Fraction
from importlib import import_module
from importlib.metadata import version
from itertools import product
from typing import Protocol, runtime_checkable

import numpy as np

type Index = np.ndarray[tuple[int, ...], np.dtype[np.int64]]
type Row = tuple[Fraction, Fraction, Fraction]

_VERSIONS = {
    "dowhy": "0.14",
    "econml": "0.17.0",
    "doubleml": "0.11.5",
    "numpy": "2.5.4",
    "pandas": "3.1.0",
    "scipy": "1.18.1",
    "scikit-learn": "1.9.1",
    "lightgbm": "4.7.0",
    "statsmodels": "0.15.0",
    "networkx": "3.7",
    "joblib": "1.6.0",
    "optuna": "5.0.0",
    "plotly": "7.3.0",
    "seaborn": "0.13.2",
    "matplotlib": "3.11.2",
    "narwhals": "2.27.1",
    "packaging": "26.3",
}


def validate_versions() -> None:
    """Reject drift before importing optional estimators."""
    for name, pin in _VERSIONS.items():
        if version(name) != pin:
            raise RuntimeError(f"Version drift in {name}")


def _cells() -> tuple[Row, ...]:
    rows: list[Row] = []
    for z, u, e in product((-1, 1), repeat=3):
        dose = Fraction(2 + z + 3 * u, 4)
        rows.append((Fraction(z), dose, 3 * dose + z + Fraction(e, 4)))
    return tuple(rows)


def oracle() -> tuple[Fraction, Fraction]:
    """Enumerate both intervention outcomes and the omitted-variable slope."""
    cells = _cells()
    n = len(cells)
    mean_d = sum((d for _, d, _ in cells), Fraction()) / n
    mean_y = sum((y for _, _, y in cells), Fraction()) / n
    cross = sum(((d - mean_d) * (y - mean_y) for _, d, y in cells), Fraction())
    spread = sum(((d - mean_d) ** 2 for _, d, _ in cells), Fraction())
    effects = [
        Fraction(3 + z) + Fraction(e, 4) - (z + Fraction(e, 4))
        for z, _, e in product((-1, 1), repeat=3)
    ]
    return sum(effects, Fraction()) / n, cross / spread


class _Plr(Protocol):
    coef: np.ndarray[tuple[int, ...], np.dtype[np.float64]]

    def set_sample_splitting(
        self, all_smpls: list[tuple[Index, Index]]
    ) -> object: ...
    def fit(self, *, n_jobs_cv: int) -> object: ...


@runtime_checkable
class _DoubleML(Protocol):
    def DoubleMLData(
        self, data: object, *, y_col: str, d_cols: str, x_cols: list[str]
    ) -> object: ...
    def DoubleMLPLR(
        self,
        data: object,
        *,
        ml_l: object,
        ml_m: object,
        n_folds: int,
        score: str,
        draw_sample_splitting: bool,
    ) -> _Plr: ...


@runtime_checkable
class _Linear(Protocol):
    def LinearRegression(self) -> object: ...


def _plr(frame: object) -> float:
    engine = import_module("doubleml")
    linear = import_module("sklearn.linear_model")
    if not isinstance(engine, _DoubleML) or not isinstance(linear, _Linear):
        raise RuntimeError("Missing PLR provider")
    data = engine.DoubleMLData(frame, y_col="y", d_cols="d", x_cols=["z"])
    model = engine.DoubleMLPLR(
        data,
        ml_l=linear.LinearRegression(),
        ml_m=linear.LinearRegression(),
        n_folds=2,
        score="partialling out",
        draw_sample_splitting=False,
    )
    first = np.arange(2048, dtype=np.int64)
    second = first + 2048
    model.set_sample_splitting([(first, second), (second, first)])
    model.fit(n_jobs_cv=1)
    if model.coef.shape != (1,):
        raise ValueError("Expected one effect")
    return float(model.coef.item())


@runtime_checkable
class _Pandas(Protocol):
    def DataFrame(
        self, data: list[tuple[float, float, float]], *, columns: list[str]
    ) -> object: ...


class _Mean(Protocol):
    ate: float
    adjustment: tuple[str, ...] | None


class _Conditional(Protocol):
    ate: float
    conditioning: tuple[str, ...]
    modifier_slope: float | None


class _Backdoor(Protocol):
    def estimate_effect(
        self, frame: object, graph: object, treatment: str, outcome: str
    ) -> _Mean | None: ...


class _Heterogeneous(Protocol):
    def estimate_effect(
        self,
        frame: object,
        treatment: str,
        outcome: str,
        *,
        dag: object,
        pre_treatment_modifier: str,
        contrast: tuple[float, float],
    ) -> _Conditional | None: ...


@runtime_checkable
class _DoWhyBridge(Protocol):
    def DowhyEstimator(self, *, refutation_simulations: int) -> _Backdoor: ...


@runtime_checkable
class _EconMLBridge(Protocol):
    UnsupportedTreatmentContrast: type[ValueError]

    def EmbeddingConfounderEstimator(
        self, *, refutation_simulations: int
    ) -> _Heterogeneous: ...


def fit() -> dict[str, float]:
    """Use Amarth's actual graph and support checks on the fixed design."""
    from amarth.experiment import Hypothesis

    pd = import_module("pandas")
    dowhy = import_module("amarth.estimation.dowhy")
    econml = import_module("amarth.estimation.heterogeneous")
    if (
        not isinstance(pd, _Pandas)
        or not isinstance(dowhy, _DoWhyBridge)
        or not isinstance(econml, _EconMLBridge)
    ):
        raise RuntimeError("Missing Amarth adapter")
    frame = pd.DataFrame(
        [(float(z), float(d), float(y)) for z, d, y in _cells()] * 512,
        columns=["z", "d", "y"],
    )
    graph = Hypothesis.model_validate(
        dict(
            name="linear",
            edges=[dict(source=s, target=t) for s, t in ("zd", "zy", "dy")],
        )
    ).adjustment_graph("d", "y")
    if isinstance(graph, str):
        raise ValueError(graph)
    result = dowhy.DowhyEstimator(refutation_simulations=0).estimate_effect(
        frame, graph, "d", "y"
    )
    if result is None or result.adjustment != ("z",):
        raise ValueError("Unidentified backdoor")
    estimator = econml.EmbeddingConfounderEstimator(refutation_simulations=0)
    try:
        estimator.estimate_effect(
            frame,
            "d",
            "y",
            dag=graph,
            pre_treatment_modifier="z",
            contrast=(0.0, 1.25),
        )
    except econml.UnsupportedTreatmentContrast:
        pass
    else:
        raise ValueError("Missing support refusal")
    conditional = estimator.estimate_effect(
        frame,
        "d",
        "y",
        dag=graph,
        pre_treatment_modifier="z",
        contrast=(0.0, 1.0),
    )
    if (
        conditional is None
        or conditional.conditioning != ("z",)
        or conditional.modifier_slope is None
    ):
        raise ValueError("Missing conditional effect")
    return {
        "dowhy": result.ate,
        "econml": conditional.ate,
        "modifier": conditional.modifier_slope,
        "doubleml": _plr(frame),
    }
