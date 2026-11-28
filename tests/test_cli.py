"""CLI argument tests (no network, no real pipeline run)."""

from __future__ import annotations

from pathlib import Path

from shadowlead.cli import _same_path, build_parser


def test_out_aliases_are_accepted() -> None:
    parser = build_parser()
    for flag in ("-o", "-out", "--out"):
        args = parser.parse_args([flag, "X.xlsx"])
        assert args.out == "X.xlsx"


def test_out_default_is_leads_xlsx() -> None:
    parser = build_parser()
    args = parser.parse_args(["--demo", "--limit", "5"])
    assert args.out == "leads.xlsx"
    assert args.limit == 5
    assert args.demo is True


def test_same_path_handles_relative_and_absolute() -> None:
    here = Path.cwd()
    assert _same_path(here / "leads.xlsx", here / "leads.xlsx") is True
    assert _same_path(Path("leads.xlsx"), here / "leads.xlsx") is True
    assert _same_path(Path("a.xlsx"), Path("b.xlsx")) is False
