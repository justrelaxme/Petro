"""General kinetic models for organic matter transformation."""

from typing import Optional, Tuple
import numpy as np
from numba import jit
from loguru import logger

from petro.core.units import Units


class ArrheniusKinetics:
    """
    Arrhenius kinetics for thermal decomposition.

    dα/dt = A * exp(-E / RT) * (1 - α)^n

    where:
    - α is transformation ratio (0-1)
    - A is frequency factor (1/s)
    - E is activation energy (J/mol)
    - R is gas constant
    - T is temperature (K)
    - n is reaction order
    """

    def __init__(
        self,
        activation_energy: float,
        frequency_factor: float = 1e13,
        reaction_order: float = 1.0,
    ):
        """
        Initialize Arrhenius kinetics.

        Parameters
        ----------
        activation_energy : float
            Activation energy (kJ/mol)
        frequency_factor : float
            Frequency factor (1/s), default 1e13
        reaction_order : float
            Reaction order, default 1.0 (first-order)
        """
        self.E = activation_energy * 1000.0  # Convert to J/mol
        self.A = frequency_factor
        self.n = reaction_order
        self.R = Units.GAS_CONSTANT

    def rate_constant(self, temperature_K: float) -> float:
        """
        Calculate rate constant at given temperature.

        k = A * exp(-E / RT)

        Parameters
        ----------
        temperature_K : float
            Temperature in Kelvin

        Returns
        -------
        k : float
            Rate constant (1/s)
        """
        return self.A * np.exp(-self.E / (self.R * temperature_K))

    def reaction_rate(self, temperature_K: float, alpha: float) -> float:
        """
        Calculate reaction rate.

        dα/dt = k * (1 - α)^n

        Parameters
        ----------
        temperature_K : float
            Temperature in Kelvin
        alpha : float
            Current transformation ratio (0-1)

        Returns
        -------
        rate : float
            Reaction rate (1/s)
        """
        k = self.rate_constant(temperature_K)
        return k * (1.0 - alpha) ** self.n

    def integrate(
        self,
        temperature_history: np.ndarray,
        time_step: float,
        initial_alpha: float = 0.0,
    ) -> np.ndarray:
        """
        Integrate kinetic equation over temperature history.

        Parameters
        ----------
        temperature_history : ndarray
            Temperature history in °C
        time_step : float
            Time step in years
        initial_alpha : float
            Initial transformation ratio

        Returns
        -------
        alpha_history : ndarray
            Transformation ratio history
        """
        temps_K = Units.celsius_to_kelvin(temperature_history)
        dt = time_step * Units.YEARS_TO_SECONDS

        alpha_history = np.zeros(len(temperature_history))
        alpha = initial_alpha

        for i, temp_K in enumerate(temps_K):
            rate = self.reaction_rate(temp_K, alpha)
            alpha += rate * dt
            alpha = min(alpha, 1.0)  # Clip at 1.0
            alpha_history[i] = alpha

        return alpha_history


class TransformationRatio:
    """
    Transformation ratio calculation for multiple parallel reactions.

    Used for kerogen transformation and hydrocarbon generation.
    """

    def __init__(self, activation_energies: np.ndarray, frequency_factors: Optional[np.ndarray] = None):
        """
        Initialize transformation ratio calculator.

        Parameters
        ----------
        activation_energies : ndarray
            Array of activation energies (kJ/mol)
        frequency_factors : ndarray, optional
            Array of frequency factors (1/s). If None, uses constant 1e13
        """
        self.E = np.array(activation_energies) * 1000.0  # Convert to J/mol
        self.n_reactions = len(self.E)

        if frequency_factors is None:
            self.A = np.full(self.n_reactions, 1e13)
        else:
            self.A = np.array(frequency_factors)

        self.R = Units.GAS_CONSTANT

    def calculate(
        self,
        temperature_history: np.ndarray,
        time_step: float,
        weights: Optional[np.ndarray] = None,
    ) -> Tuple[float, np.ndarray]:
        """
        Calculate overall transformation ratio.

        Parameters
        ----------
        temperature_history : ndarray
            Temperature history in °C (oldest to youngest)
        time_step : float
            Time step in years
        weights : ndarray, optional
            Weights for each reaction. If None, uses equal weights.

        Returns
        -------
        TR : float
            Overall transformation ratio (0-1)
        F : ndarray
            Individual transformation ratios for each reaction
        """
        if weights is None:
            weights = np.ones(self.n_reactions) / self.n_reactions

        # Initialize transformation ratios
        F = np.zeros(self.n_reactions)

        # Convert to Kelvin
        temps_K = Units.celsius_to_kelvin(temperature_history)
        dt = time_step * Units.YEARS_TO_SECONDS

        # Integrate
        for temp_K in temps_K:
            k = self.A * np.exp(-self.E / (self.R * temp_K))
            dF = k * dt * (1.0 - F)
            F += dF
            F = np.clip(F, 0.0, 1.0)

        # Overall transformation ratio
        TR = np.sum(weights * F)

        return TR, F


