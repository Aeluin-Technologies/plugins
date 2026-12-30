"""Current-vintage indicators and predictive distributions."""

from itertools import pairwise

from galadril_plugin_sdk.frontend import (
    FrontendStudy,
    StudyDetail,
    StudyRun,
    StudyText,
)

from . import snapshot
from .text import EA, FR, GDP, literal, pair

_FIXED = pair(
    "The area includes France. The two samples overlap.",
    "La zone inclut la France. Les deux échantillons se recoupent.",
)
_VINTAGE = pair(
    "Eurostat can revise these observations. Differences between growth rates are in percentage points.",
    "Eurostat peut réviser ces observations. Les écarts de taux sont en points de pourcentage.",
)
_FORECASTS = literal(
    "Eurostat · NAMQ_10_GDP, STS_INPR_M, PRC_HICP_MINR, UNE_RT_M · 2026-12-30 22:46:07 UTC · economics.forecasts"
)


def _growth(levels: tuple[float, ...]) -> tuple[float, ...]:
    return tuple(round(100 * (b / a - 1), 8) for a, b in pairwise(levels))


def overview() -> FrontendStudy:
    """Display same-vintage quarter-on-quarter growth."""
    return FrontendStudy(
        id="overview",
        title=pair("Economic Overview", "Vue d’ensemble de l’économie"),
        context=pair(
            "Did production rise? France’s output fell in the latest quarter while the wider euro area grew. A negative rate means less output than last quarter.",
            "La production a-t-elle augmenté ? Au dernier trimestre, elle a reculé en France et progressé dans la zone euro. Un taux négatif indique un recul par rapport au trimestre précédent.",
        ),
        assumptions=pair(
            "Observed GDP at chained volumes, 2020 reference. Seasonal and calendar effects removed.",
            "PIB observé en volumes chaînés, référence 2020, corrigé des variations saisonnières et des jours ouvrables.",
        ),
        uncertainty=_VINTAGE,
        unit=GDP,
        source=literal(
            "Eurostat · NAMQ_10_GDP · CLV20_MEUR.SCA.B1GQ · 2026-12-30 · 100 × (Yₜ / Yₜ₋₁ − 1)"
        ),
        periods=snapshot.GDP_PERIODS[1:],
        runs=(
            StudyRun(
                id="fr",
                name=FR,
                note=pair("National accounts.", "Comptes nationaux."),
                values=_growth(snapshot.GDP_FR),
            ),
            StudyRun(
                id="ea", name=EA, note=_FIXED, values=_growth(snapshot.GDP_EA21)
            ),
        ),
    )


def regions() -> FrontendStudy:
    """Keep rates in comparable labor-force units."""
    return FrontendStudy(
        id="regions",
        title=pair("Countries & Regions", "Pays et régions"),
        context=pair(
            "What share of the labour force is looking for work? The latest unemployment rate is higher in France than in the euro area.",
            "Quelle part de la population active cherche un emploi ? Le dernier taux de chômage est plus élevé en France que dans la zone euro.",
        ),
        assumptions=pair(
            "Observed monthly unemployment, seasonally adjusted, all sexes and age groups combined.",
            "Chômage mensuel observé, corrigé des variations saisonnières, tous sexes et âges confondus.",
        ),
        uncertainty=_VINTAGE,
        unit=pair("% of the labour force", "% de la population active"),
        source=literal("Eurostat · UNE_RT_M · SA.TOTAL.PC_ACT.T · 2026-12-30"),
        periods=snapshot.UNEMPLOYMENT_PERIODS,
        runs=(
            StudyRun(
                id="fr",
                name=FR,
                note=pair(
                    "This excludes people outside the labour force.",
                    "Les personnes inactives sont exclues.",
                ),
                values=snapshot.UNEMPLOYMENT_FR,
            ),
            StudyRun(
                id="ea", name=EA, note=_FIXED, values=snapshot.UNEMPLOYMENT_EA21
            ),
        ),
    )


