"""Settings model, validation and hardware presets."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field, model_validator

Placement = Literal["front", "front_back", "full"]
ReliefSide = Literal["outer", "inner"]
FitMode = Literal["contain", "cover", "stretch"]
Body = Literal["sphere", "dome", "flat", "curved", "custom"]
Pedestal = Literal["none", "separate", "integrated"]
DetailMode = Literal["photo", "fixed"]
ProjectionMode = Literal["planar", "cylindrical", "spherical"]


class LayerSpec(BaseModel):
    """One photo placed on the shared photo map.

    Offsets are fractions of the map half-width / half-height, so they are
    independent of the chosen body and resolution.
    """

    model_config = {"extra": "ignore"}

    image_id: str
    x: float = Field(0.0, ge=-2.0, le=2.0, description="Horizontal offset")
    y: float = Field(0.0, ge=-2.0, le=2.0, description="Vertical offset")
    scale: float = Field(1.0, ge=0.05, le=6.0)
    rotation: float = Field(0.0, ge=-180.0, le=180.0)
    flip_x: bool = False
    flip_y: bool = False
    fit: FitMode = "contain"
    opacity: float = Field(1.0, ge=0.0, le=1.0)
    edge_feather: float = Field(0.0, ge=0.0, le=40.0, description="Per-image edge feather (%)")


class Settings(BaseModel):
    """All parameters that affect the generated ornament.

    Lengths are millimetres, angles degrees, image adjustments normalised.
    """

    model_config = {"extra": "ignore"}

    @model_validator(mode="before")
    @classmethod
    def _migrate_v2(cls, data):
        if not isinstance(data, dict):
            return data
        # Capture old values before mutation
        had_base = "base_height" in data
        had_old_stand_h = "stand_height" in data
        old_stand_h_val = data.get("stand_height") if had_old_stand_h else None
        had_old_stand_key = "stand" in data  # old pedestal mode key
        had_foot_depth = "foot_depth" in data
        had_edge_softness = "edge_softness" in data
        if "stand" in data and "pedestal" not in data:
            data["pedestal"] = data.pop("stand")
        # Only do v2 migration if we see old v2-specific keys
        is_v2 = had_base or had_foot_depth or had_edge_softness or had_old_stand_key
        if is_v2:
            if had_base:
                bh = data.pop("base_height")
                if had_old_stand_h:
                    data["stand_height"] = bh
                    if "pedestal_height" not in data:
                        data["pedestal_height"] = old_stand_h_val
                else:
                    if "stand_height" not in data:
                        data["stand_height"] = bh
            elif had_old_stand_h and "pedestal_height" not in data:
                data["pedestal_height"] = data.pop("stand_height")
        # if not v2, leave stand_height as-is (v3 means plaque stand height)
        if "foot_depth" in data and "stand_depth" not in data:
            data["stand_depth"] = data.pop("foot_depth")
        if "foot_depth" in data and "stand_depth" not in data:
            data["stand_depth"] = data.pop("foot_depth")
        if "stand_margin" in data and "pedestal_lip" not in data:
            data["pedestal_lip"] = data.pop("stand_margin")
        if "stand_clearance" in data and "pedestal_clearance" not in data:
            data["pedestal_clearance"] = data.pop("stand_clearance")
        if "stand_flare" in data and "pedestal_flare" not in data:
            data["pedestal_flare"] = data.pop("stand_flare")
        if "stand_plinth_width" in data and "pedestal_plinth_width" not in data:
            data["pedestal_plinth_width"] = data.pop("stand_plinth_width")
        if "stand_plinth_depth" in data and "pedestal_plinth_depth" not in data:
            data["pedestal_plinth_depth"] = data.pop("stand_plinth_depth")
        if "stand_pocket_depth" in data and "pedestal_pocket_depth" not in data:
            data["pedestal_pocket_depth"] = data.pop("stand_pocket_depth")
        if "stand_chamfer" in data and "pedestal_chamfer" not in data:
            data["pedestal_chamfer"] = data.pop("stand_chamfer")
        if "edge_softness" in data and "edge_feather" not in data:
            val = data.pop("edge_softness")
            data["edge_feather"] = val
            if "panel_edge_feather" not in data:
                body = data.get("body", "sphere")
                data["panel_edge_feather"] = 0.0 if body in ("flat", "curved") else val
        return data

    # --- Body selection ------------------------------------------------
    body: Body = "sphere"
    auto_size: bool = False

    # --- Display pedestal -------------------------------------------------
    pedestal: Pedestal = "none"
    pedestal_height: float = Field(8.0, ge=2.0, le=40.0, description="Height of the display pedestal")
    pedestal_lip: float = Field(6.0, ge=1.0, le=40.0, description="Extra base around the ornament footprint")
    pedestal_clearance: float = Field(0.4, ge=0.0, le=2.0, description="Fit gap between ornament and pedestal")
    pedestal_flare: float = Field(
        0.0,
        ge=0.0,
        le=30.0,
        description="How much wider the base is than the top of the pedestal",
    )
    pedestal_plinth_width: float = Field(
        0.0,
        ge=0.0,
        le=400.0,
        description="Explicit plinth width; 0 fits the plaque automatically",
    )
    pedestal_plinth_depth: float = Field(
        0.0,
        ge=0.0,
        le=400.0,
        description="Explicit plinth depth; 0 fits the plaque automatically",
    )
    pedestal_pocket_depth: float = Field(
        0.0,
        ge=0.0,
        le=30.0,
        description="Pocket depth for plaques; 0 uses the default shallow seat",
    )
    pedestal_chamfer: float = Field(
        0.0,
        ge=0.0,
        le=12.0,
        description="Chamfer on the top and bottom edges of the pedestal",
    )

    # --- Wall / relief ---------------------------------------------------
    diameter: float = Field(60.0, ge=25.0, le=200.0, description="Sphere or dome base diameter")
    min_thickness: float = Field(0.8, ge=0.4, le=3.0, description="Wall thickness at white")
    max_thickness: float = Field(
        2.921,
        ge=0.8,
        le=3.1,
        description="Exposure: maximum lithophane wall thickness at black",
    )
    base_thickness: float = Field(2.2, ge=0.4, le=8.0, description="Wall thickness outside the photo")
    relief_side: ReliefSide = "outer"

    # --- Dome profile ------------------------------------------------------
    dome_height: float = Field(52.0, ge=15.0, le=180.0, description="Height of the dome above its base")

    # --- Flat / curved plaque profile -------------------------------------
    panel_width: float = Field(80.0, ge=20.0, le=240.0, description="Plaque width")
    panel_height: float = Field(100.0, ge=20.0, le=240.0, description="Plaque face height above the stand")
    panel_margin: float = Field(6.0, ge=0.0, le=30.0, description="Solid border around the photo")
    stand_height: float = Field(12.0, ge=0.0, le=70.0, description="Height of the plaque stand")
    stand_depth: float = Field(22.0, ge=0.0, le=120.0, description="Front-to-back depth of the plaque stand")
    stand_centered: bool = Field(False, description="Center the stand depth around the plaque")
    curve_depth: float = Field(16.0, ge=0.0, le=160.0, description="Sagitta of the curved plaque (0 = flat)")

    # --- Custom 3D import -----------------------------------------------
    custom_mesh_id: str = ""
    custom_projection: ProjectionMode = "planar"
    custom_scale: float = Field(1.0, ge=0.05, le=20.0, description="Scale for imported 3D model")
    custom_rot_x: float = Field(0.0, ge=-180.0, le=180.0)
    custom_rot_y: float = Field(0.0, ge=-180.0, le=180.0)
    custom_rot_z: float = Field(0.0, ge=-180.0, le=180.0)

    # --- Openings / mounting (sphere and dome) ---------------------------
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
    edge_feather: float = Field(4.0, ge=0.0, le=45.0, description="Feather the photo edge (sphere/dome)")
    panel_edge_feather: float = Field(0.0, ge=0.0, le=30.0, description="Feather the photo edge (plaques)")
    hole_margin: float = Field(6.0, ge=2.0, le=45.0, description="Solid band around openings")

    # --- Image fitting (single-image / legacy path) --------------------
    fit: FitMode = "contain"
    zoom: float = Field(1.0, ge=0.2, le=5.0)
    pan_x: float = Field(0.0, ge=-1.0, le=1.0)
    pan_y: float = Field(0.0, ge=-1.0, le=1.0)
    brightness: float = Field(0.0, ge=-1.0, le=1.0)
    contrast: float = Field(0.0, ge=-1.0, le=1.0)
    gamma: float = Field(1.0, ge=0.2, le=3.0)
    invert: bool = False

    # --- Mesh / print hints --------------------------------------------
    detail_mode: DetailMode = "photo"
    texel: float = Field(
        0.5,
        ge=0.02,
        le=2.0,
        description="Maximum mm between mesh points; export refines it to the photo",
    )
    fixed_spacing: float = Field(
        0.2,
        ge=0.02,
        le=2.0,
        description="Mesh spacing kept constant as the plaque grows",
    )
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

        if self.body == "sphere":
            for name, hole in (("top", self.top_hole), ("bottom", self.bottom_hole)):
                if hole / 2.0 + self.collar_wall >= min(outer_radius, inner_radius):
                    raise ValueError(f"{name} opening is too large for this sphere")
                if hole / 2.0 >= inner_radius:
                    raise ValueError(f"{name} opening is too large for this sphere")
        elif self.body == "dome":
            if self.dome_height <= max(4.0, self.base_thickness + 2.0):
                raise ValueError("dome height is too small for the base wall")
            top_out = self.top_hole / 2.0 + self.collar_wall
            if top_out >= outer_radius * 0.96:
                raise ValueError("top opening is too large for this dome")
            if self.top_hole / 2.0 + self.max_thickness >= outer_radius * 0.96:
                raise ValueError("top opening is too large for this dome")
            bottom_out = self.bottom_hole / 2.0 + self.collar_wall
            if bottom_out >= inner_radius - 0.5:
                raise ValueError("bottom opening plus collar is too large for this dome")
        else:
            inner_w = self.panel_width - 2.0 * self.panel_margin
            inner_h = self.panel_height - 2.0 * self.panel_margin
            if inner_w < 12.0 or inner_h < 12.0:
                raise ValueError("panel is too small for the photo margin")
            if (
                self.has_pedestal
                and self.stand_height > 0.0
                and self.stand_depth < self.max_thickness * 1.25
            ):
                raise ValueError("stand depth is too shallow for a stable plaque")
            if self.curve_depth > self.panel_width * 1.5:
                raise ValueError("curve depth is too large for this panel width")

        # Plaques: when a pedestal is enabled, keep base height and pedestal height in sync.
        if self.is_panel and self.has_pedestal:
            sh = float(self.stand_height)
            ph = float(self.pedestal_height)
            if sh != ph:
                # Prefer the non-default/explicit-looking value.
                # Default stand_height is 12.0, default pedestal_height is 8.0.
                if sh == 12.0 and ph == 8.0:
                    synced = 8.0  # both defaults; preserve pedestal default
                elif sh == 12.0 and ph != 8.0:
                    synced = ph
                elif ph == 8.0 and sh != 12.0:
                    synced = sh
                else:
                    synced = sh  # both explicit/changed: prefer Base height
                synced = max(2.0, min(40.0, synced))
                self.stand_height = synced
                self.pedestal_height = synced

        if self.pedestal_pocket_depth > 0.0 and self.pedestal_pocket_depth >= self.pedestal_height:
            raise ValueError("pocket depth must be smaller than the pedestal height")
        if self.pedestal_chamfer >= self.pedestal_height:
            raise ValueError("pedestal chamfer must be smaller than the pedestal height")
        return self

    # -- Derived geometry helpers --------------------------------------
    @property
    def outer_radius(self) -> float:
        return self.diameter / 2.0

    @property
    def inner_radius(self) -> float:
        return self.outer_radius - self.max_thickness

    @property
    def is_panel(self) -> bool:
        return self.body in ("flat", "curved")

    @property
    def has_pedestal(self) -> bool:
        return self.pedestal != "none"

    @property
    def has_plaque_stand(self) -> bool:
        """Plaques always have a stand/base; this is the stand height portion."""
        return self.is_panel

    @property
    def pedestal_seat_depth(self) -> float:
        """How deep the ornament sits into a separate pedestal.

        Plaques drop into a shallow locating pocket, whose depth can be
        overridden with ``pedestal_pocket_depth``.  Sphere and dome bodies drop
        in by their bottom collar, but always leave a solid floor.
        """
        if self.is_panel:
            seat = self.pedestal_pocket_depth if self.pedestal_pocket_depth > 0.0 else 1.2
            return max(0.0, min(seat, self.pedestal_height - 1.0))
        if self.bottom_collar <= 0.0:
            return 0.0
        return max(0.0, min(self.bottom_collar, self.pedestal_height - 1.5))

    @property
    def ornament_height(self) -> float:
        """Height of the ornament body alone."""
        if self.is_panel:
            return self.panel_total_height
        if self.body == "dome":
            return self.dome_height + self.top_collar + self.bottom_collar
        return 2.0 * self.outer_radius + self.top_collar + self.bottom_collar

    @property
    def assembled_height(self) -> float:
        """Height of the ornament plus pedestal, measured from the print bed."""
        if not self.has_pedestal:
            return self.ornament_height
        if self.pedestal == "integrated":
            return self.ornament_height + self.pedestal_height
        return self.ornament_height + self.pedestal_height - self.pedestal_seat_depth

    @property
    def panel_total_height(self) -> float:
        """Height from the print bed to the top edge of the plaque."""
        return self.stand_height + self.panel_height

    @property
    def panel_inner_width(self) -> float:
        return max(1.0, self.panel_width - 2.0 * self.panel_margin)

    @property
    def panel_inner_height(self) -> float:
        return max(1.0, self.panel_height - 2.0 * self.panel_margin)

    @property
    def map_aspect(self) -> float:
        """Aspect ratio of the photo canvas (width / height)."""
        if self.is_panel:
            return self.panel_inner_width / self.panel_inner_height
        return self.picture_width / self.picture_height

    def ring_counts(self) -> tuple[int, int]:
        """Return (phi_segments, theta_segments) for the spherical mesh."""
        circumference = math.pi * self.diameter
        n_phi = int(round(circumference / self.texel))
        n_phi = max(96, min(4096, n_phi))
        n_phi += n_phi % 2  # keep even for tidy symmetry
        n_theta = int(round(math.pi * self.outer_radius / self.texel))
        n_theta = max(48, min(2400, n_theta))
        return n_phi, n_theta

    def dome_counts(self) -> tuple[int, int]:
        """Return (phi_segments, theta_segments) for the dome body."""
        circumference = math.pi * self.diameter
        n_phi = int(round(circumference / self.texel))
        n_phi = max(96, min(4096, n_phi))
        n_phi += n_phi % 2
        n_theta = int(round(self.dome_height / self.texel))
        n_theta = max(32, min(2400, n_theta))
        return n_phi, n_theta

    def panel_counts(self) -> tuple[int, int]:
        """Return (column_segments, row_segments) for a plaque body."""
        n_u = int(round(self.panel_width / self.texel))
        n_u = max(24, min(4096, n_u))
        n_z = int(round(self.panel_total_height / self.texel))
        n_z = max(24, min(4096, n_z))
        return n_u, n_z


PRESETS: dict[str, dict] = {
    "ornament_ribbon": {
        "label": "Ribbon on top + LED below",
        "description": "Small ribbon loop on top, wide opening underneath for an LED puck or fairy light.",
        "settings": {
            "body": "sphere",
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
            "body": "sphere",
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
            "body": "sphere",
            "diameter": 45.0,
            "top_hole": 6.0,
            "bottom_hole": 10.0,
            "min_thickness": 0.7,
            "max_thickness": 2.921,
            "base_thickness": 2.0,
            "picture_width": 100.0,
            "picture_height": 100.0,
        },
    },
    "ornament_large": {
        "label": "Large 100 mm ornament",
        "description": "Statement bauble for a lamp base or a large LED puck.",
        "settings": {
            "body": "sphere",
            "diameter": 100.0,
            "top_hole": 10.0,
            "bottom_hole": 24.0,
            "min_thickness": 1.0,
            "max_thickness": 2.921,
            "base_thickness": 2.6,
            "collar_wall": 2.0,
            "top_collar": 4.0,
            "bottom_collar": 4.0,
            "picture_width": 115.0,
            "picture_height": 115.0,
            "texel": 0.6,
        },
    },
    "dome_ornament": {
        "label": "Dome ornament",
        "description": "Bell-shaped dome that sits on a shelf; light enters through the bottom opening.",
        "settings": {
            "body": "dome",
            "diameter": 72.0,
            "dome_height": 54.0,
            "min_thickness": 0.8,
            "max_thickness": 2.921,
            "base_thickness": 2.4,
            "top_hole": 8.0,
            "bottom_hole": 14.0,
            "top_collar": 3.0,
            "bottom_collar": 2.0,
            "collar_wall": 1.8,
            "picture_width": 150.0,
            "picture_height": 105.0,
        },
    },
    "plaque_flat": {
        "label": "Flat standing plaque",
        "description": "Upright rectangular plaque with a low fused base. Photo on the front face.",
        "settings": {
            "body": "flat",
            "panel_width": 86.0,
            "panel_height": 104.0,
            "panel_margin": 6.0,
            "stand_height": 12.0,
            "stand_depth": 22.0,
            "pedestal": "none",
            "min_thickness": 0.8,
            "max_thickness": 2.921,
            "base_thickness": 2.2,
        },
    },
    "plaque_curved": {
        "label": "Curved standing plaque",
        "description": "Upright plaque curved around a vertical arc, with a low fused base.",
        "settings": {
            "body": "curved",
            "panel_width": 92.0,
            "panel_height": 100.0,
            "panel_margin": 6.0,
            "stand_height": 12.0,
            "stand_depth": 22.0,
            "curve_depth": 20.0,
            "pedestal": "none",
            "min_thickness": 0.8,
            "max_thickness": 2.921,
            "base_thickness": 2.2,
        },
    },
}


def preset_settings(name: str) -> dict:
    if name not in PRESETS:
        raise KeyError(name)
    return dict(PRESETS[name]["settings"])
