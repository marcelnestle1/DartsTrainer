"""Official dartboard geometry, coordinate-to-throw mapping, and spatial throw statistics."""

from __future__ import annotations

from dataclasses import dataclass
import math
import re
from typing import Sequence

from darts_trainer.models import Throw

# Official WDF / PDC tournament dartboard dimensions (in millimeters)
BOARD_OUTER_RADIUS_MM: float = 225.5       # 451 mm total board diameter
DOUBLE_OUTER_RADIUS_MM: float = 170.0      # 340 mm scoring area diameter
RING_WIDTH_MM: float = 8.0                 # Double & Treble ring inner wire width
DOUBLE_INNER_RADIUS_MM: float = DOUBLE_OUTER_RADIUS_MM - RING_WIDTH_MM  # 162.0 mm
TREBLE_OUTER_RADIUS_MM: float = 107.4
TREBLE_INNER_RADIUS_MM: float = TREBLE_OUTER_RADIUS_MM - RING_WIDTH_MM  # 99.4 mm
OUTER_BULL_RADIUS_MM: float = 15.9         # 31.8 mm diameter
INNER_BULL_RADIUS_MM: float = 6.35         # 12.7 mm diameter

# Clockwise sector order starting at 12 o'clock (0 deg)
BOARD_SECTORS: tuple[int, ...] = (
    20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5
)

TARGET_OPTIONS: tuple[str, ...] = (
    "Kein Ziel",
    "T20",
    "T19",
    "T18",
    "T17",
    "Bull (50)",
    "25 (Outer Bull)",
    "D20",
    "D16",
    "D18",
    "D12",
    "D10",
    "D8",
    "S20",
    "S19",
)

_TARGET_PATTERN = re.compile(r"^([SDT])(\d{1,2})$", re.IGNORECASE)


