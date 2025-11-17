"""Lithology definitions and database for basin modeling."""

from dataclasses import dataclass, field
from typing import Optional, Dict
import numpy as np
from pydantic import BaseModel, Field, field_validator


class Lithology(BaseModel):
    """
    Lithology properties for basin modeling.

    Attributes
    ----------
    name : str
        Lithology name
    density_grain : float
        Grain density (kg/m³)
    porosity_surface : float
        Surface porosity (fraction, 0-1)
    porosity_depth : float
        Compaction coefficient (1/km)
    thermal_conductivity : float
        Thermal conductivity (W/(m·K))
    heat_capacity : float
        Specific heat capacity (J/(kg·K))
    compaction_model : str
        Compaction model type ('athy', 'exponential', 'mechanical')
    permeability_ref : float
        Reference permeability (mD) at reference porosity
    toc : float
        Total Organic Carbon content (wt%)
    hi : float
        Hydrogen Index (mg HC/g TOC)
    kerogen_type : str
        Kerogen type (I, II, III, IV)
    """

    name: str = Field(..., description="Lithology name")
    density_grain: float = Field(2650.0, ge=1000.0, le=5000.0, description="Grain density (kg/m³)")
    porosity_surface: float = Field(
        0.60, ge=0.0, le=1.0, description="Surface porosity (fraction)"
    )
    porosity_depth: float = Field(
        0.51, ge=0.0, le=5.0, description="Compaction coefficient (1/km)"
    )
    thermal_conductivity: float = Field(
        2.5, ge=0.1, le=10.0, description="Thermal conductivity (W/(m·K))"
    )
    heat_capacity: float = Field(
        1000.0, ge=500.0, le=2000.0, description="Specific heat capacity (J/(kg·K))"
    )
    compaction_model: str = Field("athy", description="Compaction model")
    permeability_ref: float = Field(
        1.0, ge=0.0, description="Reference permeability (mD)"
    )
    toc: float = Field(0.0, ge=0.0, le=100.0, description="Total Organic Carbon (wt%)")
    hi: float = Field(0.0, ge=0.0, le=1000.0, description="Hydrogen Index (mg HC/g TOC)")
    kerogen_type: Optional[str] = Field(None, description="Kerogen type (I, II, III, IV)")

    @field_validator("compaction_model")
    @classmethod
    def validate_compaction_model(cls, v):
        """Validate compaction model type."""
        allowed = ["athy", "exponential", "mechanical"]
        if v not in allowed:
            raise ValueError(f"Compaction model must be one of {allowed}")
        return v

    def porosity_at_depth(self, depth_km: float | np.ndarray) -> float | np.ndarray:
        """
        Calculate porosity at given depth using Athy's law.

        φ(z) = φ₀ * exp(-c * z)

        Parameters
        ----------
        depth_km : float or array
            Depth in kilometers

        Returns
        -------
        porosity : float or array
            Porosity fraction (0-1)
        """
        return self.porosity_surface * np.exp(-self.porosity_depth * depth_km)

    def density_bulk(self, porosity: float | np.ndarray, fluid_density: float = 1000.0) -> float | np.ndarray:
        """
        Calculate bulk density.

        ρ_bulk = φ * ρ_fluid + (1 - φ) * ρ_grain

        Parameters
        ----------
        porosity : float or array
            Porosity fraction (0-1)
        fluid_density : float
            Fluid density (kg/m³), default is water

        Returns
        -------
        density : float or array
            Bulk density (kg/m³)
        """
        return porosity * fluid_density + (1 - porosity) * self.density_grain

    def effective_thermal_conductivity(
        self, porosity: float | np.ndarray, fluid_conductivity: float = 0.6
    ) -> float | np.ndarray:
        """
        Calculate effective thermal conductivity using geometric mean.

        λ_eff = λ_solid^(1-φ) * λ_fluid^φ

        Parameters
        ----------
        porosity : float or array
            Porosity fraction (0-1)
        fluid_conductivity : float
            Fluid thermal conductivity (W/(m·K)), default is water

        Returns
        -------
        conductivity : float or array
            Effective thermal conductivity (W/(m·K))
        """
        return (self.thermal_conductivity ** (1 - porosity)) * (fluid_conductivity ** porosity)


