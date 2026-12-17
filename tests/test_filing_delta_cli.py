# -*- coding: utf-8 -*-
"""Tests for ``augur filing-delta`` CLI command."""

import json
import tempfile
from pathlib import Path

import pytest
from click.testing import CliRunner

from augur.cli import main


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture
def new_filing_json():
    return {
        "filing_date": "2025-11-01",
        "filing_type": "10-Q",
        "metrics": {
            "revenue": 94930.0,
            "net_income": 22956.0,
            "eps_diluted": 1.47,
            "total_assets": 352755.0,
        },
        "sections": {
            "Risk Factors": "Updated risk disclosure text...",
        },
        "guidance": {
            "revenue_guidance": [92000, 96000],
        },
    }


@pytest.fixture
def prev_filing_json():
    return {
        "filing_date": "2025-08-01",
        "filing_type": "10-Q",
        "metrics": {
            "revenue": 89498.0,
            "net_income": 21448.0,
            "eps_diluted": 1.38,
            "total_assets": 345000.0,
        },
        "sections": {
            "Risk Factors": "Original risk disclosure text...",
        },
        "guidance": {
            "revenue_guidance": [89000, 95000],
        },
    }


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestFilingDeltaCLI:
    """Tests for the ``augur filing-delta`` CLI command."""

    def test_help(self, runner):
        """``filing-delta --help`` prints usage."""
        result = runner.invoke(main, ["filing-delta", "--help"])
        assert result.exit_code == 0
        assert "TICKER" in result.output
        assert "--new" in result.output
        assert "--prev" in result.output
        assert "--format" in result.output

    def test_registered_in_main_help(self, runner):
        """``main --help`` lists the filing-delta command."""
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "filing-delta" in result.output

    def test_markdown_output(self, runner, new_filing_json, prev_filing_json):
        """Default format produces a Markdown table report."""
        with tempfile.TemporaryDirectory() as tmpdir:
            new_path = Path(tmpdir) / "new.json"
            prev_path = Path(tmpdir) / "prev.json"
            new_path.write_text(json.dumps(new_filing_json))
            prev_path.write_text(json.dumps(prev_filing_json))

            result = runner.invoke(main, [
                "filing-delta", "AAPL",
                "--new", str(new_path),
                "--prev", str(prev_path),
            ])
            assert result.exit_code == 0
            assert "# Filing Delta Report: AAPL" in result.output
            assert "## Numeric Changes" in result.output
            assert "revenue" in result.output
            assert "Overall Assessment" in result.output

    def test_json_output(self, runner, new_filing_json, prev_filing_json):
        """``--format json`` produces valid JSON output."""
        with tempfile.TemporaryDirectory() as tmpdir:
            new_path = Path(tmpdir) / "new.json"
            prev_path = Path(tmpdir) / "prev.json"
            new_path.write_text(json.dumps(new_filing_json))
            prev_path.write_text(json.dumps(prev_filing_json))

            result = runner.invoke(main, [
                "filing-delta", "AAPL",
                "--new", str(new_path),
                "--prev", str(prev_path),
                "--format", "json",
            ])
            assert result.exit_code == 0

            # Should be parseable JSON
            data = json.loads(result.output)
            assert data["ticker"] == "AAPL"
            assert data["filing_type"] == "10-Q"
            assert len(data["numeric_changes"]) > 0
            assert "overall_assessment" in data

    def test_missing_new_file(self, runner, prev_filing_json):
        """Error when --new file does not exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            prev_path = Path(tmpdir) / "prev.json"
            prev_path.write_text(json.dumps(prev_filing_json))

            result = runner.invoke(main, [
                "filing-delta", "AAPL",
                "--new", str(Path(tmpdir) / "nonexistent.json"),
                "--prev", str(prev_path),
            ])
            assert result.exit_code == 1
            assert "Error" in result.output

    def test_missing_prev_file(self, runner, new_filing_json):
        """Error when --prev file does not exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            new_path = Path(tmpdir) / "new.json"
            new_path.write_text(json.dumps(new_filing_json))

            result = runner.invoke(main, [
                "filing-delta", "AAPL",
                "--new", str(new_path),
                "--prev", str(Path(tmpdir) / "nonexistent.json"),
            ])
            assert result.exit_code == 1
            assert "Error" in result.output

    def test_invalid_json_file(self, runner):
        """Error when a JSON file contains invalid JSON."""
        with tempfile.TemporaryDirectory() as tmpdir:
            bad_path = Path(tmpdir) / "bad.json"
            bad_path.write_text("this is not json {{{")

            result = runner.invoke(main, [
                "filing-delta", "AAPL",
                "--new", str(bad_path),
                "--prev", str(bad_path),
            ])
            assert result.exit_code == 1
            assert "Error" in result.output

    def test_guidance_changes_in_output(self, runner, new_filing_json, prev_filing_json):
        """Markdown output includes guidance changes section."""
        with tempfile.TemporaryDirectory() as tmpdir:
            new_path = Path(tmpdir) / "new.json"
            prev_path = Path(tmpdir) / "prev.json"
            new_path.write_text(json.dumps(new_filing_json))
            prev_path.write_text(json.dumps(prev_filing_json))

            result = runner.invoke(main, [
                "filing-delta", "AAPL",
                "--new", str(new_path),
                "--prev", str(prev_path),
            ])
            assert result.exit_code == 0
            assert "## Guidance Changes" in result.output
            assert "revenue_guidance" in result.output
            assert "raised" in result.output


