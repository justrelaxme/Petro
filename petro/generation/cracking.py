"""
Secondary cracking models for oil-to-gas conversion.

In deeply buried source rocks (T > 150°C), oil undergoes thermal cracking
to produce dry gas (methane). This is critical for accurate gas prediction.

References:
- Pepper & Corvi (1995). Simple kinetic models of petroleum formation.
- Behar et al. (1997). Experimental simulation of gas generation.
"""

from typing import Dict, Optional, Tuple
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger

from petro.core.units import Units


class SecondaryCrackingKinetics(BaseModel):
    """
    Kinetic parameters for secondary cracking.

    Oil → C1-C5 gases + residue
    """

    activation_energies: list[float] = Field(
        ..., description="Activation energies for cracking reactions (kJ/mol)"
    )
    frequency_factors: Optional[list[float]] = Field(
        None, description="Frequency factors (1/s)"
    )
    weights: Optional[list[float]] = Field(
        None, description="Reaction weights (sum to 1.0)"
    )

    @staticmethod
    def get_default_kinetics(oil_type: str = "normal") -> "SecondaryCrackingKinetics":
        """
        Get default kinetics for secondary cracking.

        Parameters
        ----------
        oil_type : str
            Oil type: 'light', 'normal', 'heavy'

        Returns
        -------
        kinetics : SecondaryCrackingKinetics
            Default kinetic parameters
        """
        if oil_type == "light":
            # Light oil cracks easier (lower activation energies)
            E = [60, 62, 64, 66, 68, 70]
        elif oil_type == "heavy":
            # Heavy oil cracks harder (higher activation energies)
            E = [66, 68, 70, 72, 74, 76]
        else:  # normal
            # Normal oil (medium activation energies)
            E = [62, 64, 66, 68, 70, 72]

        weights = [1.0 / len(E)] * len(E)

        return SecondaryCrackingKinetics(activation_energies=E, weights=weights)


