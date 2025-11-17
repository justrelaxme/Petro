"""Kerogen transformation and hydrocarbon generation models."""

from enum import Enum
from typing import Dict, Tuple, Optional
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger

from petro.core.units import Units
from petro.maturity.kinetics import TransformationRatio


class KerogenType(str, Enum):
    """Kerogen types based on origin and composition."""

    TYPE_I = "I"  # Algal, lacustrine - oil-prone
    TYPE_II = "II"  # Marine - oil-prone
    TYPE_III = "III"  # Terrestrial - gas-prone
    TYPE_IV = "IV"  # Inertinite - inert


class KerogenKinetics(BaseModel):
    """
    Kinetic parameters for kerogen transformation.

    Based on distributed activation energy models.
    """

    kerogen_type: KerogenType = Field(..., description="Kerogen type")
    activation_energies: list[float] = Field(
        ..., description="Activation energies (kJ/mol)"
    )
    frequency_factors: Optional[list[float]] = Field(
        None, description="Frequency factors (1/s)"
    )
    weights: Optional[list[float]] = Field(None, description="Reaction weights")

    @staticmethod
    def get_default_kinetics(kerogen_type: KerogenType) -> "KerogenKinetics":
        """
        Get default kinetic parameters for kerogen type.

        Parameters
        ----------
        kerogen_type : KerogenType
            Type of kerogen

        Returns
        -------
        kinetics : KerogenKinetics
            Kinetic parameters
        """
        if kerogen_type == KerogenType.TYPE_I:
            # Type I: Low activation energies (early maturation)
            E = [48, 50, 52, 54, 56, 58, 60, 62, 64, 66]
        elif kerogen_type == KerogenType.TYPE_II:
            # Type II: Medium activation energies
            E = [50, 52, 54, 56, 58, 60, 62, 64, 66, 68]
        elif kerogen_type == KerogenType.TYPE_III:
            # Type III: High activation energies (late maturation)
            E = [52, 54, 56, 58, 60, 62, 64, 66, 68, 70]
        else:  # Type IV
            # Type IV: Very high activation energies (mostly inert)
            E = [60, 62, 64, 66, 68, 70, 72, 74, 76, 78]

        # Equal weights for all reactions
        weights = [1.0 / len(E)] * len(E)

        return KerogenKinetics(
            kerogen_type=kerogen_type,
            activation_energies=E,
            weights=weights,
        )


