from dprof.cli import main

from conftest import FakeTTS


def test_guide_prints_syntax(capsys):
    assert main(["guide"]) == 0
    out = capsys.readouterr().out
    assert "plot" in out and "proof" in out and "{" in out


def test_outline_prints_template(capsys):
    assert main(["outline"]) == 0
    assert "Scaletta" in capsys.readouterr().out


def test_build_missing_file(tmp_path, capsys):
    assert main(["build", str(tmp_path / "manca.dp")]) == 2
    assert "non trovato" in capsys.readouterr().out.lower()


def test_build_ok_and_preview_path(tmp_path, capsys):
    script = tmp_path / "l.dp"
    script.write_text("lezione: Cli\n# A\nCiao a tutti.\n", encoding="utf-8")
    out = tmp_path / "out"
    assert main(["build", str(script), "--out", str(out)], tts=FakeTTS(tmp_path / "f")) == 0
    printed = capsys.readouterr().out
    assert "Cli" in printed and len(printed.splitlines()) <= 12
    assert main(["preview", str(out / "cli"), "--no-open"]) == 0
    assert "index.html" in capsys.readouterr().out


def test_build_errors_return_1(tmp_path, capsys):
    script = tmp_path / "l.dp"
    script.write_text("# A\nCiao {zz}a.\n", encoding="utf-8")
    assert main(["build", str(script), "--out", str(tmp_path / "o")], tts=FakeTTS(tmp_path / "f")) == 1
    assert "riga 2" in capsys.readouterr().out


def test_study_prints_markdown(tmp_path, capsys):
    script = tmp_path / "l.dp"
    script.write_text('lezione: S\n# A\n@d = def "Termine" $a$\nCiao {d}qui.\n', encoding="utf-8")
    assert main(["study", str(script)]) == 0
    assert "Termine" in capsys.readouterr().out


def test_estimate_prints_total_and_target(tmp_path, capsys):
    script = tmp_path / "l.dp"
    script.write_text("lezione: Cli\ndurata: 1\n\n# A\n" + "Uno due tre quattro cinque. " * 40 + "\n\n# B\nCiao.\n", encoding="utf-8")
    assert main(["estimate", str(script)]) == 0
    out = capsys.readouterr().out
    assert "Stima" in out and "obiettivo 1:00" in out and "taglia" in out
    assert "A" in out and len(out.splitlines()) <= 6


def test_estimate_missing_file(tmp_path, capsys):
    assert main(["estimate", str(tmp_path / "x.dp")]) == 2


def test_check_reports_problems_and_exit_code(tmp_path, capsys, monkeypatch):
    import dprof.check as check
    (tmp_path / "index.html").write_text("<html></html>", encoding="utf-8")
    monkeypatch.setattr(check, "run_check", lambda p: [check.Problem(2, "Gram", "piena", "riduzione automatica al 55%")])
    assert main(["check", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "Slide 2" in out and "55%" in out


def test_check_clean_lesson(tmp_path, capsys, monkeypatch):
    import dprof.check as check
    (tmp_path / "index.html").write_text("<html></html>", encoding="utf-8")
    monkeypatch.setattr(check, "run_check", lambda p: [])
    assert main(["check", str(tmp_path / "index.html")]) == 0
    assert "Nessun problema" in capsys.readouterr().out


def test_check_without_a_browser_explains(tmp_path, capsys, monkeypatch):
    import dprof.check as check

    def boom(p):
        raise RuntimeError("serve Microsoft Edge o Google Chrome")
    (tmp_path / "index.html").write_text("<html></html>", encoding="utf-8")
    monkeypatch.setattr(check, "run_check", boom)
    assert main(["check", str(tmp_path)]) == 2
    assert "Edge" in capsys.readouterr().out
