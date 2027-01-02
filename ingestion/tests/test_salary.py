import pytest

from agentjobs_ingest.models import Salary
from agentjobs_ingest.normalize import infer_workplace
from agentjobs_ingest.salary import salary_from_text


@pytest.mark.parametrize(
    ("text", "location", "expected"),
    [
        ("Annual Salary: £165,000—£190,000 GBP", "London, UK", Salary(165_000, 190_000, "GBP")),
        ("Local Pay Range $182,000—$250,208 USD", "United States", Salary(182_000, 250_208, "USD")),
        ("The base pay range for this role is $196,000 – $294,000.", "Hybrid - San Francisco", Salary(196_000, 294_000, "USD")),
        ("The base salary range is USD $200K to $240K.", "Remote", Salary(200_000, 240_000, "USD")),
        # One range per pay zone: the widest spread.
        ("Zone 1 Pay Range $182,000—$250,000 USD Zone 2 Pay Range $160,000—$220,000 USD", "US", Salary(160_000, 250_000, "USD")),
        # Two currencies cannot be combined.
        ("Salary: $200,000 - $250,000 USD. Salary in Canada: $210,000 - $260,000 CAD", "US", Salary(200_000, 250_000, "USD")),
    ],
)
def test_reads_a_stated_pay_range(text, location, expected):
    assert salary_from_text(text, location) == expected


@pytest.mark.parametrize(
    ("text", "location"),
    [
        ("We've raised $460M to date.", "San Francisco, CA"),
        ("A weekly lunch stipend of $75/£75.", "London"),
        ("Our customers spend $100,000 - $500,000 a year.", "San Francisco, CA"),
        ("On Target Earnings (OTE) pay range $200,000 - $300,000 USD", "US"),
        ("Salary range $40 - $60 per hour", "US"),
        # A bare dollar sign outside the US could be any dollar.
        ("Salary range: $150,000 - $200,000", "Toronto"),
        ("Salary range: $300,000 - $200,000 USD", "US"),
    ],
)
def test_prefers_no_salary_to_a_wrong_one(text, location):
    assert salary_from_text(text, location) is None


def test_a_hybrid_policy_counts_only_when_the_board_says_nothing():
    policy = "**Location-based hybrid policy:** we expect staff in an office 25% of the time."
    assert infer_workplace("London, UK", "London, UK", policy) == "hybrid"
    assert infer_workplace("Remote", "Remote", policy) == "remote"
    assert infer_workplace("London, UK", "London, UK", "Great team.") == "unspecified"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("This role can be remote.", "remote"),
        ("We welcome remote applicants located near our offices.", "remote"),
        ("This is a Hybrid role, based in Bengaluru.", "hybrid"),
        ("**Location: Germany (Remote/Hybrid)** - will require travel", "hybrid"),
        ("Experience with remote development environments.", "unspecified"),
        ("We run a hybrid cloud.", "unspecified"),
    ],
)
def test_reads_what_the_posting_says_about_the_role(text, expected):
    assert infer_workplace(None, "Berlin, Germany", text) == expected


def test_on_site_is_claimed_only_when_the_board_says_so():
    assert infer_workplace("OnSite", "Berlin, Germany") == "onsite"
    assert infer_workplace("Berlin, Germany", "Berlin, Germany") == "unspecified"


@pytest.mark.parametrize(
    "location",
    ["Bellevue, Washington", "Sunnyvale, California", "Palo Alto", "Los Angeles", "NYC", "SF"],
)
def test_reads_dollars_for_more_us_spellings(location: str) -> None:
    text = "The base salary range for this role is $180,000 - $240,000."
    assert salary_from_text(text, location) == Salary(180_000, 240_000, "USD")


def test_reads_a_currency_code_after_each_figure() -> None:
    text = "Pay range: $180,000 USD - $220,000 USD"
    assert salary_from_text(text, "Remote") == Salary(180_000, 220_000, "USD")


def test_skips_a_range_naming_two_currencies() -> None:
    assert salary_from_text("Pay range: $180,000 USD - $220,000 CAD", "Remote") is None


def test_bare_dollar_follows_the_first_place_when_it_has_its_own_dollar() -> None:
    text = "Salary range: $150,000 - $200,000"
    assert salary_from_text(text, "Toronto | New York") is None
    assert salary_from_text(text, "New York | Toronto") == Salary(150_000, 200_000, "USD")


@pytest.mark.parametrize(
    "text",
    [
        "The base salary range is between $150,000 and $200,000.",
        "The salary for this role is Between $150K and $200K.",
        "Base pay is between USD $150,000 and USD $200,000.",
        "The base salary range is between $150,000 - $200,000.",
    ],
)
def test_reads_a_range_written_as_between_and(text: str) -> None:
    assert salary_from_text(text, "San Francisco, CA") == Salary(150_000, 200_000, "USD")


def test_and_joins_two_figures_only_after_between() -> None:
    # Two separate amounts, such as a salary and a bonus pool, are not a range.
    assert salary_from_text("Salary of $150,000 and $200,000 in equity", "San Francisco, CA") is None
    # They also must not swallow the real range that follows.
    text = "Salary: $50,000 and $180,000 - $220,000"
    assert salary_from_text(text, "San Francisco, CA") == Salary(180_000, 220_000, "USD")
