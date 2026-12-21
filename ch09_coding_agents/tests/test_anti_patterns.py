"""Integer division: flagged on two counts, not once one side is cast."""
from ch09_coding_agents.anti_patterns import find_anti_patterns

BAD = ("select count(*) filter (where ts is null) / count(*) as s "
       "from t")
GOOD = ("select cast(count(*) filter (where ts is null) as double) "
        "/ count(*) as s from t")
STILL_INT = ("select cast(count(*) filter (where ts is null) as bigint) "
             "/ count(*) as s from t")


def test_two_counts_flagged():
    assert any("integer division" in h for h in find_anti_patterns(BAD))


def test_cast_to_double_passes():
    assert find_anti_patterns(GOOD) == []


def test_cast_to_bigint_still_flagged():
    assert any("integer division" in h
               for h in find_anti_patterns(STILL_INT))
