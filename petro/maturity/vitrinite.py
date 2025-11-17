"""Vitrinite reflectance modeling for maturity assessment."""

from abc import ABC, abstractmethod
from typing import Optional
import numpy as np
from numba import jit
from loguru import logger

from petro.core.units import Units


class VitriniteReflectanceModel(ABC):
    """Abstract base class for vitrinite reflectance models."""

    @abstractmethod
    def calculate_ro(
        self, temperature_history: np.ndarray, time_step: float
    ) -> float:
        """
        Calculate vitrinite reflectance.

        Parameters
        ----------
        temperature_history : ndarray
            Temperature history in °C
        time_step : float
            Time step in years

        Returns
        -------
        ro : float
            Vitrinite reflectance (%)
        """
        pass


class EasyRoModel(VitriniteReflectanceModel):
    """
    Easy%Ro model by Sweeney & Burnham (1990).

    This is the most widely used vitrinite reflectance model in basin modeling.

    The model uses a parallel reaction kinetic approach with 20 reactions:

    dF_i/dt = k_i * (1 - F_i)
    k_i = A * exp(-E_i / RT)

    %Ro = exp(Σ(F_i * ln(r_i)))

    References
    ----------
    Sweeney, J.J. and Burnham, A.K., 1990. Evaluation of a simple model of
    vitrinite reflectance based on chemical kinetics. AAPG bulletin, 74(10), pp.1559-1570.
    """

    def __init__(self):
        """Initialize Easy%Ro model with kinetic parameters."""
        # 20 parallel reactions
        self.n_reactions = 20

        # Activation energies (kJ/mol)
        self.E = np.array([
            34.0, 36.0, 38.0, 40.0, 42.0, 44.0, 46.0, 48.0, 50.0, 52.0,
            54.0, 56.0, 58.0, 60.0, 62.0, 64.0, 66.0, 68.0, 70.0, 72.0
        ]) * 1000.0  # Convert to J/mol

        # Frequency factor (1/Ma)
        self.A = 1e13  # s⁻¹

        # Stoichiometric coefficients
        self.stoich = np.array([
            0.03, 0.03, 0.04, 0.04, 0.05, 0.05, 0.06, 0.04, 0.04, 0.05,
            0.06, 0.06, 0.06, 0.05, 0.05, 0.04, 0.03, 0.02, 0.02, 0.01
        ])

        # Reference vitrinite reflectance values for each reaction
        self.r = np.array([
            0.35, 0.37, 0.39, 0.41, 0.43, 0.45, 0.47, 0.49, 0.51, 0.53,
            0.55, 0.57, 0.59, 0.61, 0.63, 0.65, 0.67, 0.69, 0.71, 0.73
        ])

        # Gas constant
        self.R = Units.GAS_CONSTANT

    def calculate_ro(
        self, temperature_history: np.ndarray, time_step: float
    ) -> float:
        """
        Calculate vitrinite reflectance from temperature history.

        Parameters
        ----------
        temperature_history : ndarray
            Temperature history in °C (from oldest to youngest)
        time_step : float
            Time step in years

        Returns
        -------
        ro : float
            Vitrinite reflectance (%)
        """
        # Initialize transformation ratios
        F = np.zeros(self.n_reactions)

        # Convert temperatures to Kelvin
        temps_K = Units.celsius_to_kelvin(temperature_history)

        # Time step in seconds
        dt = time_step * Units.YEARS_TO_SECONDS

        # Integrate kinetic equations
        for temp_K in temps_K:
            # Rate constants for all reactions
            k = self.A * np.exp(-self.E / (self.R * temp_K))

            # Update transformation ratios (implicit Euler for stability)
            F = F + (k * dt * (1 - F))
            F = np.clip(F, 0.0, 1.0)  # Keep in [0, 1]

        # Calculate weighted %Ro
        ro_calculated = np.exp(np.sum(self.stoich * F * np.log(self.r)))

        return ro_calculated

    def calculate_ro_profile(
        self,
        temperature_histories: np.ndarray,
        time_step: float,
        depths: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        """
        Calculate vitrinite reflectance profile for multiple depths.

        Parameters
        ----------
        temperature_histories : ndarray
            Temperature histories (n_depths, n_timesteps) in °C
        time_step : float
            Time step in years
        depths : ndarray, optional
            Depth array for logging

        Returns
        -------
        ro_profile : ndarray
            Vitrinite reflectance at each depth (%)
        """
        n_depths = temperature_histories.shape[0]
        ro_profile = np.zeros(n_depths)

        for i in range(n_depths):
            ro_profile[i] = self.calculate_ro(temperature_histories[i], time_step)

            if depths is not None and i % 10 == 0:
                logger.debug(
                    f"  Depth {depths[i]:.1f} m: Ro = {ro_profile[i]:.2f}%"
                )

        return ro_profile


@jit(nopython=True)
def _calculate_ro_numba(
    temps_K: np.ndarray,
    dt: float,
    E: np.ndarray,
    A: float,
    R: float,
    stoich: np.ndarray,
    r: np.ndarray,
) -> float:
    """
    JIT-compiled vitrinite reflectance calculation.

    Parameters
    ----------
    temps_K : ndarray
        Temperature history in Kelvin
    dt : float
        Time step in seconds
    E : ndarray
        Activation energies (J/mol)
    A : float
        Frequency factor (1/s)
    R : float
        Gas constant (J/(mol·K))
    stoich : ndarray
        Stoichiometric coefficients
    r : ndarray
        Reference Ro values

    Returns
    -------
    ro : float
        Vitrinite reflectance (%)
    """
    n_reactions = len(E)
    F = np.zeros(n_reactions)

    for temp_K in temps_K:
        k = A * np.exp(-E / (R * temp_K))
        F = F + (k * dt * (1.0 - F))
        F = np.clip(F, 0.0, 1.0)

    # Calculate weighted Ro
    log_r = np.log(r)
    weighted_sum = 0.0
    for i in range(n_reactions):
        weighted_sum += stoich[i] * F[i] * log_r[i]

    return np.exp(weighted_sum)


class SimplifiedRoModel(VitriniteReflectanceModel):
    """
    Simplified vitrinite reflectance model based on TTI.

    Time-Temperature Index (TTI) approach.
    """

    def __init__(self, base_temp: float = 105.0, doubling_interval: float = 10.0):
        """
        Initialize simplified Ro model.

        Parameters
        ----------
        base_temp : float
            Base temperature in °C (default: 105°C)
        doubling_interval : float
            Temperature interval for rate doubling (default: 10°C)
        """
        self.base_temp = base_temp
        self.doubling_interval = doubling_interval

    def calculate_ro(
        self, temperature_history: np.ndarray, time_step: float
    ) -> float:
        """
        Calculate vitrinite reflectance using TTI.

        TTI = Σ(2^((T - T_base) / ΔT) * Δt)

        Parameters
        ----------
        temperature_history : ndarray
            Temperature history in °C
        time_step : float
            Time step in years

        Returns
        -------
        ro : float
            Vitrinite reflectance (%)
        """
        # Calculate TTI
        tti = 0.0
        for temp in temperature_history:
            if temp >= self.base_temp:
                rate_factor = 2.0 ** ((temp - self.base_temp) / self.doubling_interval)
                tti += rate_factor * time_step

        # Convert TTI to Ro (empirical relationship)
        if tti < 1:
            ro = 0.3
        elif tti < 15:
            ro = 0.5 + 0.03 * np.log10(tti)
        elif tti < 160:
            ro = 0.7 + 0.1 * np.log10(tti)
        else:
            ro = 1.3 + 0.3 * np.log10(tti / 160)

        return max(0.3, ro)


def calculate_maturity_stage(ro: float) -> str:
    """
    Determine maturity stage from vitrinite reflectance.

    Parameters
    ----------
    ro : float
        Vitrinite reflectance (%)

    Returns
    -------
    stage : str
        Maturity stage description
    """
    if ro < 0.5:
        return "Immature"
    elif ro < 0.6:
        return "Early Mature (Oil Window Start)"
    elif ro < 1.0:
        return "Peak Oil Generation"
    elif ro < 1.3:
        return "Late Mature (Oil Window End)"
    elif ro < 2.0:
        return "Main Gas Generation"
    else:
        return "Post-Mature (Dry Gas)"
