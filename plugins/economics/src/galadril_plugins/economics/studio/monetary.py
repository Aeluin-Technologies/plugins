"""Controlled amendments to a linear quarterly monetary rule."""

from collections.abc import Callable

from galadril_plugin_sdk.frontend import (
    FrontendStudy,
    StudyDetail,
    StudyRun,
    StudyText,
)

from ..qpm import (
    Projection,
    QpmParameters,
    Quarter,
    Shock,
    new_keynesian,
    quarterly_projection,
)
from .text import QUARTERS, literal, pair

_SIMULATION = pair(
    "Closed economy in equilibrium before a one-quarter surprise of +0.25 percentage point in the annual rate rule. Each step is a quarter.",
    "Économie fermée initialement à l’équilibre. Choc de +0,25 point sur la règle de taux annuel au premier trimestre. Le pas est trimestriel.",
)
_LIMIT = pair(
    "Uncalibrated simulation. The results depend on the equations and exclude additional shocks.",
    "Simulation sans calibration empirique. Les résultats dépendent des équations et excluent tout choc ultérieur.",
)
_OUTPUT = pair("Output gap, log %", "Écart de production, % logarithmique")
_SOURCE = literal(
    "economics.qpm · quarterly_projection · Berg et al., IMF WP/06/81"
)
_SHOCK = (Shock(policy=0.25),) + (Shock(),) * 11


def _path(
    result: Projection, measure: Callable[[Quarter], float]
) -> tuple[float, ...]:
    return tuple(round(measure(q), 10) for q in result.path)


def _rule_runs(
    results: tuple[Projection, ...], measure: Callable[[Quarter], float]
) -> tuple[StudyRun, ...]:
    labels = (
        (
            "base",
            pair("Reference · φ = 2", "Référence · φ = 2"),
            pair(
                "The rule responds to expected inflation over the next year.",
                "La règle réagit à l’inflation attendue sur l’année suivante.",
            ),
        ),
        (
            "soft",
            pair("Weaker response · φ = 1.5", "Réaction faible · φ = 1,5"),
            pair(
                "Less feedback deepens the second-quarter output loss at the original impulse.",
                "Une réaction plus faible accentue la perte de production du deuxième trimestre pour le choc initial.",
            ),
        ),
        (
            "strong",
            pair("Stronger response · φ = 2.5", "Réaction forte · φ = 2,5"),
            pair(
                "More feedback cushions that loss but changes the subsequent recovery.",
                "Une réaction plus forte amortit cette perte et modifie la reprise qui suit.",
            ),
        ),
    )
    return tuple(
        StudyRun(id=key, name=name, note=note, values=_path(result, measure))
        for (key, name, note), result in zip(labels, results, strict=True)
    )


def _fixed(name: StudyText, value: StudyText) -> StudyDetail:
    return StudyDetail(name=name, values=(value,) * 3)


def _specification(results: tuple[Projection, ...]) -> tuple[StudyDetail, ...]:
    return (
        StudyDetail(
            name=pair("Specification revision", "Révision de la spécification"),
            values=tuple(
                literal(f"QPM-0.1.0/{key}")
                for key in ("base", "soft", "strong")
            ),
        ),
        StudyDetail(
            name=pair(
                "Contribution to rate rule", "Contribution à la règle de taux"
            ),
            values=tuple(literal(f"φ = {phi}") for phi in (2, 1.5, 2.5)),
        ),
        _fixed(
            pair("Variables", "Variables"),
            pair(
                "x output gap, π inflation, i nominal rate, r real rate, ε innovation",
                "x écart de production, π inflation, i taux nominal, r taux réel, ε innovation",
            ),
        ),
        _fixed(
            pair("Demand block", "Bloc de demande"),
            literal("xₜ = 0.1 xₜ₊₁ + 0.85 xₜ₋₁ − 0.1 rₜ₋₁"),
        ),
        _fixed(
            pair("Prices", "Prix"),
            literal("πₜ = 0.2 πₜ₊₄ + 0.8 πₜ₋₁ + 0.3 xₜ₋₁"),
        ),
        _fixed(
            pair("Rate rule", "Règle de taux"),
            literal(
                "iₜ = 0.5 iₜ₋₁ + 0.5 (Σⱼ₌₀…₃ πₜ₋ⱼ / 4 + φ Σⱼ₌₁…₄ πₜ₊ⱼ / 4 + 0.5 xₜ) + εₜ"
            ),
        ),
        _fixed(pair("Real rate", "Taux réel"), literal("rₜ = iₜ − πₜ₊₁")),
        StudyDetail(
            name=pair(
                "Max. equation residual at unit impulse",
                "Résidu maximal pour le choc unitaire",
            ),
            values=tuple(literal("≤ 10⁻⁹") for _ in results),
        ),
        StudyDetail(
            name=pair(
                "Stable and unstable root boundaries",
                "Bornes des racines stables et instables",
            ),
            values=tuple(
                literal(f"{p.stable_radius:.6f} / {p.unstable_radius:.6f}")
                for p in results
            ),
        ),
    )


