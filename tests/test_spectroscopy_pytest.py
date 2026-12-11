"""Pytest suite for CSV parsing, peak detection, and functional group tagging.

Covers unit tests, parameterized tests, edge-case handling, and lightweight
integration tests across `spectromix.spectroscopy`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from spectromix.spectroscopy import (
    Spectrum,
    assign_functional_groups,
    detect_csv_format,
    detect_peaks,
    load_functional_groups,
    load_spectrum_csv,
)


def test_detect_and_load_european_semicolon_csv(tmp_path: Path) -> None:
    """Integration test (File I/O + Parsing Pipeline).

    Verifies that format detection (`detect_csv_format`) and data loading
    (`load_spectrum_csv`) work together on realistic European-formatted CSV data
    with metadata headers, semicolon delimiters, and decimal commas.
    Uses pytest's built-in `tmp_path` fixture for isolated temporary files.
    """
    sample_text = (
        "Instrument: ATR-FTIR\n"
        "Wavenumber;Absorbance\n"
        "4000,0;0,10\n"
        "3500,0;0,25\n"
        "3000,0;0,15\n"
        "2500,0;0,05\n"
        "2000,0;0,12\n"
    )
    csv_path = tmp_path / "sample.csv"
    csv_path.write_text(sample_text, encoding="utf-8")

    # Verify delimiter, decimal separator, and header-row detection
    fmt = detect_csv_format(csv_path)
    assert fmt["delimiter"] == ";"
    assert fmt["decimal_comma"] is True
    assert fmt["skip_rows"] == 2

    # Verify numeric parsing, point count, ascending wavenumber sort, and float precision
    spectrum = load_spectrum_csv(csv_path)
    assert spectrum["points"] == 5
    assert spectrum["x"] == [2000.0, 2500.0, 3000.0, 3500.0, 4000.0]
    assert spectrum["y"][3] == pytest.approx(0.25)


# Parameterized Unit Test: runs the same algorithmic check across multiple
# input/output pairs without duplicating test code (absorbance vs. transmittance).
@pytest.mark.parametrize(
    ("mode", "x", "y", "expected_wavenumbers"),
    [
        # Case 1: Absorbance mode — peaks appear as upward local maxima
        (
            "maxima",
            [1000.0, 1020.0, 1040.0, 1060.0, 1080.0, 1100.0, 1120.0],
            [0.05, 0.10, 0.80, 0.12, 0.08, 0.55, 0.06],
            [1100.0, 1040.0],
        ),
        # Case 2: Transmittance mode — absorption bands appear as downward local minima
        (
            "minima",
            [1500.0, 1520.0, 1540.0, 1560.0, 1580.0],
            [0.95, 0.90, 0.20, 0.88, 0.96],
            [1540.0],
        ),
    ],
)
def test_detect_peaks_modes(
    mode: str,
    x: list[float],
    y: list[float],
    expected_wavenumbers: list[float],
) -> None:
    """Parameterized unit test for the core peak-finding algorithm.

    Tests `detect_peaks` in isolation using synthetic arrays (no file I/O)
    to verify both upward-peak and downward-dip detection logic.
    """
    peaks = detect_peaks(x, y, mode=mode, min_prominence_ratio=0.1, min_wavenumber_gap=15.0)
    assert [p["wavenumber"] for p in peaks] == expected_wavenumbers


def test_load_empty_functional_groups_json(tmp_path: Path) -> None:
    """Edge-case / Boundary unit test.

    Confirms that `load_functional_groups` degrades gracefully and returns an
    empty list instead of raising a `JSONDecodeError` when the JSON file is blank.
    """
    empty_json = tmp_path / "empty.json"
    empty_json.write_text("", encoding="utf-8")

    assert load_functional_groups(empty_json) == []


def test_assign_functional_groups(tmp_path: Path) -> None:
    """Integration test (Happy Path + Negative Case).

    Loads functional-group rules from disk and checks `assign_functional_groups`
    against two scenarios:
      - Positive match (happy path): peak falls inside a known wavenumber window.
      - No match (negative case): peak falls outside all rules and maps to `None`.
    """
    rules = [
        {"label": "O-H / N-H", "min_cm": 3150, "max_cm": 3600, "vibration": "Stretch"},
        {"label": "Amide I", "min_cm": 1635, "max_cm": 1695, "vibration": "C=O"},
    ]
    json_path = tmp_path / "groups.json"
    json_path.write_text(json.dumps(rules), encoding="utf-8")

    loaded_groups = load_functional_groups(json_path)
    peaks = [
        {"wavenumber": 3358.0, "intensity": 0.80},  # Inside O-H / N-H range
        {"wavenumber": 2100.0, "intensity": 0.10},  # Outside all defined ranges
    ]
    tagged = assign_functional_groups(peaks, loaded_groups)

    assert tagged[0]["assigned_label"] == "O-H / N-H"
    assert tagged[1]["assigned_label"] is None

def test_spectrum_magic_methods() -> None:
    """Unit test verifying __len__, __getitem__, __repr__, __str__, and __eq__."""
    spec_a = Spectrum("chitosan.csv", [1000.0, 2000.0, 3000.0], [0.1, 0.5, 0.2])
    spec_b = Spectrum("chitosan.csv", [1000.0, 2000.0, 3000.0], [0.1, 0.5, 0.2])

    assert len(spec_a) == 3
    assert spec_a[1] == (2000.0, 0.5)
    assert repr(spec_a) == "Spectrum(name='chitosan.csv', points=3)"
    assert str(spec_a) == "chitosan.csv (3 pts, 1000-3000 cm^-1)"
    assert spec_a == spec_b


def test_spectrum_mismatched_lengths_raises() -> None:
    """Edge-case unit test confirming validation on unequal x/y arrays."""
    with pytest.raises(ValueError, match="same length"):
        Spectrum("broken.csv", [1000.0, 2000.0], [0.1])


def test_spectrum_from_csv(tmp_path: Path) -> None:
    """Integration test verifying Spectrum.from_csv wraps CSV loading cleanly."""
    csv_path = tmp_path / "sample.csv"
    csv_path.write_text("Wavenumber,Absorbance\n3000.0,0.2\n1500.0,0.8\n", encoding="utf-8")

    spec = Spectrum.from_csv(csv_path)
    assert len(spec) == 2
    assert spec[0] == (1500.0, 0.8)
    assert spec.name == "sample.csv"