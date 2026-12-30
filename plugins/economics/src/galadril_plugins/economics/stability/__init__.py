"""Quarterly BIS debt service and annual IMF outlook replay for France."""

from .analysis import Comparison, DebtService, Errors, analyze
from .bis import ACQUIRED_AT, Borrower, france_dsr, replay_bis
from .weo import WEO_ACQUIRED_AT, Outlook, growth_index, replay_weo

__all__ = [
    "ACQUIRED_AT",
    "WEO_ACQUIRED_AT",
    "Outlook",
    "growth_index",
    "replay_weo",
    "Borrower",
    "Comparison",
    "DebtService",
    "Errors",
    "analyze",
    "france_dsr",
    "replay_bis",
]