def experiments() -> tuple[FrontendStudy, ...]:
    """Solve each specification once and compare different observable implications."""
    results = tuple(
        quarterly_projection(
            _SHOCK, parameters=QpmParameters(inflation_response=phi)
        )
        for phi in (2.0, 1.5, 2.5)
    )

    def output(q: Quarter) -> float:
        return q.output_gap

    runs = _rule_runs(results, output)
    monetary = FrontendStudy(
        id="monetary",
        title=pair("Monetary Policy", "Politique monétaire"),
        context=pair(
            "How does a rate increase affect inflation? A tighter stance slows demand. Prices then adjust with a lag.",
            "Comment une hausse de taux agit-elle sur l’inflation ? Le resserrement freine la demande. Les prix s’ajustent ensuite avec retard.",
        ),
        assumptions=_SIMULATION,
        uncertainty=_LIMIT,
        unit=pair(
            "Inflation deviation, annualised pp",
            "Écart d’inflation, points annualisés",
        ),
        source=_SOURCE,
        periods=QUARTERS,
        runs=_rule_runs(results, lambda q: q.inflation),
    )
    editor = FrontendStudy(
        id="editor",
        title=pair(
            "Scientific Model Editor", "Éditeur de modèles scientifiques"
        ),
        context=pair(
            "Change the inflation response in B, then edit the shock size. Scientific mode compares equations and diagnostics. These local alternatives leave the approved model unchanged.",
            "Modifiez la réaction à l’inflation en B puis la taille du choc. Le mode scientifique compare les équations et les diagnostics. Ces variantes locales préservent le modèle approuvé.",
        ),
        assumptions=_SIMULATION,
        uncertainty=_LIMIT,
        unit=_OUTPUT,
        source=_SOURCE,
        periods=QUARTERS,
        runs=runs,
        linear=True,
        details=_specification(results),
    )
    nk = new_keynesian(_SHOCK)
    models = FrontendStudy(
        id="models",
        title=pair("Model Observatory", "Observatoire des modèles"),
        context=pair(
            "How long does the output loss last? The model with lagged demand keeps responding after the shock ends.",
            "Combien de temps dure la baisse de production ? Le modèle à demande retardée continue de réagir après le choc.",
        ),
        assumptions=_SIMULATION,
        uncertainty=pair(
            "Equations and rate rules differ. Comparing paths does not isolate a single parameter.",
            "Les équations et les règles de taux diffèrent. Comparer les trajectoires ne permet pas d’isoler un paramètre.",
        ),
        source=literal("economics.qpm · quarterly_projection / new_keynesian"),
        unit=_OUTPUT,
        periods=QUARTERS,
        runs=(
            StudyRun(
                id="hybrid",
                name=literal("QPM"),
                note=pair(
                    "Lagged and expected demand.",
                    "Demande passée et anticipée.",
                ),
                values=runs[0].values,
            ),
            StudyRun(
                id="nk",
                name=pair("New Keynesian", "Néo-keynésien"),
                note=pair(
                    "Forward-looking demand without persistence.",
                    "Demande anticipée sans persistance.",
                ),
                values=_path(nk, output),
            ),
        ),
    )
    scenarios = FrontendStudy(
        id="scenarios",
        title=pair("Scenario Lab", "Laboratoire de scénarios"),
        context=pair(
            "Compare shocks of different origins. In B, −1 reverses the selected shock and 0 removes it.",
            "Comparez des chocs d’origines différentes. En B, −1 inverse le choc choisi et 0 l’annule.",
        ),
        assumptions=pair(
            "QPM at equilibrium. Each shock lasts one quarter. Each series shows the deviation from no shock.",
            "QPM à l’équilibre. Chaque choc dure un trimestre. Chaque série mesure l’écart au scénario sans choc.",
        ),
        uncertainty=_LIMIT,
        unit=_OUTPUT,
        source=_SOURCE,
        periods=QUARTERS,
        linear=True,
        runs=tuple(
            StudyRun(
                id=key,
                name=name,
                note=note,
                values=_path(
                    quarterly_projection((shock,) + (Shock(),) * 11), output
                ),
            )
            for key, name, note, shock in (
                (
                    "rate",
                    pair("Tighter policy", "Resserrement"),
                    pair(
                        "Rate rule +25 basis points.",
                        "Règle de taux +25 points de base.",
                    ),
                    Shock(policy=0.25),
                ),
                (
                    "cost",
                    pair("Price pressure", "Tension sur les prix"),
                    pair(
                        "Supply shock +0.25 annualised pp.",
                        "Choc d’offre +0,25 point annualisé.",
                    ),
                    Shock(supply=0.25),
                ),
                (
                    "spending",
                    pair("More spending", "Dépense accrue"),
                    pair(
                        "Demand shock +0.25 log %.",
                        "Choc de demande +0,25 % logarithmique.",
                    ),
                    Shock(demand=0.25),
                ),
            )
        ),
    )
    causal = FrontendStudy(
        id="causal",
        title=pair("Causal Explorer", "Explorateur causal"),
        context=pair(
            "In this model, the policy rate affects the real rate, next quarter’s spending and then prices. Compare the same economy with and without a single intervention.",
            "Dans ce modèle, le taux directeur agit sur le taux réel, puis sur la dépense du trimestre suivant et sur les prix. Comparez la même économie avec et sans intervention.",
        ),
        assumptions=_SIMULATION,
        uncertainty=pair(
            "Structural counterfactual only. No causal effect has been identified in observed data.",
            "Contrefactuel structurel uniquement. Aucun effet causal n’a été identifié dans les données observées.",
        ),
        source=_SOURCE,
        unit=_OUTPUT,
        periods=QUARTERS,
        runs=(
            StudyRun(
                id="control",
                name=pair("No intervention", "Sans intervention"),
                note=pair("No shocks.", "Aucun choc."),
                values=_path(quarterly_projection((Shock(),) * 12), output),
            ),
            StudyRun(
                id="treatment",
                name=pair("Rate intervention", "Intervention sur le taux"),
                note=pair(
                    "The difference is the conditional effect.",
                    "La différence représente l’effet conditionnel.",
                ),
                values=runs[0].values,
            ),
        ),
    )
    return monetary, scenarios, causal, models, editor
