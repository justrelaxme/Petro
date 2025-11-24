"""
Pore pressure and overpressure modeling.

Implements multiple overpressure mechanisms:
1. Compaction disequilibrium (undercompaction)
2. Hydrocarbon generation (volume expansion)
3. Aquathermal pressuring
4. Load transfer (tectonic compression)
"""

from enum import Enum
from typing import Dict, Optional, Tuple
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger


class OverpressureMechanism(str, Enum):
    """Overpressure generation mechanisms."""

    COMPACTION = "compaction"  # Disequilibrium compaction
    HC_GENERATION = "hc_generation"  # Hydrocarbon generation
    AQUATHERMAL = "aquathermal"  # Aquathermal expansion
    TECTONIC = "tectonic"  # Tectonic loading
    COMBINED = "combined"  # Multiple mechanisms


def calculate_hydrostatic_pressure(depth: float, water_density: float = 1030.0) -> float:
    """
    Calculate hydrostatic pressure at depth.

    P_hydro = ρ_water × g × depth

    Parameters
    ----------
    depth : float
        Depth below sea level (m)
    water_density : float
        Water density (kg/m³), default 1030

    Returns
    -------
    pressure : float
        Hydrostatic pressure (MPa)
    """
    g = 9.81  # m/s²
    pressure_pa = water_density * g * depth
    pressure_mpa = pressure_pa / 1e6
    return pressure_mpa


def calculate_lithostatic_pressure(
    depth: float, average_density: float = 2400.0
) -> float:
    """
    Calculate lithostatic (overburden) pressure at depth.

    P_litho = ρ_bulk × g × depth

    Parameters
    ----------
    depth : float
        Depth (m)
    average_density : float
        Average bulk density (kg/m³), default 2400

    Returns
    -------
    pressure : float
        Lithostatic pressure (MPa)
    """
    g = 9.81  # m/s²
    pressure_pa = average_density * g * depth
    pressure_mpa = pressure_pa / 1e6
    return pressure_mpa


class BowersModel(BaseModel):
    """
    Bowers pore pressure model for shales.

    Based on Bowers (1995) velocity-effective stress relationship.

    Reference:
    Bowers, G.L. (1995). Pore pressure estimation from velocity data.
    SPE Drilling & Completion, 10(4), 176-183.
    """

    A: float = Field(5.0, description="Velocity coefficient A (km/s)")
    B: float = Field(0.76, description="Velocity exponent B")
    U: float = Field(
        0.8, description="Unloading exponent U (0.6-0.9 for different lithologies)"
    )

    def effective_stress_from_porosity(self, porosity: float) -> float:
        """
        Calculate effective stress from porosity using Bowers relationship.

        σ' = ((V - A) / B)^(1/B)

        Parameters
        ----------
        porosity : float
            Porosity (fraction)

        Returns
        -------
        effective_stress : float
            Effective stress (MPa)
        """
        # Simplified: relate porosity to velocity using empirical correlation
        # V ≈ 1.5 + 2.5 * (1 - porosity)  (km/s for shale)
        velocity = 1.5 + 2.5 * (1.0 - porosity)

        if velocity <= self.A:
            return 0.1  # Minimum stress

        sigma_eff = ((velocity - self.A) / self.B) ** (1.0 / self.B)
        return max(sigma_eff, 0.1)

    def porosity_from_effective_stress(
        self, effective_stress: float, max_stress: Optional[float] = None
    ) -> float:
        """
        Calculate porosity from effective stress.

        Two paths:
        1. Normal compaction: σ' increases monotonically
        2. Unloading: after maximum stress (erosion/uplift)

        Parameters
        ----------
        effective_stress : float
            Current effective stress (MPa)
        max_stress : float, optional
            Maximum effective stress experienced (MPa)

        Returns
        -------
        porosity : float
            Porosity (fraction)
        """
        if max_stress is None or effective_stress >= max_stress:
            # Normal compaction
            velocity = self.A + self.B * (effective_stress**self.B)
        else:
            # Unloading path
            v_max = self.A + self.B * (max_stress**self.B)
            velocity = v_max + self.B * (
                effective_stress**self.U - max_stress**self.U
            )

        # Convert velocity back to porosity
        porosity = 1.0 - (velocity - 1.5) / 2.5
        return np.clip(porosity, 0.01, 0.6)


