"""Settings model, validation and hardware presets."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Placement = Literal["front", "front_back", "full"]
ReliefSide = Literal["outer", "inner"]
FitMode = Literal["contain", "cover", "stretch"]


class Settings(BaseModel):
    """All parameters that affect the generated ornament.

    Lengths are millimetres, angles degrees, image adjustments normalised.
    """

    model_config = {"extra": "ignore"}

    # --- Ornament body -------------------------------------------------
    diameter: float = Field(60.0, ge=25.0, le=200.0, description="Outer sphere diameter")
    min_thickness: float = Field(0.8, ge=0.4, le=3.0, description="Wall thickness at white")
    max_thickness: float = Field(2.8, ge=0.8, le=8.0, description="Wall thickness at black")
    base_thickness: float = Field(2.2, ge=0.4, le=8.0, description="Wall thickness outside the photo")
    relief_side: ReliefSide = "outer"

    # --- Openings / mounting ------------------------------------------
    top_hole: float = Field(8.0, ge=2.0, le=60.0, description="Top hole diameter")
    bottom_hole: float = Field(16.0, ge=2.0, le=60.0, description="Bottom hole diameter")
    collar_wall: float = Field(1.6, ge=0.8, le=8.0, description="Collar wall thickness")
    top_collar: float = Field(3.0, ge=0.0, le=25.0, description="Top collar height")
    bottom_collar: float = Field(3.0, ge=0.0, le=25.0, description="Bottom collar height")

    # --- Photo placement ----------------------------------------------
    placement: Placement = "front"
    picture_width: float = Field(110.0, ge=10.0, le=360.0, description="Photo width, degrees")
    picture_height: float = Field(110.0, ge=10.0, le=180.0, description="Photo height, degrees")
    roll: float = Field(0.0, ge=-180.0, le=180.0, description="Rotate photo around the view axis")
    mirror: bool = False
    edge_softness: float = Field(4.0, ge=0.0, le=45.0, description="Feather the photo edge")
    hole_margin: float = Field(6.0, ge=2.0, le=45.0, description="Solid band around openings")

    # --- Image fitting -------------------------------------------------
    fit: FitMode = "contain"
    zoom: float = Field(1.0, ge=0.2, le=5.0)
    pan_x: float = Field(0.0, ge=-1.0, le=1.0)
    pan_y: float = Field(0.0, ge=-1.0, le=1.0)
    brightness: float = Field(0.0, ge=-1.0, le=1.0)
    contrast: float = Field(0.0, ge=-1.0, le=1.0)
    gamma: float = Field(1.0, ge=0.2, le=3.0)
    invert: bool = False

    # --- Mesh / print hints --------------------------------------------
    texel: float = Field(0.5, ge=0.25, le=2.0, description="Approx. mm between mesh points")
    nozzle: float = Field(0.4, ge=0.2, le=1.2)
    layer_height: float = Field(0.12, ge=0.04, le=0.4)

    @model_validator(mode="after")
    def _check_consistent(self) -> "Settings":
        if self.max_thickness <= self.min_thickness:
            raise ValueError("max_thickness must be greater than min_thickness")
        # Keep the base wall inside the printable thickness range.
        if self.base_thickness < self.min_thickness:
            self.base_thickness = self.min_thickness
        if self.base_thickness > self.max_thickness:
            self.base_thickness = self.max_thickness

        outer_radius = self.diameter / 2.0
        inner_radius = outer_radius - self.max_thickness
        if inner_radius <= 1.0:
            raise ValueError("wall is too thick for this diameter")

        for name, hole in (("top", self.top_hole), ("bottom", self.bottom_hole)):
            if hole / 2.0 + self.collar_wall >= min(outer_radius, inner_radius):
                raise ValueError(f"{name} opening is too large for this sphere")
            if hole / 2.0 >= inner_radius:
                raise ValueError(f"{name} opening is too large for this sphere")
        return self

    # -- Derived geometry helpers --------------------------------------
    @property
    def outer_radius(self) -> float:
        return self.diameter / 2.0

    @property
    def inner_radius(self) -> float:
        return self.outer_radius - self.max_thickness

    def ring_counts(self) -> tuple[int, int]:
        """Return (phi_segments, theta_segments) for the generated mesh."""
        circumference = math.pi * self.diameter
        n_phi = int(round(circumference / self.texel))
        n_phi = max(96, min(1440, n_phi))
        n_phi += n_phi % 2  # keep even for tidy symmetry
        n_theta = int(round(math.pi * self.outer_radius / self.texel))
        n_theta = max(48, min(720, n_theta))
        return n_phi, n_theta


PRESETS: dict[str, dict] = {
    "ornament_ribbon": {
        "label": "Ribbon on top + LED below",
        "description": "Small ribbon loop on top, wide opening underneath for an LED puck or fairy light.",
        "settings": {
            "top_hole": 8.0,
            "bottom_hole": 16.0,
            "top_collar": 3.0,
            "bottom_collar": 3.0,
            "collar_wall": 1.6,
        },
    },
    "ornament_top_led": {
        "label": "LED through the top",
        "description": "Large top opening for an LED module; small vent opening at the bottom.",
        "settings": {
            "top_hole": 20.0,
            "bottom_hole": 5.0,
            "top_collar": 4.0,
            "bottom_collar": 2.0,
            "collar_wall": 1.8,
        },
    },
    "ornament_small": {
        "label": "Small 45 mm ornament",
        "description": "Petite bauble with a ribbon hole and a 10 mm bottom light opening.",
        "settings": {
            "diameter": 45.0,
            "top_hole": 6.0,
            "bottom_hole": 10.0,
            "min_thickness": 0.7,
            "max_thickness": 2.4,
            "base_thickness": 2.0,
            "picture_width": 100.0,
            "picture_height": 100.0,
        },
    },
    "ornament_large": {
        "label": "Large 100 mm ornament",
        "description": "Statement bauble for a lamp base or a large LED puck.",
        "settings": {
            "diameter": 100.0,
            "top_hole": 10.0,
            "bottom_hole": 24.0,
            "min_thickness": 1.0,
            "max_thickness": 3.2,
            "base_thickness": 2.6,
            "collar_wall": 2.0,
            "top_collar": 4.0,
            "bottom_collar": 4.0,
            "picture_width": 115.0,
            "picture_height": 115.0,
            "texel": 0.6,
        },
    },
}


def preset_settings(name: str) -> dict:
    if name not in PRESETS:
        raise KeyError(name)
    return dict(PRESETS[name]["settings"])
