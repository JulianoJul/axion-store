from __future__ import annotations

from pathlib import Path

from scripts.code_mode import (
    check_mode,
    harvest_comments,
    strip_comments,
    switch_to_agent,
    switch_to_human,
    verify_roundtrip,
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


def test_python_strip_preserves_directives_license_and_invariants() -> None:
    src = (
        "#!/usr/bin/env python3\n"
        "# SPDX-License-Identifier: MIT\n"
        "# Copyright (c) 2026 Axion\n"
        "# Regular prose comment\n"
        "def f(x: int) -> int:\n"
        "    # SAFETY: index checked by caller\n"
        "    # INVARIANT: x stays positive\n"
        "    # shortcut: O(n) scan is fine for <1k rows\n"
        "    return x  # type: ignore[return-value]\n"
        "def g() -> int:\n"
        "    return 1  # noqa: E501\n"
        "def h() -> int:\n"
        "    return 2  # pragma: no cover\n"
        "def p() -> int:\n"
        "    return 3  # pyright: ignore[reportReturnType]\n"
    )
    cleaned = strip_comments(src, ".py")
    assert "#!/usr/bin/env python3" in cleaned
    assert "# SPDX-License-Identifier: MIT" in cleaned
    assert "# Copyright (c) 2026 Axion" in cleaned
    assert "# SAFETY: index checked by caller" in cleaned
    assert "# INVARIANT: x stays positive" in cleaned
    assert "# shortcut: O(n) scan is fine for <1k rows" in cleaned
    assert "# type: ignore[return-value]" in cleaned
    assert "# noqa: E501" in cleaned
    assert "# pragma: no cover" in cleaned
    assert "# pyright: ignore[reportReturnType]" in cleaned
    assert "Regular prose comment" not in cleaned


def test_ts_and_css_strip_preserves_directives_and_invariants() -> None:
    ts_src = (
        "/// <reference types=\"vite/client\" />\n"
        "// SPDX-License-Identifier: MIT\n"
        "// Normal prose\n"
        "// @ts-expect-error intentional check\n"
        "// @ts-ignore legacy fixture\n"
        "/* eslint-disable no-console */\n"
        "/* c8 ignore next */\n"
        "// SAFETY: guarded above\n"
        "// INVARIANT: sorted ascending\n"
        "// shortcut: linear lookup\n"
        "export const n = 1;\n"
    )
    ts_cleaned = strip_comments(ts_src, ".ts")
    assert '/// <reference types="vite/client" />' in ts_cleaned
    assert "// SPDX-License-Identifier: MIT" in ts_cleaned
    assert "// @ts-expect-error intentional check" in ts_cleaned
    assert "// @ts-ignore legacy fixture" in ts_cleaned
    assert "/* eslint-disable no-console */" in ts_cleaned
    assert "/* c8 ignore next */" in ts_cleaned
    assert "// SAFETY: guarded above" in ts_cleaned
    assert "// INVARIANT: sorted ascending" in ts_cleaned
    assert "// shortcut: linear lookup" in ts_cleaned
    assert "Normal prose" not in ts_cleaned

    css_src = (
        "/* SPDX-License-Identifier: MIT */\n"
        "/* stylelint-disable color-no-hex */\n"
        "/* Prose note */\n"
        "body { color: #111; }\n"
    )
    css_cleaned = strip_comments(css_src, ".css")
    assert "/* SPDX-License-Identifier: MIT */" in css_cleaned
    assert "/* stylelint-disable color-no-hex */" in css_cleaned
    assert "Prose note" not in css_cleaned


def test_verify_roundtrip_does_not_mutate_disk(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir(parents=True)
    py_file = tmp_path / "src" / "demo.py"
    human_src = (
        "# Explain why\n"
        "def add(a: int, b: int) -> int:\n"
        "    # INVARIANT: pure arithmetic\n"
        "    return a + b\n"
    )
    py_file.write_text(human_src, encoding="utf-8")
    bank = {"src/demo.py": harvest_comments(human_src, ".py")}
    write_bank(tmp_path, bank)
    write_state(tmp_path, "human")

    assert verify_roundtrip(tmp_path) == 0
    assert py_file.read_text(encoding="utf-8") == human_src

    assert switch_to_agent(tmp_path) == 0
    agent_src = py_file.read_text(encoding="utf-8")
    assert verify_roundtrip(tmp_path) == 0
    assert py_file.read_text(encoding="utf-8") == agent_src

    py_file.write_text("def broken(:\n", encoding="utf-8")
    assert verify_roundtrip(tmp_path) == 1