class LithologyDatabase:
    """Database of standard lithologies for basin modeling."""

    @staticmethod
    def get_standard_lithologies() -> Dict[str, Lithology]:
        """
        Get dictionary of standard lithologies.

        Returns
        -------
        lithologies : dict
            Dictionary of Lithology objects
        """
        return {
            "sandstone": Lithology(
                name="Sandstone",
                density_grain=2650.0,
                porosity_surface=0.49,
                porosity_depth=0.27,
                thermal_conductivity=4.0,
                heat_capacity=800.0,
                permeability_ref=100.0,
                toc=0.5,
                hi=50.0,
            ),
            "shale": Lithology(
                name="Shale",
                density_grain=2700.0,
                porosity_surface=0.63,
                porosity_depth=0.51,
                thermal_conductivity=1.5,
                heat_capacity=1000.0,
                permeability_ref=0.001,
                toc=2.0,
                hi=300.0,
                kerogen_type="II",
            ),
            "limestone": Lithology(
                name="Limestone",
                density_grain=2710.0,
                porosity_surface=0.40,
                porosity_depth=0.31,
                thermal_conductivity=2.5,
                heat_capacity=900.0,
                permeability_ref=10.0,
                toc=0.3,
                hi=100.0,
            ),
            "dolomite": Lithology(
                name="Dolomite",
                density_grain=2870.0,
                porosity_surface=0.35,
                porosity_depth=0.25,
                thermal_conductivity=5.0,
                heat_capacity=950.0,
                permeability_ref=5.0,
                toc=0.2,
                hi=80.0,
            ),
            "salt": Lithology(
                name="Salt",
                density_grain=2160.0,
                porosity_surface=0.01,
                porosity_depth=0.01,
                thermal_conductivity=6.0,
                heat_capacity=850.0,
                permeability_ref=0.0001,
                toc=0.0,
                hi=0.0,
            ),
            "coal": Lithology(
                name="Coal",
                density_grain=1400.0,
                porosity_surface=0.10,
                porosity_depth=0.05,
                thermal_conductivity=0.3,
                heat_capacity=1200.0,
                permeability_ref=1.0,
                toc=80.0,
                hi=200.0,
                kerogen_type="III",
            ),
            "source_rock": Lithology(
                name="Source Rock (Type II)",
                density_grain=2680.0,
                porosity_surface=0.65,
                porosity_depth=0.55,
                thermal_conductivity=1.8,
                heat_capacity=1050.0,
                permeability_ref=0.01,
                toc=5.0,
                hi=600.0,
                kerogen_type="II",
            ),
            "basement": Lithology(
                name="Basement",
                density_grain=2750.0,
                porosity_surface=0.01,
                porosity_depth=0.005,
                thermal_conductivity=3.0,
                heat_capacity=800.0,
                permeability_ref=0.0001,
                toc=0.0,
                hi=0.0,
            ),
        }

    @classmethod
    def get(cls, name: str) -> Lithology:
        """
        Get lithology by name.

        Parameters
        ----------
        name : str
            Lithology name

        Returns
        -------
        lithology : Lithology
            Lithology object

        Raises
        ------
        KeyError
            If lithology not found
        """
        lithologies = cls.get_standard_lithologies()
        key = name.lower().replace(" ", "_")
        if key not in lithologies:
            raise KeyError(
                f"Lithology '{name}' not found. Available: {list(lithologies.keys())}"
            )
        return lithologies[key]

    @classmethod
    def list_available(cls) -> list[str]:
        """List available lithologies."""
        return list(cls.get_standard_lithologies().keys())