def coords_to_throw(x_mm: float, y_mm: float) -> Throw:
    """Map physical board coordinates (mm from center, +x right, +y up) to a Throw."""
    radius = math.hypot(x_mm, y_mm)

    if radius <= INNER_BULL_RADIUS_MM:
        return Throw(segment=25, multiplier=2, notation="DB", x_mm=x_mm, y_mm=y_mm)
    if radius <= OUTER_BULL_RADIUS_MM:
        return Throw(segment=25, multiplier=1, notation="25", x_mm=x_mm, y_mm=y_mm)
    if radius > DOUBLE_OUTER_RADIUS_MM:
        return Throw(segment=0, multiplier=1, notation="Miss", x_mm=x_mm, y_mm=y_mm)

    # Clockwise angle from 12 o'clock (+y axis)
    angle_deg = math.degrees(math.atan2(x_mm, y_mm)) % 360.0
    sector_idx = int(((angle_deg + 9.0) % 360.0) // 18.0)
    segment = BOARD_SECTORS[sector_idx]

    if DOUBLE_INNER_RADIUS_MM <= radius <= DOUBLE_OUTER_RADIUS_MM:
        multiplier = 2
    elif TREBLE_INNER_RADIUS_MM <= radius <= TREBLE_OUTER_RADIUS_MM:
        multiplier = 3
    else:
        multiplier = 1

    return Throw(segment=segment, multiplier=multiplier, x_mm=x_mm, y_mm=y_mm)


def target_to_coords_mm(target: str) -> tuple[float, float] | None:
    """Return the center (x_mm, y_mm) for a named target field, or None for 'Kein Ziel'."""
    token = target.strip()
    if not token or token.lower() in {"kein ziel", "none", "-"}:
        return None
    if token.lower() in {"bull (50)", "bull", "db", "bullseye", "50"}:
        return (0.0, 0.0)
    if token.lower() in {"25 (outer bull)", "25", "sb", "outer bull"}:
        return (0.0, 0.0)

    match = _TARGET_PATTERN.match(token)
    if not match:
        return None
    prefix, num_str = match.groups()
    segment = int(num_str)
    if segment not in BOARD_SECTORS:
        return None

    sector_idx = BOARD_SECTORS.index(segment)
    angle_rad = math.radians(sector_idx * 18.0)
    ring = prefix.upper()
    if ring == "T":
        radius = (TREBLE_INNER_RADIUS_MM + TREBLE_OUTER_RADIUS_MM) / 2.0
    elif ring == "D":
        radius = (DOUBLE_INNER_RADIUS_MM + DOUBLE_OUTER_RADIUS_MM) / 2.0
    else:
        radius = (TREBLE_OUTER_RADIUS_MM + DOUBLE_INNER_RADIUS_MM) / 2.0

    return (radius * math.sin(angle_rad), radius * math.cos(angle_rad))


@dataclass(frozen=True)
class SpatialStatsSummary:
    """Spatial and scoring statistics for throws with recorded coordinates."""

    total_throws: int = 0
    coordinate_throws: int = 0
    total_score: int = 0
    average_per_dart: float = 0.0
    average_per_three_darts: float = 0.0
    mean_x_cm: float = 0.0
    mean_y_cm: float = 0.0
    var_x_cm2: float = 0.0
    var_y_cm2: float = 0.0
    total_var_cm2: float = 0.0
    std_x_cm: float = 0.0
    std_y_cm: float = 0.0
    mean_radial_spread_cm: float = 0.0
    mean_target_error_cm: float | None = None
    target_bias_x_cm: float | None = None
    target_bias_y_cm: float | None = None
    singles: int = 0
    doubles: int = 0
    trebles: int = 0
    bulls: int = 0
    misses: int = 0


def compute_spatial_stats(
    throws: Sequence[Throw],
    *,
    target_mm: tuple[float, float] | None = None,
) -> SpatialStatsSummary:
    """Compute scoring and spatial variance/dispersion statistics (in cm / cm^2)."""
    if not throws:
        return SpatialStatsSummary()

    total_throws = len(throws)
    total_score = sum(t.score for t in throws)
    avg_1 = total_score / total_throws

    singles = doubles = trebles = bulls = misses = 0
    coords_cm: list[tuple[float, float]] = []
    for t in throws:
        if t.segment == 0:
            misses += 1
        elif t.segment == 25:
            bulls += 1
        elif t.multiplier == 2:
            doubles += 1
        elif t.multiplier == 3:
            trebles += 1
        else:
            singles += 1

        if t.x_mm is not None and t.y_mm is not None:
            coords_cm.append((t.x_mm / 10.0, t.y_mm / 10.0))

    n_coords = len(coords_cm)
    if n_coords == 0:
        return SpatialStatsSummary(
            total_throws=total_throws,
            coordinate_throws=0,
            total_score=total_score,
            average_per_dart=avg_1,
            average_per_three_darts=avg_1 * 3.0,
            singles=singles,
            doubles=doubles,
            trebles=trebles,
            bulls=bulls,
            misses=misses,
        )

    mean_x = sum(x for x, _ in coords_cm) / n_coords
    mean_y = sum(y for _, y in coords_cm) / n_coords

    if n_coords >= 2:
        var_x = sum((x - mean_x) ** 2 for x, _ in coords_cm) / (n_coords - 1)
        var_y = sum((y - mean_y) ** 2 for _, y in coords_cm) / (n_coords - 1)
    else:
        var_x = 0.0
        var_y = 0.0

    std_x = math.sqrt(var_x)
    std_y = math.sqrt(var_y)
    mean_radial = sum(math.hypot(x - mean_x, y - mean_y) for x, y in coords_cm) / n_coords

    mean_target_err: float | None = None
    bias_x: float | None = None
    bias_y: float | None = None
    if target_mm is not None:
        tx_cm = target_mm[0] / 10.0
        ty_cm = target_mm[1] / 10.0
        mean_target_err = sum(math.hypot(x - tx_cm, y - ty_cm) for x, y in coords_cm) / n_coords
        bias_x = mean_x - tx_cm
        bias_y = mean_y - ty_cm

    return SpatialStatsSummary(
        total_throws=total_throws,
        coordinate_throws=n_coords,
        total_score=total_score,
        average_per_dart=avg_1,
        average_per_three_darts=avg_1 * 3.0,
        mean_x_cm=mean_x,
        mean_y_cm=mean_y,
        var_x_cm2=var_x,
        var_y_cm2=var_y,
        total_var_cm2=var_x + var_y,
        std_x_cm=std_x,
        std_y_cm=std_y,
        mean_radial_spread_cm=mean_radial,
        mean_target_error_cm=mean_target_err,
        target_bias_x_cm=bias_x,
        target_bias_y_cm=bias_y,
        singles=singles,
        doubles=doubles,
        trebles=trebles,
        bulls=bulls,
        misses=misses,
    )


def normal_pdf(x: float, mu: float, sigma: float) -> float:
    """Evaluate normal probability density function N(mu, sigma^2) at x."""
    if sigma <= 1e-9:
        return 0.0
    z = (x - mu) / sigma
    return math.exp(-0.5 * z * z) / (sigma * math.sqrt(2.0 * math.pi))
