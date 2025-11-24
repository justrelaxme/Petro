"""Hydrocarbon expulsion models."""

from typing import Dict
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger


class ExpulsionEfficiency(BaseModel):
    """
    Expulsion efficiency model parameters.

    Models the fraction of generated hydrocarbons that are expelled
    from the source rock.
    """

    threshold_TR: float = Field(
        0.10, ge=0.0, le=1.0, description="TR threshold for expulsion start"
    )
    max_efficiency: float = Field(
        0.90, ge=0.0, le=1.0, description="Maximum expulsion efficiency"
    )
    efficiency_exponent: float = Field(
        2.0, ge=1.0, le=5.0, description="Efficiency curve exponent"
    )

    def calculate_efficiency(self, TR: float) -> float:
        """
        Calculate expulsion efficiency at given transformation ratio.

        Efficiency increases with TR following a power law:
        η(TR) = η_max * ((TR - TR_threshold) / (1 - TR_threshold))^n

        Parameters
        ----------
        TR : float
            Transformation ratio (0-1)

        Returns
        -------
        efficiency : float
            Expulsion efficiency (0-1)
        """
        if TR < self.threshold_TR:
            return 0.0

        normalized_TR = (TR - self.threshold_TR) / (1.0 - self.threshold_TR)
        efficiency = self.max_efficiency * (normalized_TR ** self.efficiency_exponent)

        return min(efficiency, self.max_efficiency)


class ExpulsionModel:
    """
    Hydrocarbon expulsion model.

    Models the expulsion of generated hydrocarbons from source rock
    based on transformation ratio, porosity, and permeability.
    """

    def __init__(
        self,
        efficiency_params: ExpulsionEfficiency = None,
        porosity_effect: bool = True,
    ):
        """
        Initialize expulsion model.

        Parameters
        ----------
        efficiency_params : ExpulsionEfficiency, optional
            Expulsion efficiency parameters
        porosity_effect : bool
            Whether to include porosity effect on expulsion
        """
        if efficiency_params is None:
            self.efficiency = ExpulsionEfficiency()
        else:
            self.efficiency = efficiency_params

        self.porosity_effect = porosity_effect

    def calculate_expulsion(
        self,
        generated_oil: float,
        generated_gas: float,
        TR: float,
        porosity: float = 0.10,
        permeability: float = 0.001,
    ) -> Dict[str, float]:
        """
        Calculate expelled hydrocarbons.

        Parameters
        ----------
        generated_oil : float
            Total generated oil (kg/m²)
        generated_gas : float
            Total generated gas (kg/m²)
        TR : float
            Transformation ratio (0-1)
        porosity : float
            Source rock porosity (fraction)
        permeability : float
            Source rock permeability (mD)

        Returns
        -------
        results : dict
            Expulsion results:
            - expelled_oil: Expelled oil (kg/m²)
            - expelled_gas: Expelled gas (kg/m²)
            - retained_oil: Retained oil (kg/m²)
            - retained_gas: Retained gas (kg/m²)
            - expulsion_efficiency: Overall efficiency
        """
        # Base expulsion efficiency from TR
        base_efficiency = self.efficiency.calculate_efficiency(TR)

        # Modify efficiency based on porosity and permeability
        if self.porosity_effect:
            # Lower porosity reduces expulsion
            porosity_factor = min(1.0, porosity / 0.05)  # Normalize to 5%

            # Lower permeability reduces expulsion
            permeability_factor = np.tanh(permeability / 0.01)  # Normalize to 0.01 mD

            # Combined factor
            modifier = (porosity_factor * permeability_factor) ** 0.5
        else:
            modifier = 1.0

        # Effective expulsion efficiency
        eff_oil = base_efficiency * modifier
        eff_gas = base_efficiency * modifier * 1.2  # Gas expelled more easily

        # Clip to valid range
        eff_oil = min(eff_oil, 1.0)
        eff_gas = min(eff_gas, 1.0)

        # Calculate expelled amounts
        expelled_oil = generated_oil * eff_oil
        expelled_gas = generated_gas * eff_gas

        retained_oil = generated_oil - expelled_oil
        retained_gas = generated_gas - expelled_gas

        logger.debug(
            f"Expulsion: Oil {eff_oil:.1%} efficiency -> "
            f"{expelled_oil:.2f}/{generated_oil:.2f} kg/m² expelled"
        )

        return {
            "expelled_oil": expelled_oil,
            "expelled_gas": expelled_gas,
            "retained_oil": retained_oil,
            "retained_gas": retained_gas,
            "expulsion_efficiency_oil": eff_oil,
            "expulsion_efficiency_gas": eff_gas,
            "base_efficiency": base_efficiency,
            "efficiency_modifier": modifier,
        }

    def calculate_cumulative_expulsion(
        self,
        TR_history: np.ndarray,
        generation_history: np.ndarray,
        porosity_history: np.ndarray = None,
    ) -> Dict[str, np.ndarray]:
        """
        Calculate cumulative expulsion through time.

        Parameters
        ----------
        TR_history : ndarray
            Transformation ratio history
        generation_history : ndarray
            Cumulative generation history (kg/m²)
        porosity_history : ndarray, optional
            Porosity history

        Returns
        -------
        results : dict
            Time series of expulsion
        """
        n_steps = len(TR_history)
        expelled_cumulative = np.zeros(n_steps)

        if porosity_history is None:
            porosity_history = np.full(n_steps, 0.10)

        for i in range(n_steps):
            efficiency = self.efficiency.calculate_efficiency(TR_history[i])

            if self.porosity_effect:
                porosity_factor = min(1.0, porosity_history[i] / 0.05)
                modifier = porosity_factor
            else:
                modifier = 1.0

            expelled_cumulative[i] = generation_history[i] * efficiency * modifier

        return {
            "expelled_cumulative": expelled_cumulative,
            "retained_cumulative": generation_history - expelled_cumulative,
        }

    def retention_capacity(self, porosity: float, saturation_threshold: float = 0.8) -> float:
        """
        Calculate retention capacity of source rock.

        Maximum amount of HC that can be retained before expulsion.

        Parameters
        ----------
        porosity : float
            Porosity (fraction)
        saturation_threshold : float
            HC saturation threshold for expulsion

        Returns
        -------
        capacity : float
            Retention capacity (fraction of generated HC)
        """
        # Simplified model: retention increases with porosity
        # But decreases as generation proceeds
        capacity = porosity * saturation_threshold

        return min(capacity, 0.5)  # Max 50% retention