class PorePressureModel:
    """
    Comprehensive pore pressure model for basin modeling.

    Combines multiple overpressure mechanisms:
    - Compaction disequilibrium
    - Hydrocarbon generation
    - Aquathermal pressuring
    - Tectonic effects
    """

    def __init__(
        self,
        bowers_params: Optional[BowersModel] = None,
        compaction_loading_rate: float = 10.0,
        permeability: float = 1e-18,
    ):
        """
        Initialize pore pressure model.

        Parameters
        ----------
        bowers_params : BowersModel, optional
            Bowers model parameters
        compaction_loading_rate : float
            Sedimentation/loading rate (m/Ma)
        permeability : float
            Average permeability (m²), default 1e-18 m² (1 mD)
        """
        if bowers_params is None:
            self.bowers = BowersModel()
        else:
            self.bowers = bowers_params

        self.loading_rate = compaction_loading_rate
        self.permeability = permeability

    def calculate_pore_pressure(
        self,
        depth: float,
        porosity: float,
        temperature: float,
        burial_rate: float = 0.0,
        hc_saturation: float = 0.0,
        lithology_type: str = "shale",
    ) -> Dict[str, float]:
        """
        Calculate pore pressure at given depth with multiple mechanisms.

        Parameters
        ----------
        depth : float
            Depth (m)
        porosity : float
            Porosity (fraction)
        temperature : float
            Temperature (°C)
        burial_rate : float
            Current burial rate (m/Ma)
        hc_saturation : float
            Hydrocarbon saturation (fraction)
        lithology_type : str
            Lithology type ('shale', 'sandstone', etc.)

        Returns
        -------
        results : dict
            Pressure results:
            - pore_pressure: Total pore pressure (MPa)
            - hydrostatic: Hydrostatic pressure (MPa)
            - lithostatic: Lithostatic pressure (MPa)
            - overpressure: Overpressure (MPa)
            - pressure_ratio: λ* = (Pp - Ph) / (Pl - Ph)
            - effective_stress: σ' = Pl - Pp (MPa)
            - contributions: Dict of overpressure contributions
        """
        # 1. Reference pressures
        P_hydro = calculate_hydrostatic_pressure(depth)

        # Average density depends on lithology and porosity
        if lithology_type == "shale":
            grain_density = 2700.0
        elif lithology_type == "sandstone":
            grain_density = 2650.0
        else:
            grain_density = 2700.0

        fluid_density = 1030.0
        bulk_density = porosity * fluid_density + (1 - porosity) * grain_density

        P_litho = calculate_lithostatic_pressure(depth, bulk_density)

        # 2. Compaction disequilibrium overpressure
        OP_compaction = self._overpressure_compaction(
            depth, porosity, burial_rate, lithology_type
        )

        # 3. Hydrocarbon generation overpressure
        OP_hc = self._overpressure_hc_generation(hc_saturation, porosity, temperature)

        # 4. Aquathermal pressuring
        OP_aquathermal = self._overpressure_aquathermal(
            temperature, depth, porosity, hc_saturation
        )

        # 5. Total overpressure
        OP_total = OP_compaction + OP_hc + OP_aquathermal

        # 6. Total pore pressure
        P_pore = P_hydro + OP_total

        # Limit pore pressure to lithostatic (fracture pressure)
        if P_pore > P_litho:
            logger.warning(
                f"Pore pressure ({P_pore:.1f} MPa) exceeds lithostatic ({P_litho:.1f} MPa) at {depth:.0f}m. Limiting to lithostatic."
            )
            P_pore = P_litho

        # 7. Derived parameters
        effective_stress = P_litho - P_pore
        overpressure = P_pore - P_hydro

        # Pressure ratio λ* (Bowers lambda star)
        if P_litho > P_hydro:
            pressure_ratio = (P_pore - P_hydro) / (P_litho - P_hydro)
        else:
            pressure_ratio = 0.0

        return {
            "pore_pressure": P_pore,
            "hydrostatic": P_hydro,
            "lithostatic": P_litho,
            "overpressure": overpressure,
            "pressure_ratio": pressure_ratio,
            "effective_stress": effective_stress,
            "contributions": {
                "compaction": OP_compaction,
                "hc_generation": OP_hc,
                "aquathermal": OP_aquathermal,
            },
        }

    def _overpressure_compaction(
        self, depth: float, porosity: float, burial_rate: float, lithology_type: str
    ) -> float:
        """
        Calculate overpressure from compaction disequilibrium.

        Rapid burial prevents fluid escape, leading to overpressure.

        Parameters
        ----------
        depth : float
            Depth (m)
        porosity : float
            Current porosity (fraction)
        burial_rate : float
            Burial rate (m/Ma)
        lithology_type : str
            Lithology type

        Returns
        -------
        overpressure : float
            Overpressure from compaction (MPa)
        """
        if lithology_type != "shale" or burial_rate < 1.0:
            return 0.0

        # Critical burial rate for overpressure generation
        # Depends on permeability and fluid viscosity
        critical_rate = 50.0  # m/Ma (typical)

        if burial_rate < critical_rate:
            return 0.0

        # Overpressure increases with burial rate and depth
        # Simplified model based on Audet (1996)
        rate_factor = (burial_rate - critical_rate) / critical_rate
        depth_factor = depth / 1000.0  # Normalize to km

        # Maximum overpressure limited by effective stress
        max_overpressure = depth_factor * 10.0  # ~10 MPa/km

        overpressure = max_overpressure * rate_factor * (1.0 - porosity / 0.6)

        return max(0.0, min(overpressure, max_overpressure))

    def _overpressure_hc_generation(
        self, hc_saturation: float, porosity: float, temperature: float
    ) -> float:
        """
        Calculate overpressure from hydrocarbon generation.

        Kerogen → Oil + Gas (volume expansion ~20-30%)

        Parameters
        ----------
        hc_saturation : float
            HC saturation (fraction)
        porosity : float
            Porosity (fraction)
        temperature : float
            Temperature (°C)

        Returns
        -------
        overpressure : float
            Overpressure from HC generation (MPa)
        """
        if hc_saturation < 0.1 or temperature < 80.0:
            return 0.0

        # Volume expansion factor
        # Kerogen density ~1200 kg/m³
        # Oil density ~850 kg/m³
        # Gas density ~200 kg/m³ at depth
        expansion_factor = 1.25  # 25% volume increase

        # Overpressure depends on HC saturation and confinement
        # Simplified model
        overpressure = (
            hc_saturation * porosity * expansion_factor * 5.0
        )  # ~5 MPa per 10% saturation

        return min(overpressure, 15.0)  # Limit to 15 MPa

    def _overpressure_aquathermal(
        self, temperature: float, depth: float, porosity: float, hc_saturation: float
    ) -> float:
        """
        Calculate overpressure from aquathermal pressuring.

        Water expansion due to heating in confined system.

        Parameters
        ----------
        temperature : float
            Temperature (°C)
        depth : float
            Depth (m)
        porosity : float
            Porosity (fraction)
        hc_saturation : float
            HC saturation (fraction)

        Returns
        -------
        overpressure : float
            Overpressure from aquathermal effect (MPa)
        """
        if temperature < 80.0 or depth < 2000.0:
            return 0.0

        # Water thermal expansion coefficient ~3e-4 /°C
        # Only significant in deeply buried, low permeability rocks
        water_saturation = 1.0 - hc_saturation
        thermal_expansion = 3e-4  # /°C

        # Temperature above which aquathermal becomes significant
        T_ref = 80.0

        # Overpressure from thermal expansion
        delta_T = temperature - T_ref
        overpressure = (
            porosity * water_saturation * thermal_expansion * delta_T * 100.0
        )  # Simplified

        return min(overpressure, 5.0)  # Typically limited effect

    def calculate_pressure_profile(
        self,
        depths: np.ndarray,
        porosities: np.ndarray,
        temperatures: np.ndarray,
        burial_rates: Optional[np.ndarray] = None,
        hc_saturations: Optional[np.ndarray] = None,
        lithology_types: Optional[list] = None,
    ) -> Dict[str, np.ndarray]:
        """
        Calculate pore pressure profile for multiple depths.

        Parameters
        ----------
        depths : ndarray
            Depths (m)
        porosities : ndarray
            Porosities (fraction)
        temperatures : ndarray
            Temperatures (°C)
        burial_rates : ndarray, optional
            Burial rates (m/Ma)
        hc_saturations : ndarray, optional
            HC saturations (fraction)
        lithology_types : list, optional
            Lithology types for each depth

        Returns
        -------
        results : dict
            Arrays of pressure results
        """
        n_points = len(depths)

        if burial_rates is None:
            burial_rates = np.zeros(n_points)
        if hc_saturations is None:
            hc_saturations = np.zeros(n_points)
        if lithology_types is None:
            lithology_types = ["shale"] * n_points

        # Initialize arrays
        pore_pressures = np.zeros(n_points)
        hydrostatic_pressures = np.zeros(n_points)
        lithostatic_pressures = np.zeros(n_points)
        overpressures = np.zeros(n_points)
        pressure_ratios = np.zeros(n_points)
        effective_stresses = np.zeros(n_points)

        # Calculate for each depth
        for i in range(n_points):
            result = self.calculate_pore_pressure(
                depths[i],
                porosities[i],
                temperatures[i],
                burial_rates[i],
                hc_saturations[i],
                lithology_types[i],
            )

            pore_pressures[i] = result["pore_pressure"]
            hydrostatic_pressures[i] = result["hydrostatic"]
            lithostatic_pressures[i] = result["lithostatic"]
            overpressures[i] = result["overpressure"]
            pressure_ratios[i] = result["pressure_ratio"]
            effective_stresses[i] = result["effective_stress"]

        return {
            "depth": depths,
            "pore_pressure": pore_pressures,
            "hydrostatic": hydrostatic_pressures,
            "lithostatic": lithostatic_pressures,
            "overpressure": overpressures,
            "pressure_ratio": pressure_ratios,
            "effective_stress": effective_stresses,
        }

    def estimate_fracture_pressure(
        self, depth: float, pore_pressure: float, poisson_ratio: float = 0.25
    ) -> float:
        """
        Estimate fracture pressure using Eaton's method.

        P_frac = (σ_v - α × P_p) / (1 - α) + P_p

        where α = ν / (1 - ν), ν is Poisson's ratio

        Parameters
        ----------
        depth : float
            Depth (m)
        pore_pressure : float
            Pore pressure (MPa)
        poisson_ratio : float
            Poisson's ratio (0.2-0.3 typical)

        Returns
        -------
        fracture_pressure : float
            Fracture pressure (MPa)
        """
        # Lithostatic stress
        sigma_v = calculate_lithostatic_pressure(depth)

        # Tectonic stress coefficient
        alpha = poisson_ratio / (1.0 - poisson_ratio)

        # Fracture pressure
        P_frac = (sigma_v - alpha * pore_pressure) / (1.0 - alpha) + pore_pressure

        return P_frac
