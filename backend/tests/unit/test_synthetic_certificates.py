from evals.certificates import CASES, DATA, render


def test_the_committed_files_match_the_generator() -> None:
    expected = {case.name: render(case) for case in CASES}

    assert {path.stem for path in DATA.iterdir()} == set(expected)
    for name, (pdf, answers) in expected.items():
        assert (DATA / f"{name}.pdf").read_bytes() == pdf, name
        assert (DATA / f"{name}.json").read_text(encoding="utf-8") == answers, name