class MaturityCalculator:
    """
    Comprehensive maturity calculator combining multiple methods.
    """

    def __init__(self):
        """Initialize maturity calculator."""
        self.R = Units.GAS_CONSTANT

    def calculate_ttmax(self, temperature_history: np.ndarray) -> float:
        """
        Calculate maximum temperature experienced.

        Parameters
        ----------
        temperature_history : ndarray
            Temperature history in °C

        Returns
        -------
        ttmax : float
            Maximum temperature (°C)
        """
        return np.max(temperature_history)

    def calculate_time_temperature_integral(
        self,
        temperature_history: np.ndarray,
        time_step: float,
        activation_energy: float = 200.0,
    ) -> float:
        """
        Calculate generalized time-temperature integral.

        TTI = ∫ exp(-E/RT) dt

        Parameters
        ----------
        temperature_history : ndarray
            Temperature history in °C
        time_step : float
            Time step in years
        activation_energy : float
            Activation energy (kJ/mol), default 200

        Returns
        -------
        tti : float
            Time-temperature integral
        """
        E = activation_energy * 1000.0  # J/mol
        temps_K = Units.celsius_to_kelvin(temperature_history)
        dt = time_step * Units.YEARS_TO_SECONDS

        rates = np.exp(-E / (self.R * temps_K))
        tti = np.sum(rates * dt)

        return tti

    def estimate_maturity_from_tmax(self, tmax: float) -> dict:
        """
        Estimate maturity parameters from maximum temperature.

        Parameters
        ----------
        tmax : float
            Maximum temperature (°C)

        Returns
        -------
        maturity : dict
            Dictionary with estimated maturity parameters
        """
        # Empirical correlations (simplified)
        if tmax < 60:
            stage = "Immature"
            ro_est = 0.3
            tr_est = 0.0
        elif tmax < 90:
            stage = "Early Mature"
            ro_est = 0.3 + 0.01 * (tmax - 60)
            tr_est = 0.05
        elif tmax < 120:
            stage = "Peak Oil"
            ro_est = 0.6 + 0.013 * (tmax - 90)
            tr_est = 0.1 + 0.02 * (tmax - 90)
        elif tmax < 150:
            stage = "Late Mature"
            ro_est = 1.0 + 0.02 * (tmax - 120)
            tr_est = 0.7 + 0.008 * (tmax - 120)
        else:
            stage = "Post-Mature"
            ro_est = 1.6 + 0.01 * (tmax - 150)
            tr_est = min(0.95, 0.94 + 0.0004 * (tmax - 150))

        return {
            "stage": stage,
            "tmax": tmax,
            "ro_estimated": ro_est,
            "transformation_ratio": tr_est,
        }


@jit(nopython=True)
def _transformation_ratio_numba(
    temps_K: np.ndarray,
    dt: float,
    E: np.ndarray,
    A: np.ndarray,
    R: float,
    weights: np.ndarray,
) -> float:
    """
    JIT-compiled transformation ratio calculation.

    Parameters
    ----------
    temps_K : ndarray
        Temperature history in Kelvin
    dt : float
        Time step in seconds
    E : ndarray
        Activation energies (J/mol)
    A : ndarray
        Frequency factors (1/s)
    R : float
        Gas constant
    weights : ndarray
        Reaction weights

    Returns
    -------
    TR : float
        Overall transformation ratio
    """
    n_reactions = len(E)
    F = np.zeros(n_reactions)

    for temp_K in temps_K:
        for i in range(n_reactions):
            k = A[i] * np.exp(-E[i] / (R * temp_K))
            dF = k * dt * (1.0 - F[i])
            F[i] += dF
            if F[i] > 1.0:
                F[i] = 1.0

    # Weighted sum
    TR = 0.0
    for i in range(n_reactions):
        TR += weights[i] * F[i]

    return TR
