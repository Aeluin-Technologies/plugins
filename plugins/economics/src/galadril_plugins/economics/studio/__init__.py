"""Generate the signed release's bilingual Studio projection offline."""

from galadril_plugin_sdk.frontend import FrontendDescriptor, FrontendEntry

from .agent_paths import agents
from .monetary import experiments
from .observations import forecasts, nowcasting, overview, regions
from .scenarios import budgets, distribution, energy


def descriptor() -> FrontendDescriptor:
    """Compute release exhibits, without granting remote execution or changing a model."""
    monetary, scenarios, causal, models, editor = experiments()
    return FrontendDescriptor(
        version=1,
        permission="view",
        actions=(),
        entries=(
            FrontendEntry(
                id="economics",
                kind="page",
                title="Economic Observatory · Observatoire économique",
                route="/extensions/economics",
                icon="chart",
                studies=(
                    overview(),
                    nowcasting(),
                    forecasts(),
                    regions(),
                    monetary,
                    *budgets(),
                    energy(),
                    distribution(),
                    scenarios,
                    agents(),
                    causal,
                    models,
                    editor,
                ),
            ),
        ),
    )


__all__ = ["descriptor"]
