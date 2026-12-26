from trcall import explore, retry


def shop(attempts):
    def scenario(chaos):
        paid = []
        charge = retry(attempts, delay=0)(chaos(lambda: paid.append(1)))
        charge()
        assert paid == [1]
    return scenario


def test_finds_weakness_and_confirms_fix():
    assert not explore(shop(2), max_faults=2).ok
    assert explore(shop(3), max_faults=2).ok


def test_counts_every_pattern():
    def two_calls(chaos):
        f = chaos(lambda: 1)
        for _ in range(2):
            try:
                f()
            except ConnectionError:
                pass

    report = explore(two_calls, errors=[ConnectionError], max_faults=2)
    assert report.runs == 4 and report.ok


def test_limit_is_not_a_pass():
    report = explore(shop(3), max_runs=2)
    assert not report.ok and "stopped early" in str(report)
