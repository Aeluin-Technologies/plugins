"""Projections for national accounts, networks and household decisions."""

from galadril_plugin_sdk.frontend import FrontendStudy, StudyRun

from ..heterogeneity import Family, simulate
from ..networks import DebtDrivers, france_scenario, project_debt
from .text import literal, pair


def budgets() -> tuple[FrontendStudy, FrontendStudy]:
    """Compare two distinct stress channels around the same debt baseline."""
    years = tuple(str(y) for y in range(2025, 2055))
    source = literal(
        "Eurostat · GOV_10DD_EDPT1 · FR.S13.GD.PC_GDP · 2024 · economics.networks.project_debt"
    )
    anchor = pair(
        "French public debt starts at 112.6% of GDP in 2024. Nominal GDP grows 2.5% annually, with no stock-flow adjustments.",
        "La dette publique française part de 112,6 % du PIB en 2024. Le PIB nominal croît de 2,5 % par an, sans ajustement de flux et de stocks.",
    )
    base = StudyRun(
        id="baseline",
        name=pair("Baseline", "Référence"),
        note=pair(
            "3% effective interest, 0.5% primary surplus.",
            "Taux effectif de 3 %, excédent primaire de 0,5 % du PIB.",
        ),
        values=tuple(round(100 * y.ratio, 7) for y in france_scenario().debt),
    )
    fiscal = FrontendStudy(
        id="fiscal",
        title=pair("Fiscal Policy", "Politique budgétaire"),
        context=pair(
            "How does the annual budget affect the path of debt? A primary surplus means receipts exceed spending before interest.",
            "Comment le budget annuel agit-il sur la dette ? Un excédent primaire signifie que les recettes dépassent les dépenses hors intérêts.",
        ),
        assumptions=anchor,
        uncertainty=pair(
            "A mechanical projection with fixed growth ignores the effect of spending on activity.",
            "Cette projection mécanique à croissance fixe ignore l’effet des dépenses sur l’activité.",
        ),
        unit=pair("Gross public debt, % GDP", "Dette publique brute, % du PIB"),
        source=source,
        periods=years,
        runs=(
            base,
            StudyRun(
                id="balanced",
                name=pair("Primary balance", "Solde primaire nul"),
                note=pair(
                    "No surplus to offset interest.",
                    "Aucun excédent pour compenser les intérêts.",
                ),
                values=tuple(
                    round(100 * y.ratio, 7)
                    for y in project_debt(
                        1.126, (DebtDrivers(0.03, 0.025, 0.0),) * 30
                    )
                ),
            ),
        ),
    )
    stress = FrontendStudy(
        id="financial",
        title=pair("Financial Stability", "Stabilité financière"),
        context=pair(
            "How much extra budget effort would keep public debt from rising if financing became more expensive?",
            "Quel effort budgétaire supplémentaire stabiliserait la dette publique si le financement devenait plus coûteux ?",
        ),
        assumptions=anchor,
        uncertainty=pair(
            "Sovereign refinancing stress only. Immediate repricing exaggerates short-term exposure for fixed-rate debt. No default probability is estimated.",
            "Simulation limitée au refinancement souverain. Une révision immédiate des taux surestime l’exposition à court terme de la dette à taux fixe. Aucune probabilité de défaut n’est estimée.",
        ),
        unit=pair(
            "Stabilising primary surplus, % GDP",
            "Excédent primaire stabilisant, % du PIB",
        ),
        source=source,
        periods=years,
        runs=tuple(
            StudyRun(
                id=f"rate{r}",
                name=literal(f"{r} %"),
                note=pair(
                    "Effective interest on the full stock. Actual surplus stays at 0.5% of GDP.",
                    "Taux effectif sur tout le stock. L’excédent réalisé reste à 0,5 % du PIB.",
                ),
                values=tuple(
                    round(100 * y.stabilizing_surplus, 7)
                    for y in project_debt(
                        1.126, (DebtDrivers(r / 100, 0.025, 0.005),) * 30
                    )
                ),
            )
            for r in (3, 4, 5)
        ),
    )
    return fiscal, stress