def nowcasting() -> FrontendStudy:
    """Compare methods at identical information cutoffs."""
    notes = {
        "dfm": pair(
            "Combines common movements in the indicators.",
            "Combine les mouvements communs aux indicateurs.",
        ),
        "midas": pair(
            "Weights monthly information to predict the quarter.",
            "Pondère les données mensuelles pour estimer le trimestre.",
        ),
        "bridge": pair(
            "Links monthly averages to quarterly growth.",
            "Relie les moyennes mensuelles à la croissance trimestrielle.",
        ),
        "mf_bvar": pair(
            "Uses a Bayesian regression on mixed frequencies.",
            "Utilise une régression bayésienne à fréquences mixtes.",
        ),
    }
    return FrontendStudy(
        id="nowcasting",
        title=pair("Nowcasting", "Estimation du trimestre en cours"),
        context=pair(
            "GDP for the current quarter has yet to be released. Compare methods within one area before comparing areas.",
            "Le PIB du trimestre en cours reste à publier. Comparez les méthodes pour une même zone avant de comparer les zones.",
        ),
        assumptions=pair(
            "Estimates use GDP through Q3 and October industrial production, consumer prices and unemployment. November and December are missing.",
            "Les estimations utilisent le PIB jusqu’au troisième trimestre et la production industrielle, les prix et le chômage d’octobre. Novembre et décembre manquent.",
        ),
        uncertainty=pair(
            "Models disagree. Their range is not a probability interval. These are research estimates.",
            "Les modèles divergent. Leur dispersion ne donne pas un intervalle de probabilité. Ces estimations sont expérimentales.",
        ),
        source=_FORECASTS,
        unit=GDP,
        periods=("2026Q4",),
        runs=tuple(
            StudyRun(
                id=f"{area}_{method}",
                name=literal(f"{area.upper()} · {method.upper()}"),
                note=notes[method],
                values=(growth,),
            )
            for area, data in (
                ("fr", snapshot.NOW_FR),
                ("ea21", snapshot.NOW_EA21),
            )
            for method, growth in data
        ),
    )


def _projection(
    code: str, area: StudyText, rows: tuple[tuple[float, float, float], ...]
) -> StudyRun:
    _, low, high = rows[0]
    bounds = f"[{low:.2f} ; {high:.2f}]".replace(".", ",")
    return StudyRun(
        id=code,
        name=area,
        note=pair(
            f"2026 Q4, central 90% interval [{low:.2f}, {high:.2f}]%.",
            f"2026 T4, intervalle central à 90 % {bounds} %.",
        ),
        values=tuple(value for value, _, _ in rows),
    )


def forecasts() -> FrontendStudy:
    """Include horizon-specific interval limits in scientific mode."""
    return FrontendStudy(
        id="forecasts",
        title=pair("Forecasts", "Prévisions"),
        context=pair(
            "Will production grow? The lines show model averages. Open scientific mode for the range of plausible outcomes at each horizon.",
            "La production va-t-elle croître ? Les courbes indiquent les moyennes du modèle. Le mode scientifique détaille les intervalles pour chaque horizon.",
        ),
        assumptions=pair(
            "Bayesian vector autoregression, quarterly through 2026 Q3. The October update is excluded here.",
            "Autorégression vectorielle bayésienne, données trimestrielles jusqu’au troisième trimestre 2026. La mise à jour d’octobre est exclue ici.",
        ),
        uncertainty=pair(
            "The central 90% predictive intervals include contractions. These experimental intervals may miss structural breaks.",
            "Les intervalles prédictifs centraux à 90 % incluent des contractions. Ces intervalles expérimentaux peuvent manquer les ruptures structurelles.",
        ),
        source=_FORECASTS,
        unit=GDP,
        periods=snapshot.FUTURE,
        runs=(
            _projection("fr", FR, snapshot.BVAR_FR),
            _projection("ea", EA, snapshot.BVAR_EA21),
        ),
        details=tuple(
            StudyDetail(
                name=literal(f"{quarter} · 90 %"),
                values=tuple(
                    literal(f"[{low:.3f} ; {high:.3f}]")
                    for _, low, high in (a, b)
                ),
            )
            for quarter, a, b in zip(
                snapshot.FUTURE,
                snapshot.BVAR_FR,
                snapshot.BVAR_EA21,
                strict=True,
            )
        ),
    )
