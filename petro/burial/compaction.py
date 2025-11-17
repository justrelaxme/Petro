"""Compaction models for sediments."""

from abc import ABC, abstractmethod
from typing import Optional
import numpy as np
from numba import jit

from petro.core.lithology import Lithology


class CompactionModel(ABC):
    """Abstract base class for compaction models."""

    @abstractmethod
    def porosity(self, depth: float | np.ndarray, lithology: Lithology) -> float | np.ndarray:
        """
        Calculate porosity at given depth.

        Parameters
        ----------
        depth : float or array
            Depth in meters
        lithology : Lithology
            Lithology object

        Returns
        -------
        porosity : float or array
            Porosity fraction (0-1)
        """
        pass

    @abstractmethod
    def effective_stress(
        self, depth: float | np.ndarray, pore_pressure: Optional[float | np.ndarray] = None
    ) -> float | np.ndarray:
        """
        Calculate effective stress.

        Parameters
        ----------
        depth : float or array
            Depth in meters
        pore_pressure : float or array, optional
            Pore pressure in Pa

        Returns
        -------
        effective_stress : float or array
            Effective stress in Pa
        """
        pass


class AthyCompaction(CompactionModel):
    """
    Athy's exponential compaction model.

    φ(z) = φ₀ * exp(-c * z)

    where:
    - φ(z) is porosity at depth z
    - φ₀ is surface porosity
    - c is compaction coefficient (1/km)
    - z is depth (km)

    References
    ----------
    Athy, L.F., 1930. Density, porosity, and compaction of sedimentary rocks.
    AAPG Bulletin, 14(1), pp.1-24.
    """

    def __init__(self, rho_grain: float = 2650.0, rho_fluid: float = 1000.0):
        """
        Initialize Athy compaction model.

        Parameters
        ----------
        rho_grain : float
            Grain density (kg/m³)
        rho_fluid : float
            Fluid density (kg/m³)
        """
        self.rho_grain = rho_grain
        self.rho_fluid = rho_fluid
        self.gravity = 9.80665  # m/s²

    def porosity(self, depth: float | np.ndarray, lithology: Lithology) -> float | np.ndarray:
        """Calculate porosity using Athy's law."""
        depth_km = np.asarray(depth) / 1000.0
        return lithology.porosity_surface * np.exp(-lithology.porosity_depth * depth_km)

    def bulk_density(
        self, depth: float | np.ndarray, lithology: Lithology
    ) -> float | np.ndarray:
        """
        Calculate bulk density.

        ρ_bulk = φ * ρ_fluid + (1 - φ) * ρ_grain

        Parameters
        ----------
        depth : float or array
            Depth in meters
        lithology : Lithology
            Lithology object

        Returns
        -------
        density : float or array
            Bulk density (kg/m³)
        """
        porosity = self.porosity(depth, lithology)
        return porosity * self.rho_fluid + (1 - porosity) * lithology.density_grain

    def effective_stress(
        self, depth: float | np.ndarray, pore_pressure: Optional[float | np.ndarray] = None
    ) -> float | np.ndarray:
        """
        Calculate effective stress.

        σ' = σ_total - P_pore

        Parameters
        ----------
        depth : float or array
            Depth in meters
        pore_pressure : float or array, optional
            Pore pressure in Pa. If None, assumes hydrostatic.

        Returns
        -------
        effective_stress : float or array
            Effective stress in Pa
        """
        depth = np.asarray(depth)

        # Total stress (lithostatic)
        # Simplified: use average bulk density
        avg_density = 2300.0  # kg/m³
        total_stress = avg_density * self.gravity * depth

        # Pore pressure (hydrostatic if not provided)
        if pore_pressure is None:
            pore_pressure = self.rho_fluid * self.gravity * depth

        return total_stress - pore_pressure

    def decompacted_thickness(
        self, current_thickness: float, current_depth: float, lithology: Lithology
    ) -> float:
        """
        Calculate original (decompacted) thickness.

        Uses the relation:
        Δz_original = ∫[φ(z)] dz / (1 - φ_avg)

        Parameters
        ----------
        current_thickness : float
            Current compacted thickness (m)
        current_depth : float
            Current burial depth to top of layer (m)
        lithology : Lithology
            Lithology object

        Returns
        -------
        original_thickness : float
            Decompacted thickness (m)
        """
        # Numerical integration
        n_points = 100
        depths = np.linspace(current_depth, current_depth + current_thickness, n_points)
        porosities = self.porosity(depths, lithology)

        # Average porosity
        phi_avg = np.mean(porosities)

        # Decompacted thickness
        decompacted = current_thickness * (1 - phi_avg) / (
            1 - lithology.porosity_surface
        )

        return decompacted


class ExponentialCompaction(CompactionModel):
    """
    Exponential compaction with effective stress dependency.

    φ(σ') = φ₀ * exp(-β * σ')

    where:
    - σ' is effective stress
    - β is compressibility coefficient
    """

    def __init__(
        self, beta: float = 1e-7, rho_grain: float = 2650.0, rho_fluid: float = 1000.0
    ):
        """
        Initialize exponential compaction model.

        Parameters
        ----------
        beta : float
            Compressibility coefficient (1/Pa)
        rho_grain : float
            Grain density (kg/m³)
        rho_fluid : float
            Fluid density (kg/m³)
        """
        self.beta = beta
        self.rho_grain = rho_grain
        self.rho_fluid = rho_fluid
        self.gravity = 9.80665

    def porosity(self, depth: float | np.ndarray, lithology: Lithology) -> float | np.ndarray:
        """Calculate porosity based on effective stress."""
        eff_stress = self.effective_stress(depth)
        return lithology.porosity_surface * np.exp(-self.beta * eff_stress)

    def effective_stress(
        self, depth: float | np.ndarray, pore_pressure: Optional[float | np.ndarray] = None
    ) -> float | np.ndarray:
        """Calculate effective stress."""
        depth = np.asarray(depth)

        # Simplified lithostatic stress
        avg_density = 2300.0
        total_stress = avg_density * self.gravity * depth

        if pore_pressure is None:
            pore_pressure = self.rho_fluid * self.gravity * depth

        return total_stress - pore_pressure


@jit(nopython=True)
def _calculate_compaction_numba(
    depths: np.ndarray, phi0: float, c: float
) -> np.ndarray:
    """
    JIT-compiled compaction calculation for performance.

    Parameters
    ----------
    depths : ndarray
        Depth array (m)
    phi0 : float
        Surface porosity
    c : float
        Compaction coefficient (1/km)

    Returns
    -------
    porosities : ndarray
        Porosity array
    """
    depths_km = depths / 1000.0
    return phi0 * np.exp(-c * depths_km)


def calculate_compaction_fast(
    depths: np.ndarray, phi0: float, c: float
) -> np.ndarray:
    """
    Fast compaction calculation using Numba JIT.

    Parameters
    ----------
    depths : ndarray
        Depth array (m)
    phi0 : float
        Surface porosity
    c : float
        Compaction coefficient (1/km)

    Returns
    -------
    porosities : ndarray
        Porosity array
    """
    return _calculate_compaction_numba(depths, phi0, c)