# ---------------------------------------------------------------------------
# v15: unrecognised input fails loudly instead of "no_material_changes"
# ---------------------------------------------------------------------------

import json as _json_v15  # noqa: E402

import pytest as _pytest_v15  # noqa: E402
from click.testing import CliRunner as _Runner_v15  # noqa: E402

from augur.cli_commands.filing_delta_cmd import filing_delta_cmd as _fd_cmd_v15  # noqa: E402


def _write(tmp_path, name, obj):
    p = tmp_path / name
    p.write_text(_json_v15.dumps(obj), encoding="utf-8")
    return str(p)


_EXPORT = {"export_schema_version": "1.0", "run_bundle": {}, "claims": [], "evidence_items": []}


@_pytest_v15.mark.parametrize("bad", [_EXPORT, {"foo": 1}, [1, 2], "text"])
def test_unrecognised_input_exits_1(tmp_path, bad):
    good = _write(tmp_path, "good.json", {"metrics": {"revenue": 100.0}})
    badp = _write(tmp_path, "bad.json", bad)
    for args in (["--new", badp, "--prev", good], ["--new", good, "--prev", badp]):
        result = _Runner_v15().invoke(_fd_cmd_v15, ["AAPL", *args])
        assert result.exit_code == 1
        assert "Error:" in result.output
        assert "no_material_changes" not in result.output


def test_export_bundle_points_to_skill(tmp_path):
    good = _write(tmp_path, "good.json", {"metrics": {"revenue": 100.0}})
    exp = _write(tmp_path, "export.json", _EXPORT)
    result = _Runner_v15().invoke(_fd_cmd_v15, ["AAPL", "--new", exp, "--prev", good])
    assert "augur skill run filing-delta" in result.output


def test_snapshot_input_still_works(tmp_path):
    new = _write(tmp_path, "n.json", {"metrics": {"revenue": 120.0}, "filing_date": "2026-11-01"})
    prev = _write(tmp_path, "p.json", {"metrics": {"revenue": 100.0}, "filing_date": "2025-11-01"})
    result = _Runner_v15().invoke(_fd_cmd_v15, ["AAPL", "--new", new, "--prev", prev, "-f", "json"])
    assert result.exit_code == 0, result.output
    assert _json_v15.loads(result.output)["material_change_count"] >= 1
