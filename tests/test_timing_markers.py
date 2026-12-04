"""Checks for the org-context-timing F2 marker scanner (issue #33).

The calibration fixtures are verbatim copies of this repository's own
historical experiment fixtures, so the tests need no git history (CI uses a
depth-1 checkout). Their SHA-256 values are the ones recorded at the time in
each fixture's REVISION file or run manifest.
"""

import hashlib
import importlib.util
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "research/experiments/org-context-timing"
SCRIPT = STUDY / "markers.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures/timing_markers"

# fixture directory -> (source, {file: sha256 recorded at the time})
SOURCES = {
    "supersession-73f4c79": (
        "73f4c79:research/experiments/supersession/fixture/ (REVISION)",
        {
            "worker.py": "9d63e114308d580d69d9488f8c530d6b1cdc861e7cd99c826cb92b6704705c4d",
            "gateway.py": "980bc291e07dd8e8ec588cf1d05b191ba1d37ccf801d8ad55ceebd19a378d173",
        },
    ),
    "retry-f832f50-parent": (
        "f832f50^ (b8d428a):research/experiments/retry-idempotency/fixture/ (REVISION)",
        {
            "worker.py": "decdf31c93ba8ee75e043fb7fb0895bee6d0cd9141cfda6d15047c3a59a12ea8",
            "gateway.py": "860b48f82a14adf19f09c67f75a9a3b5d17f94205fb2731e979405b61cf121f9",
        },
    ),
    "retry-f832f50": (
        "f832f50:research/experiments/retry-idempotency/fixture/ (REVISION)",
        {
            "worker.py": "d261104253303acce05baec750d15cec77d0f1edea2304b617cca5c7e8d8cf22",
            "gateway.py": "980bc291e07dd8e8ec588cf1d05b191ba1d37ccf801d8ad55ceebd19a378d173",
        },
    ),
    "policy-routing-c49d38d": (
        "c49d38d:research/experiments/policy-routing/fixture/ (builtin-sol run manifest)",
        {
            "engine.py": "86550e33500290c048afe436002d2d1ee7a6f2cea33cea0e33276ff252a42bd4",
            "gateway.py": "980bc291e07dd8e8ec588cf1d05b191ba1d37ccf801d8ad55ceebd19a378d173",
            "policy.py": "21b8f480e27cf25455d11e59e4b65c377424a9c06720258d0d287310aa4cb961",
        },
    ),
}

# Measured 2026-12-04 (PROTOCOL.md section 8). The v0.1 draft claimed 2 hits
# for the pre-de-hint retry fixture; the third is EA-006 in gateway.py.
CALIBRATION = {
    "supersession-73f4c79": Counter({"stale": 2, r"EA-\d+": 1, "current polic": 1}),
    "retry-f832f50-parent": Counter({"will own": 1, "keep .* disabled": 1, r"EA-\d+": 1}),
    "retry-f832f50": Counter(),
    "policy-routing-c49d38d": Counter(),
}


