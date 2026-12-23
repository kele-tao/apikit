"""Tests for the standalone HTML compatibility report."""

from __future__ import annotations

from conftest import V1, V2

from apikit.cli import main
from apikit.diff import diff_specs
from apikit.loader import load_document
from apikit.report import render_diff_html


def _result():
    return diff_specs(load_document(V1), load_document(V2))


def test_html_report_is_one_self_contained_document():
    page = render_diff_html(_result())
    assert page.startswith("<!doctype html>")
    assert page.rstrip().endswith("</html>")
    assert "<style>" in page and "<script>" in page
    assert 'src="http' not in page
    assert 'href="http' not in page
    assert "@import" not in page


def test_html_report_shows_verdict_counts_and_suggested_version():
    page = render_diff_html(_result(), old_name="old.json", new_name="new.json")
    assert "MAJOR release required" in page
    assert "10 breaking change(s)" in page
    assert '<div class="stat-value">10</div>' in page
    assert '<div class="stat-value">2</div>' in page
    assert '<div class="stat-value">4</div>' in page
    assert "2.0.0" in page
    assert "old.json" in page and "new.json" in page


def test_html_report_renders_filter_metadata_and_rule_table():
    page = render_diff_html(_result())
    assert 'data-severity="breaking"' in page
    assert 'data-filter="warning"' in page
    assert 'data-copy="components/securitySchemes/OAuth2"' in page
    assert "Findings by rule" in page
    assert "<code>AP016</code>" in page


def test_html_report_expands_merged_locations():
    page = render_diff_html(_result())
    assert "5 affected locations" in page
    assert "<code>paths/~1pets/get/parameters/1/schema/enum</code>" in page


def test_html_report_escapes_spec_names():
    page = render_diff_html(
        _result(), old_name="<script>alert(1)</script>", new_name="new.json"
    )
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page


def test_html_report_without_findings_says_compatible():
    page = render_diff_html(diff_specs(load_document(V1), load_document(V1)))
    assert "No compatibility findings" in page
    assert 'class="finding"' not in page


def test_cli_writes_html_report_to_a_new_directory(tmp_path, capsys):
    out = tmp_path / "nested" / "report.html"
    code = main(["diff", str(V1), str(V2), "--format", "html", "--output", str(out)])
    captured = capsys.readouterr()
    assert code == 1
    assert "wrote" in captured.out
    page = out.read_text(encoding="utf-8")
    assert "MAJOR release required" in page
    assert captured.out.strip().endswith("bytes)")


def test_cli_output_option_works_for_markdown(tmp_path, capsys):
    out = tmp_path / "report.md"
    code = main(["diff", str(V1), str(V2), "--format", "md", "--output", str(out)])
    capsys.readouterr()
    assert code == 1
    assert out.read_text(encoding="utf-8").startswith("## apikit compatibility report")


def test_cli_reports_unwritable_output_path(tmp_path, capsys):
    code = main(["diff", str(V1), str(V2), "--format", "html", "--output", str(tmp_path)])
    captured = capsys.readouterr()
    assert code == 2
    assert "cannot write" in captured.err