class SaturationBasedExpulsion:
    """
    Advanced saturation-based expulsion model.

    Expulsion occurs when HC saturation exceeds threshold:
    S_hc > S_threshold

    Accounts for:
    - Pore volume and porosity
    - HC density vs water density
    - Capillary pressure threshold
    - Permeability effects
    """

    def __init__(
        self,
        saturation_threshold: float = 0.10,
        residual_saturation: float = 0.05,
        oil_density: float = 850.0,
        gas_density: float = 200.0,
        water_density: float = 1030.0,
    ):
        """
        Initialize saturation-based expulsion model.

        Parameters
        ----------
        saturation_threshold : float
            HC saturation threshold for expulsion start (0-1)
        residual_saturation : float
            Residual HC saturation (0-1)
        oil_density : float
            Oil density (kg/m³)
        gas_density : float
            Gas density at reservoir conditions (kg/m³)
        water_density : float
            Water density (kg/m³)
        """
        self.saturation_threshold = saturation_threshold
        self.residual_saturation = residual_saturation
        self.rho_oil = oil_density
        self.rho_gas = gas_density
        self.rho_water = water_density

        logger.debug(
            f"Initialized saturation expulsion: threshold={saturation_threshold:.1%}"
        )

    def calculate_hc_saturation(
        self,
        oil_mass: float,
        gas_mass: float,
        porosity: float,
        thickness: float,
    ) -> Dict[str, float]:
        """
        Calculate HC saturation in source rock.

        Parameters
        ----------
        oil_mass : float
            Oil mass (kg/m²)
        gas_mass : float
            Gas mass (kg/m²)
        porosity : float
            Porosity (fraction)
        thickness : float
            Layer thickness (m)

        Returns
        -------
        results : dict
            Saturation results:
            - S_oil: Oil saturation
            - S_gas: Gas saturation
            - S_hc: Total HC saturation
            - S_water: Water saturation
            - pore_volume: Pore volume (m³/m²)
        """
        # Pore volume per unit area
        pore_volume = porosity * thickness  # m³/m²

        # HC volumes
        V_oil = oil_mass / self.rho_oil  # m³/m²
        V_gas = gas_mass / self.rho_gas  # m³/m²
        V_hc = V_oil + V_gas

        # Saturations
        if pore_volume > 0:
            S_oil = V_oil / pore_volume
            S_gas = V_gas / pore_volume
            S_hc = V_hc / pore_volume
            S_water = 1.0 - S_hc
        else:
            S_oil = 0.0
            S_gas = 0.0
            S_hc = 0.0
            S_water = 1.0

        # Clip to valid range
        S_oil = np.clip(S_oil, 0.0, 1.0)
        S_gas = np.clip(S_gas, 0.0, 1.0)
        S_hc = np.clip(S_hc, 0.0, 1.0)
        S_water = np.clip(S_water, 0.0, 1.0)

        return {
            "S_oil": S_oil,
            "S_gas": S_gas,
            "S_hc": S_hc,
            "S_water": S_water,
            "pore_volume": pore_volume,
            "V_oil": V_oil,
            "V_gas": V_gas,
        }

    def calculate_expulsion_from_saturation(
        self,
        oil_mass: float,
        gas_mass: float,
        porosity: float,
        thickness: float,
        permeability: float = 0.001,
    ) -> Dict[str, float]:
        """
        Calculate expulsion based on HC saturation.

        Expulsion starts when S_hc > threshold.
        Expulsion efficiency increases with excess saturation.

        Parameters
        ----------
        oil_mass : float
            Generated oil mass (kg/m²)
        gas_mass : float
            Generated gas mass (kg/m²)
        porosity : float
            Porosity (fraction)
        thickness : float
            Layer thickness (m)
        permeability : float
            Permeability (mD)

        Returns
        -------
        results : dict
            Expulsion results
        """
        # Calculate saturations
        sat = self.calculate_hc_saturation(oil_mass, gas_mass, porosity, thickness)
        S_hc = sat["S_hc"]

        # Check if expulsion occurs
        if S_hc <= self.saturation_threshold:
            # No expulsion
            return {
                "expelled_oil": 0.0,
                "expelled_gas": 0.0,
                "retained_oil": oil_mass,
                "retained_gas": gas_mass,
                "S_hc": S_hc,
                "expulsion_efficiency": 0.0,
            }

        # Excess saturation available for expulsion
        S_excess = S_hc - self.saturation_threshold

        # Expulsion efficiency depends on:
        # 1. Excess saturation
        # 2. Permeability
        # 3. Lithology

        # Saturation factor
        sat_factor = S_excess / (1.0 - self.saturation_threshold)

        # Permeability factor
        # Low perm (<0.001 mD) inhibits expulsion
        # High perm (>1 mD) allows efficient expulsion
        perm_factor = np.tanh(permeability / 0.01)  # Normalize to 0.01 mD

        # Combined expulsion efficiency
        efficiency = sat_factor * perm_factor
        efficiency = np.clip(efficiency, 0.0, 0.95)  # Max 95%

        # Gas expels more easily than oil
        eff_oil = efficiency
        eff_gas = min(efficiency * 1.2, 0.98)

        # Expelled amounts
        expelled_oil = oil_mass * eff_oil
        expelled_gas = gas_mass * eff_gas

        # Retained amounts (including residual)
        retained_oil = oil_mass - expelled_oil
        retained_gas = gas_mass - expelled_gas

        logger.debug(
            f"Saturation expulsion: S_hc={S_hc:.1%}, efficiency={efficiency:.1%}, "
            f"oil expelled={expelled_oil:.2f}/{oil_mass:.2f} kg/m²"
        )

        return {
            "expelled_oil": expelled_oil,
            "expelled_gas": expelled_gas,
            "retained_oil": retained_oil,
            "retained_gas": retained_gas,
            "S_hc": S_hc,
            "S_oil": sat["S_oil"],
            "S_gas": sat["S_gas"],
            "expulsion_efficiency_oil": eff_oil,
            "expulsion_efficiency_gas": eff_gas,
            "saturation_factor": sat_factor,
            "permeability_factor": perm_factor,
        }

    def critical_saturation_for_expulsion(
        self, porosity: float, thickness: float, kerogen_type: str = "II"
    ) -> float:
        """
        Estimate critical HC mass for expulsion onset.

        Parameters
        ----------
        porosity : float
            Porosity (fraction)
        thickness : float
            Thickness (m)
        kerogen_type : str
            Kerogen type ('I', 'II', 'III')

        Returns
        -------
        critical_mass : float
            Critical HC mass for expulsion (kg/m²)
        """
        # Pore volume
        pore_volume = porosity * thickness

        # Critical HC volume
        V_critical = pore_volume * self.saturation_threshold

        # Convert to mass (assuming oil for Type II)
        if kerogen_type in ["I", "II"]:
            rho_hc = self.rho_oil
        else:
            rho_hc = self.rho_gas

        critical_mass = V_critical * rho_hc

        return critical_mass

    def expulsion_time_series(
        self,
        oil_history: np.ndarray,
        gas_history: np.ndarray,
        porosity_history: np.ndarray,
        thickness: float,
        permeability: float = 0.001,
    ) -> Dict[str, np.ndarray]:
        """
        Calculate expulsion evolution through time.

        Parameters
        ----------
        oil_history : ndarray
            Cumulative oil generation (kg/m²) [n_steps]
        gas_history : ndarray
            Cumulative gas generation (kg/m²) [n_steps]
        porosity_history : ndarray
            Porosity history [n_steps]
        thickness : float
            Layer thickness (m)
        permeability : float
            Permeability (mD)

        Returns
        -------
        results : dict
            Time series of expulsion
        """
        n_steps = len(oil_history)

        # Initialize arrays
        expelled_oil = np.zeros(n_steps)
        expelled_gas = np.zeros(n_steps)
        retained_oil = np.zeros(n_steps)
        retained_gas = np.zeros(n_steps)
        S_hc_history = np.zeros(n_steps)

        # Calculate for each time step
        for i in range(n_steps):
            result = self.calculate_expulsion_from_saturation(
                oil_history[i], gas_history[i], porosity_history[i], thickness, permeability
            )

            expelled_oil[i] = result["expelled_oil"]
            expelled_gas[i] = result["expelled_gas"]
            retained_oil[i] = result["retained_oil"]
            retained_gas[i] = result["retained_gas"]
            S_hc_history[i] = result["S_hc"]

        return {
            "expelled_oil": expelled_oil,
            "expelled_gas": expelled_gas,
            "retained_oil": retained_oil,
            "retained_gas": retained_gas,
            "S_hc": S_hc_history,
        }
