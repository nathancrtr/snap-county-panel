"""The months and flags the page reads, kept apart from it so another reader of the panel can use the same ones.

The headline's end month, the months before the baseline that the page's axis starts from, the November step, and the flags that keep a month from being an end month.
"""

HEADLINE_END = "2026-06"
PRE_MONTHS = ("2025-01", "2025-02", "2025-03", "2025-04", "2025-05", "2025-06", "2025-07")
STEP_FROM, STEP_TO = "2025-10", "2025-12"  # the November step, read as October to December: the benefit lapse (2025-10-01 to 2025-11-12) and, in many states, the first month of OBBBA's rules
# An end month whose rows carry one of these is skipped by the page's headline.
BAD_END_FLAGS = ("shutdown_nov2025", "issuance_delayed", "unexplained_spike", "disaster_period")
