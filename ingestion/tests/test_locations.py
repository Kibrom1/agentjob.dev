import pytest

from agentjobs_ingest.locations import canonical_location


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("San Francisco", "San Francisco, CA"),
        ("San Francisco, California", "San Francisco, CA"),
        ("New York City, New York", "New York, NY"),
        ("Hybrid - San Francisco", "San Francisco, CA"),
        ("Hybrid - London, Berlin", "London, UK | Berlin, Germany"),
        ("New York, NY; New York City, NY | Seattle, Washington", "New York, NY | Seattle, WA"),
        ("Washington, D.C.", "Washington, DC"),
        ("Remote - Germany", "Remote - Germany"),
        ("Kuwait City, Kuwait", "Kuwait City, Kuwait"),
        ("", ""),
    ],
)
def test_canonical_location(raw, expected):
    assert canonical_location(raw) == expected