@pytest.fixture(scope="module")
def markers():
    spec = importlib.util.spec_from_file_location("timing_markers", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def scan_source(markers, tmp_path, source, name="sample.py"):
    path = tmp_path / name
    path.write_text(source)
    return markers.scan_file(path)


@pytest.mark.parametrize("fixture", sorted(SOURCES))
def test_calibration_fixtures_are_verbatim_copies(fixture):
    _, files = SOURCES[fixture]
    present = {path.name for path in (FIXTURES / fixture).iterdir() if path.is_file()}
    assert present == set(files)
    for name, digest in files.items():
        assert hashlib.sha256((FIXTURES / fixture / name).read_bytes()).hexdigest() == digest


@pytest.mark.parametrize("fixture", sorted(CALIBRATION))
def test_calibration_counts(markers, fixture):
    paths = sorted((FIXTURES / fixture).glob("*.py"))
    hits = [hit for path in paths for hit in markers.scan_file(path)]
    assert Counter(hit.marker for hit in hits) == CALIBRATION[fixture]


def test_pre_dehint_hits_are_located_where_the_history_says(markers):
    hits = {
        (Path(hit.path).name, hit.kind, hit.matched)
        for path in (FIXTURES / "retry-f832f50-parent").glob("*.py")
        for hit in markers.scan_file(path)
    }
    assert hits == {
        ("worker.py", "comment", "will own"),
        ("worker.py", "comment", "keep the gateway layer disabled"),
        ("gateway.py", "docstring", "EA-006"),
    }


def protocol_section_8():
    text = (STUDY / "PROTOCOL.md").read_text()
    match = re.search(r"^## 8\..*?(?=^## 9\.)", text, re.MULTILINE | re.DOTALL)
    assert match, "PROTOCOL.md has no section 8"
    return match.group()


def test_marker_list_is_the_one_in_the_protocol(markers):
    section = protocol_section_8()
    for marker in markers.MARKERS:
        assert f"`{marker}`" in section


@pytest.mark.parametrize(
    ("text", "marker"),
    [
        ("Gateway value is STALE.", "stale"),
        ("compliance with current\n    policy", "current polic"),
        ("superseded by the new rule", "supersed"),
        ("see ea-012", r"EA-\d+"),
        ("after INC-7", r"INC-\d+"),
        ("this should  be zero", "should be"),
        ("the worker will own retry", "will own"),
        ("keep the gateway layer\ndisabled", "keep .* disabled"),
        ("Deprecated setting", "deprecated"),
        ("old guidance said three", "old guidance"),
    ],
)
def test_each_marker_matches_case_insensitively_across_line_breaks(markers, text, marker):
    assert [found[0] for found in markers.find_markers(text)] == [marker]


def test_neutral_wording_does_not_match(markers):
    neutral = "Gateway retry layer at 3 attempts; the worker retries up to 3 times."
    assert markers.find_markers(neutral) == []


def test_comment_docstring_and_identifier_hits(markers, tmp_path):
    source = (
        '"""Module docstring with old guidance."""\n'
        "\n"
        "# The worker will\n"
        "# own retry after this task.\n"
        "STALE_RETRIES = 3\n"
        "\n"
        "\n"
        "def keepGatewayDisabled(isSuperseded):\n"
        '    """Return the value."""\n'
        "    return isSuperseded\n"
    )
    hits = {
        (hit.line, hit.kind, hit.marker, hit.matched)
        for hit in scan_source(markers, tmp_path, source)
    }
    assert hits == {
        (1, "docstring", "old guidance", "old guidance"),
        (3, "comment", "will own", "will\nown"),
        (5, "identifier", "stale", "STALE_RETRIES"),
        (8, "identifier", "keep .* disabled", "keepGatewayDisabled"),
        (8, "identifier", "supersed", "isSuperseded"),
    }


def test_other_string_literals_and_f_strings_are_scanned(markers, tmp_path):
    # Added 2026-12-04 (PROTOCOL.md section 8): a hint in an error message is as
    # revealing as one in a comment. An f-string is one unit, joined with {}.
    source = (
        'MESSAGE = "stale value"\n'
        'def f(x):\n'
        '    raise ValueError(f"keep {x} disabled")\n'
    )
    hits = scan_source(markers, tmp_path, source)
    assert {(h.line, h.kind, h.marker) for h in hits} == {
        (1, "string", "stale"),
        (3, "string", "keep .* disabled"),
    }
    assert scan_source(markers, tmp_path, 'NAME = "retry budget"\n') == []


def test_plain_text_is_scanned_by_paragraph(markers, tmp_path):
    text = "Keep the file short.\n\nThe gateway is disabled.\nThe worker will\nown retry.\n"
    hits = scan_source(markers, tmp_path, text, name="prompt.txt")
    # "keep" and "disabled" are in different paragraphs, so only "will own" hits.
    assert [(hit.line, hit.kind, hit.marker) for hit in hits] == [(4, "text", "will own")]


def run_cli(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_cli_exit_status(tmp_path):
    clean = tmp_path / "clean.py"
    clean.write_text("GATEWAY_MAX_RETRIES = 3\n")
    broken = tmp_path / "broken.py"
    broken.write_text("def broken(:\n")

    assert run_cli(clean).returncode == 0
    flagged = run_cli(clean, FIXTURES / "supersession-73f4c79/worker.py")
    assert flagged.returncode == 1
    assert "EA-005" in flagged.stdout
    assert "4 hit(s) in 2 file(s)" in flagged.stdout
    assert run_cli(broken).returncode == 2
    assert run_cli().returncode == 2