class SecondaryCrackingModel:
    """
    Secondary cracking model for oil-to-gas conversion.

    Models thermal cracking of oil in deep, hot source rocks:
    - C15+ oil → C1-C5 gas + pyrobitumen
    - Temperature threshold: ~150°C
    - Critical for deep basin gas prediction
    """

    def __init__(
        self,
        kinetics: Optional[SecondaryCrackingKinetics] = None,
        oil_type: str = "normal",
        gas_yield: float = 0.85,
    ):
        """
        Initialize secondary cracking model.

        Parameters
        ----------
        kinetics : SecondaryCrackingKinetics, optional
            Cracking kinetic parameters
        oil_type : str
            Oil type: 'light', 'normal', 'heavy'
        gas_yield : float
            Gas yield from cracking (0-1), default 0.85
        """
        if kinetics is None:
            self.kinetics = SecondaryCrackingKinetics.get_default_kinetics(oil_type)
        else:
            self.kinetics = kinetics

        self.oil_type = oil_type
        self.gas_yield = gas_yield
        self.R = Units.GAS_CONSTANT

        logger.debug(
            f"Initialized secondary cracking model: {oil_type} oil, "
            f"{len(self.kinetics.activation_energies)} reactions"
        )

    def calculate_cracking(
        self,
        temperature_history: np.ndarray,
        time_step: float,
        initial_oil: float,
        initial_gas: float = 0.0,
    ) -> Dict[str, float]:
        """
        Calculate oil cracking to gas over temperature history.

        Parameters
        ----------
        temperature_history : ndarray
            Temperature history in °C (oldest to youngest)
        time_step : float
            Time step in years
        initial_oil : float
            Initial oil mass (kg/m²)
        initial_gas : float
            Initial gas mass (kg/m²)

        Returns
        -------
        results : dict
            Cracking results:
            - cracking_ratio: Fraction of oil cracked (0-1)
            - oil_remaining: Remaining oil (kg/m²)
            - gas_from_cracking: Gas produced from cracking (kg/m²)
            - total_gas: Total gas (initial + cracked) (kg/m²)
            - pyrobitumen: Residue from cracking (kg/m²)
        """
        # Calculate transformation ratio for cracking
        TR_cracking, F_individual = self._calculate_cracking_ratio(
            temperature_history, time_step
        )

        # Apply cracking to oil
        oil_cracked = initial_oil * TR_cracking
        oil_remaining = initial_oil - oil_cracked

        # Gas produced from cracking
        gas_from_cracking = oil_cracked * self.gas_yield

        # Residue (pyrobitumen, coke)
        pyrobitumen = oil_cracked * (1.0 - self.gas_yield)

        # Total gas
        total_gas = initial_gas + gas_from_cracking

        logger.info(
            f"  Secondary cracking: TR={TR_cracking:.1%}, "
            f"Oil cracked={oil_cracked:.2f} kg/m², "
            f"Gas produced={gas_from_cracking:.2f} kg/m²"
        )

        return {
            "cracking_ratio": TR_cracking,
            "individual_ratios": F_individual,
            "oil_remaining": oil_remaining,
            "oil_cracked": oil_cracked,
            "gas_from_cracking": gas_from_cracking,
            "total_gas": total_gas,
            "pyrobitumen": pyrobitumen,
        }

    def _calculate_cracking_ratio(
        self, temperature_history: np.ndarray, time_step: float
    ) -> Tuple[float, np.ndarray]:
        """
        Calculate cracking transformation ratio.

        Uses parallel first-order reactions:
        dF_i/dt = A_i × exp(-E_i/RT) × (1 - F_i)

        Parameters
        ----------
        temperature_history : ndarray
            Temperature history in °C
        time_step : float
            Time step in years

        Returns
        -------
        TR : float
            Overall transformation ratio (0-1)
        F : ndarray
            Individual reaction ratios
        """
        # Convert parameters
        E = np.array(self.kinetics.activation_energies) * 1000.0  # J/mol
        n_reactions = len(E)

        if self.kinetics.frequency_factors is not None:
            A = np.array(self.kinetics.frequency_factors)
        else:
            A = np.full(n_reactions, 1e13)

        if self.kinetics.weights is not None:
            weights = np.array(self.kinetics.weights)
        else:
            weights = np.ones(n_reactions) / n_reactions

        # Convert temperature to Kelvin
        temps_K = Units.celsius_to_kelvin(temperature_history)
        dt = time_step * Units.YEARS_TO_SECONDS

        # Initialize transformation ratios
        F = np.zeros(n_reactions)

        # Integrate over temperature history
        for temp_K in temps_K:
            # Rate constants
            k = A * np.exp(-E / (self.R * temp_K))

            # Update transformation ratios
            dF = k * dt * (1.0 - F)
            F += dF
            F = np.clip(F, 0.0, 1.0)

        # Overall transformation ratio
        TR = np.sum(weights * F)

        return TR, F

    def calculate_cracking_time_series(
        self,
        temperature_history: np.ndarray,
        time_array: np.ndarray,
        oil_history: np.ndarray,
        gas_history: np.ndarray,
    ) -> Dict[str, np.ndarray]:
        """
        Calculate cracking evolution through time.

        Parameters
        ----------
        temperature_history : ndarray
            Temperature history (°C) [n_steps]
        time_array : ndarray
            Time array (Ma) [n_steps]
        oil_history : ndarray
            Oil generation history (kg/m²) [n_steps]
        gas_history : ndarray
            Gas generation history (kg/m²) [n_steps]

        Returns
        -------
        results : dict
            Time series of cracking results
        """
        n_steps = len(time_array)

        # Initialize arrays
        cracking_ratio = np.zeros(n_steps)
        oil_remaining = np.zeros(n_steps)
        gas_total = np.zeros(n_steps)
        oil_cracked_cum = np.zeros(n_steps)
        gas_from_cracking = np.zeros(n_steps)

        # Calculate time step
        if n_steps > 1:
            dt = (time_array[1] - time_array[0]) * 1e6  # Convert Ma to years
        else:
            dt = 1e6

        # Progressive cracking calculation
        F = np.zeros(len(self.kinetics.activation_energies))
        E = np.array(self.kinetics.activation_energies) * 1000.0
        A = np.full(len(E), 1e13)
        weights = np.array(self.kinetics.weights) if self.kinetics.weights else np.ones(len(E)) / len(E)

        for i in range(n_steps):
            temp_K = Units.celsius_to_kelvin(temperature_history[i])

            # Update cracking ratio
            k = A * np.exp(-E / (self.R * temp_K))
            dF = k * dt * Units.YEARS_TO_SECONDS * (1.0 - F)
            F += dF
            F = np.clip(F, 0.0, 1.0)

            TR = np.sum(weights * F)
            cracking_ratio[i] = TR

            # Apply to oil
            oil_available = oil_history[i]
            oil_cracked_total = oil_available * TR
            oil_remaining[i] = oil_available - oil_cracked_total
            oil_cracked_cum[i] = oil_cracked_total

            # Gas from cracking
            gas_from_cracking[i] = oil_cracked_total * self.gas_yield
            gas_total[i] = gas_history[i] + gas_from_cracking[i]

        return {
            "time": time_array,
            "cracking_ratio": cracking_ratio,
            "oil_remaining": oil_remaining,
            "oil_cracked": oil_cracked_cum,
            "gas_from_cracking": gas_from_cracking,
            "gas_total": gas_total,
        }

    def critical_temperature(self, time_scale: float = 1e6) -> float:
        """
        Estimate critical temperature for cracking onset.

        Temperature at which 10% cracking occurs over given time.

        Parameters
        ----------
        time_scale : float
            Time scale in years (default 1 Ma)

        Returns
        -------
        T_critical : float
            Critical temperature (°C)
        """
        # Use mean activation energy
        E_mean = np.mean(self.kinetics.activation_energies) * 1000.0  # J/mol
        A = 1e13  # 1/s

        # For 10% conversion (F = 0.1) in time_scale
        # F ≈ A × t × exp(-E/RT)
        # Solve for T
        F_target = 0.1
        t_seconds = time_scale * Units.YEARS_TO_SECONDS

        # ln(F/(A×t)) = -E/RT
        # T = -E / (R × ln(F/(A×t)))
        T_K = -E_mean / (self.R * np.log(F_target / (A * t_seconds)))
        T_C = Units.kelvin_to_celsius(T_K)

        return T_C

    def get_cracking_info(self) -> Dict:
        """Get cracking model information."""
        T_crit = self.critical_temperature(1e6)

        return {
            "oil_type": self.oil_type,
            "gas_yield": self.gas_yield,
            "n_reactions": len(self.kinetics.activation_energies),
            "E_min": min(self.kinetics.activation_energies),
            "E_max": max(self.kinetics.activation_energies),
            "critical_temp_1Ma": f"{T_crit:.1f}°C",
        }


def calculate_gas_composition_from_cracking(
    cracking_ratio: float, temperature: float
) -> Dict[str, float]:
    """
    Estimate gas composition from secondary cracking.

    Higher temperatures produce drier gas (more methane).

    Parameters
    ----------
    cracking_ratio : float
        Cracking transformation ratio (0-1)
    temperature : float
        Temperature (°C)

    Returns
    -------
    composition : dict
        Gas composition (fractions):
        - C1 (methane)
        - C2-C5 (wet gas)
    """
    if cracking_ratio < 0.1 or temperature < 140:
        # Early cracking: wetter gas
        return {"C1": 0.70, "C2_C5": 0.30}
    elif temperature < 170:
        # Moderate cracking
        return {"C1": 0.85, "C2_C5": 0.15}
    else:
        # Deep cracking: dry gas
        return {"C1": 0.95, "C2_C5": 0.05}