class KerogenModel:
    """
    Kerogen transformation model for hydrocarbon generation.

    Models the transformation of kerogen to oil and gas based on
    thermal history and kinetic parameters.
    """

    def __init__(
        self,
        kerogen_type: KerogenType,
        toc: float,
        hi: float,
        kinetics: Optional[KerogenKinetics] = None,
    ):
        """
        Initialize kerogen model.

        Parameters
        ----------
        kerogen_type : KerogenType
            Type of kerogen
        toc : float
            Total Organic Carbon content (wt%)
        hi : float
            Hydrogen Index (mg HC/g TOC)
        kinetics : KerogenKinetics, optional
            Kinetic parameters. If None, uses defaults for kerogen type.
        """
        self.kerogen_type = kerogen_type
        self.toc = toc
        self.hi = hi

        if kinetics is None:
            self.kinetics = KerogenKinetics.get_default_kinetics(kerogen_type)
        else:
            self.kinetics = kinetics

        # Create transformation ratio calculator
        self.tr_calculator = TransformationRatio(
            activation_energies=np.array(self.kinetics.activation_energies),
            frequency_factors=None,
        )

        logger.debug(
            f"Initialized {kerogen_type} kerogen model: "
            f"TOC={toc}%, HI={hi} mg HC/g TOC"
        )

    def calculate_generation(
        self,
        temperature_history: np.ndarray,
        time_step: float,
        layer_thickness: float = 100.0,
    ) -> Dict[str, float]:
        """
        Calculate hydrocarbon generation.

        Parameters
        ----------
        temperature_history : ndarray
            Temperature history in °C (oldest to youngest)
        time_step : float
            Time step in years
        layer_thickness : float
            Layer thickness in meters

        Returns
        -------
        results : dict
            Generation results including:
            - transformation_ratio: Overall TR (0-1)
            - oil_generated: Oil generated (kg/m²)
            - gas_generated: Gas generated (kg/m²)
            - total_hc: Total hydrocarbons (kg/m²)
        """
        # Calculate transformation ratio
        TR, F_individual = self.tr_calculator.calculate(
            temperature_history,
            time_step,
            weights=np.array(self.kinetics.weights) if self.kinetics.weights else None,
        )

        # Calculate mass of hydrocarbons generated
        # HC mass = TOC × HI × TR × rock volume

        # Assume average rock density (simplified)
        rock_density = 2500.0  # kg/m³

        # Mass of rock per unit area
        rock_mass = rock_density * layer_thickness  # kg/m²

        # Mass of TOC
        toc_mass = rock_mass * (self.toc / 100.0)  # kg/m²

        # Hydrocarbon potential
        hc_potential = toc_mass * (self.hi / 1000.0)  # kg HC/m²

        # Total generated HC
        total_hc = hc_potential * TR  # kg/m²

        # Oil/gas split depends on kerogen type
        oil_fraction, gas_fraction = self._get_product_distribution(TR)

        oil_generated = total_hc * oil_fraction
        gas_generated = total_hc * gas_fraction

        logger.info(
            f"  TR = {TR:.2%}, Total HC = {total_hc:.2f} kg/m², "
            f"Oil = {oil_generated:.2f} kg/m², Gas = {gas_generated:.2f} kg/m²"
        )

        return {
            "transformation_ratio": TR,
            "individual_ratios": F_individual,
            "oil_generated": oil_generated,
            "gas_generated": gas_generated,
            "total_hc": total_hc,
            "hc_potential": hc_potential,
        }

    def _get_product_distribution(self, TR: float) -> Tuple[float, float]:
        """
        Get oil/gas distribution based on kerogen type and maturity.

        Parameters
        ----------
        TR : float
            Transformation ratio

        Returns
        -------
        oil_fraction : float
            Fraction of products as oil
        gas_fraction : float
            Fraction of products as gas
        """
        if self.kerogen_type == KerogenType.TYPE_I:
            # Type I: Mainly oil at low TR, then gas
            if TR < 0.3:
                return 0.95, 0.05
            elif TR < 0.6:
                return 0.85, 0.15
            elif TR < 0.8:
                return 0.60, 0.40
            else:
                return 0.30, 0.70

        elif self.kerogen_type == KerogenType.TYPE_II:
            # Type II: Oil-prone but more gas at high maturity
            if TR < 0.3:
                return 0.90, 0.10
            elif TR < 0.6:
                return 0.80, 0.20
            elif TR < 0.8:
                return 0.55, 0.45
            else:
                return 0.25, 0.75

        elif self.kerogen_type == KerogenType.TYPE_III:
            # Type III: Gas-prone
            if TR < 0.3:
                return 0.40, 0.60
            elif TR < 0.6:
                return 0.30, 0.70
            else:
                return 0.15, 0.85

        else:  # Type IV
            # Type IV: Mostly inert, little generation
            return 0.10, 0.90

    def calculate_generation_rate(
        self,
        temperature: float,
        current_TR: float,
    ) -> float:
        """
        Calculate instantaneous generation rate.

        dTR/dt at current temperature and TR

        Parameters
        ----------
        temperature : float
            Current temperature (°C)
        current_TR : float
            Current transformation ratio (0-1)

        Returns
        -------
        rate : float
            Generation rate (1/year)
        """
        temp_K = Units.celsius_to_kelvin(temperature)

        # Average rate from all reactions
        E = np.array(self.kinetics.activation_energies) * 1000.0  # J/mol
        A = 1e13  # 1/s
        R = Units.GAS_CONSTANT

        k_avg = np.mean(A * np.exp(-E / (R * temp_K)))

        # Rate (assuming first-order)
        rate_per_second = k_avg * (1.0 - current_TR)

        # Convert to per year
        rate_per_year = rate_per_second * Units.YEARS_TO_SECONDS

        return rate_per_year

    def get_kerogen_info(self) -> Dict:
        """Get kerogen model information."""
        return {
            "kerogen_type": self.kerogen_type.value,
            "toc": self.toc,
            "hi": self.hi,
            "n_reactions": len(self.kinetics.activation_energies),
            "E_min": min(self.kinetics.activation_energies),
            "E_max": max(self.kinetics.activation_energies),
        }