def energy() -> FrontendStudy:
    """Expose gross output rather than double-counting it as value added."""
    result = france_scenario()
    sectors = dict(
        zip(result.sectors, result.response.output_change, strict=True)
    )
    return FrontendStudy(
        id="energy",
        title=pair("Energy & Sectoral Analysis", "Énergie et secteurs"),
        context=pair(
            "If final demand for energy rose by one million euros, which French suppliers would need to produce more? Compare selected sectors.",
            "Si la demande finale d’énergie augmentait d’un million d’euros, quels fournisseurs français devraient produire davantage ? Comparez les secteurs proposés.",
        ),
        assumptions=pair(
            "France, 2023 production network. Fixed prices and input shares. Demand increases in electricity, gas and steam.",
            "Réseau de production français de 2023. Prix et coefficients fixes. La demande augmente pour l’électricité, le gaz et la vapeur.",
        ),
        uncertainty=pair(
            "Gross output includes intermediate purchases. Adding sectors would overstate the change in GDP.",
            "La production brute inclut les achats intermédiaires. Additionner les secteurs surestimerait la variation du PIB.",
        ),
        source=literal(
            "Eurostat · FIGARO NAIO_10_FCP_II4 · FR 2023 · economics.networks.france_scenario"
        ),
        unit=pair(
            "Additional output, € million", "Production supplémentaire, M€"
        ),
        periods=("2023",),
        runs=tuple(
            StudyRun(
                id=code.lower(),
                name=name,
                note=pair(
                    f"NACE {code}, direct and indirect effects.",
                    f"NACE {code}, effets directs et indirects.",
                ),
                values=(round(sectors[code], 9),),
            )
            for code, name in (
                ("D", pair("Energy", "Énergie")),
                ("C", pair("Manufacturing", "Industrie manufacturière")),
                ("H", pair("Transport", "Transports")),
                ("F", literal("Construction")),
                ("B", pair("Mining", "Industries extractives")),
            )
        ),
    )


def distribution() -> FrontendStudy:
    """Report persistent earnings groups at a common horizon."""
    result = simulate(Family.HANK_TWO, (0.01,) + (0.0,) * 19)
    return FrontendStudy(
        id="distribution",
        title=pair("Distributional Analysis", "Analyse distributive"),
        context=pair(
            "Who cuts consumption when taxes rise? Compare deviations from each earnings group’s usual consumption.",
            "Qui réduit sa consommation quand l’impôt augmente ? Comparez les écarts à la consommation habituelle de chaque groupe de revenus.",
        ),
        assumptions=pair(
            "Two-asset simulation. A one-point tax on earnings for one quarter funds public purchases. Equal group weights.",
            "Simulation à deux actifs. Un point de taxe sur les revenus du travail pendant un trimestre finance des achats publics. Les groupes ont le même poids.",
        ),
        uncertainty=pair(
            "Sensitive to asset grid resolution. This experiment cannot rank actual households by welfare loss.",
            "Le résultat dépend du maillage des actifs. Cette expérience ne permet pas de classer les ménages réels selon leur perte de bien-être.",
        ),
        source=literal("economics.heterogeneity · HANK_TWO · 9 × 20"),
        unit=pair(
            "Consumption change, % baseline GDP per capita",
            "Variation de consommation, % du PIB initial par habitant",
        ),
        periods=tuple(f"Q{i}" for i in range(1, 21)),
        runs=tuple(
            StudyRun(
                id=key,
                name=name,
                note=pair(
                    "Group membership can change.",
                    "La composition du groupe peut évoluer.",
                ),
                values=tuple(round(100 * x, 8) for x in series),
            )
            for key, name, series in (
                (
                    "low",
                    pair("Lower earnings", "Revenus faibles"),
                    result.low_income,
                ),
                (
                    "high",
                    pair("Higher earnings", "Revenus élevés"),
                    result.high_income,
                ),
            )
        ),
    )
