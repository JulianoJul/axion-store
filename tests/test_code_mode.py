from __future__ import annotations

from pathlib import Path

from scripts.code_mode import (
    check_mode,
    harvest_comments,
    strip_comments,
    switch_to_agent,
    switch_to_human,
    write_bank,
    write_state,
)


def test_python_strip_preserves_shebang_and_urls() -> None:
    src = (
        "#!/usr/bin/env python3\n"
        '"""Module doc."""\n'
        "# Explain why\n"
        'URL = "https://example.test/#frag"\n'
        "def f(x: int) -> int:\n"
        '    """Function doc."""\n'
        "    return x + 1  # inline note\n"
    )
    cleaned = strip_comments(src, ".py")
    assert cleaned.startswith("#!/usr/bin/env python3\n")
    assert 'URL = "https://example.test/#frag"' in cleaned
    assert "Explain why" not in cleaned
    assert "Module doc" not in cleaned
    assert "Function doc" not in cleaned
    assert "inline note" not in cleaned


def test_ts_strip_preserves_urls_templates_and_regex() -> None:
    src = (
        "// Top line comment\n"
        'const url = "https://axion.example/api";\n'
        "const tpl = `value // ${1 + 2} /* keep */`;\n"
        "const re = /foo\\/bar/;\n"
        "/* Block note */\n"
        "export const total = 42; // inline\n"
    )
    cleaned = strip_comments(src, ".ts")
    assert 'const url = "https://axion.example/api";' in cleaned
    assert "const tpl = `value // ${1 + 2} /* keep */`;" in cleaned
    assert "const re = /foo\\/bar/;" in cleaned
    assert "Top line comment" not in cleaned
    assert "Block note" not in cleaned
    assert "inline" not in cleaned


def test_css_strip_preserves_hex_colors_and_ids() -> None:
    src = (
        "/* Theme rule */\n"
        "#header {\n"
        "  color: #174af0; /* Cobalt accent */\n"
        '  content: "/* literal */";\n'
        "}\n"
    )
    cleaned = strip_comments(src, ".css")
    assert "#header {" in cleaned
    assert "color: #174af0;" in cleaned
    assert 'content: "/* literal */";' in cleaned
    assert "Theme rule" not in cleaned
    assert "Cobalt accent" not in cleaned


def test_round_trip_agent_and_human(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir(parents=True)
    py_file = tmp_path / "src" / "sample.py"
    initial = (
        "# Keep invariant non-negative\n"
        "def clamp(x: int) -> int:\n"
        "    return max(0, x)\n"
    )
    py_file.write_text(initial, encoding="utf-8")
    bank = {"src/sample.py": harvest_comments(initial, ".py")}
    write_bank(tmp_path, bank)
    write_state(tmp_path, "human")

    assert check_mode(tmp_path, "human") == 0
    assert switch_to_agent(tmp_path) == 0
    assert check_mode(tmp_path, "agent") == 0
    assert "# Keep invariant" not in py_file.read_text(encoding="utf-8")

    assert switch_to_agent(tmp_path) == 0
    assert switch_to_human(tmp_path) == 0
    assert check_mode(tmp_path, "human") == 0
    assert "# Keep invariant non-negative" in py_file.read_text(encoding="utf-8")

    before_repeat = py_file.read_text(encoding="utf-8")
    assert switch_to_human(tmp_path) == 0
    assert py_file.read_text(encoding="utf-8") == before_repeat
