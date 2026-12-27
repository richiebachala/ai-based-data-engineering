"""ch09_coding_agents/test_gen.py: dbt data tests from a profile."""


def tests_for(col: dict) -> list:
    """col: one column profile (name, null_pct, distinct, rows,
    values). Returns the data_tests list for that column."""
    tests = []
    if col["null_pct"] == 0:
        tests.append("not_null")
    if col["distinct"] == col["rows"]:
        tests.append("unique")
    if col["values"] and len(col["values"]) <= 10:
        tests.append({"accepted_values": {
            "arguments": {"values": sorted(col["values"])}}})
    return tests


def columns_yaml(profile: list[dict]) -> list[dict]:
    """The columns: block of a dbt properties file, proposed tests only."""
    return [{"name": c["name"], "data_tests": t}
            for c in profile if (t := tests_for(c))]


if __name__ == "__main__":  # python -m ch09_coding_agents.test_gen TABLE
    import sys

    import yaml

    from ch10_ingestion.profile import profile
    cols = columns_yaml(profile(sys.argv[1]))
    print(yaml.safe_dump({"columns": cols}, sort_keys=False), end="")
