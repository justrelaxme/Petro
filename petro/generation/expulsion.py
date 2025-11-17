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
