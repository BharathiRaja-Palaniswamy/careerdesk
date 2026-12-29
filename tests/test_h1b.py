"""H-1B history from the Department of Labor's LCA file: reading it, and what it changes."""

from datetime import date

import pytest

from careerdesk.jobs.company import weights
from careerdesk.jobs.h1b import BadFile, employer_key, summarize, yearly
from careerdesk.jobs.model import Posting

HEADER = ["CASE_NUMBER", "CASE_STATUS", "VISA_CLASS", "EMPLOYER_NAME", "SOC_CODE", "WAGE_RATE_OF_PAY_FROM", "WAGE_UNIT_OF_PAY"]


def row(status="Certified", visa="H-1B", employer="Stripe, Inc.", soc="15-1252.00", wage=200000, unit="Year"):
    return ("I-1", status, visa, employer, soc, wage, unit)


@pytest.mark.parametrize("name, key", [("Stripe, Inc.", "stripe"), ("OpenAI OpCo, LLC", "openai"),
                                       ("Anthropic, PBC", "anthropic"), ("Scale AI, Inc.", "scaleai")])
def test_legal_names_match_everyday_names(name, key):
    assert employer_key(name) == key


def test_only_certified_h1b_computer_jobs_count():
    rows = [row(), row(wage=100, unit="Hour"), row(status="Withdrawn"), row(visa="E-3 Australian"),
            row(soc="13-2011.00"), row(employer="OpenAI OpCo, LLC", wage=300000)]
    assert summarize(iter(rows), HEADER) == {"stripe": (2, 204000), "openai": (1, 300000)}  # median of 200,000 and 208,000


def test_wages_become_yearly():
    assert yearly("50", "Hour") == 104000 and yearly("$10,000", "Month") == 120000 and yearly("x", "Year") is None


def test_a_file_without_the_lca_columns_is_refused():
    with pytest.raises(BadFile, match="EMPLOYER_NAME"):
        summarize(iter([]), ["CASE_STATUS", "VISA_CLASS", "SOC_CODE", "WAGE_RATE_OF_PAY_FROM", "WAGE_UNIT_OF_PAY"])


def test_h1b_history_moves_the_company_weight_only_once_imported():
    kept = [(Posting(key="k", system="Greenhouse", company="Stripe", title="Frontend Engineer", location="SF", setup="",
                     url="https://x", posted="2026-10-01", description=""), "frontend", "2026-10-01")]
    today = date(2026, 11, 22)
    assert weights(kept, {}, today)["stripe"].score == 50  # no file imported: neutral
    assert weights(kept, {}, today, {"stripe": (120, 210000)})["stripe"].why == ["Sponsors H-1B: 120 filings for computer jobs"]
    assert weights(kept, {}, today, {"other": (5, None)})["stripe"].score == 35  # imported, and Stripe has none
