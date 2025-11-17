"""Main 1D basin model integrating all components."""

from typing import Optional, Dict, Any
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger

from petro.core.layers import LayerStack, Layer
from petro.core.units import Units


class BasinModel1D(BaseModel):
    """
    1D Basin model for thermal history reconstruction.

    This is the main class that integrates:
    - Geological layer stack
    - Burial history
    - Thermal modeling
    - Maturity modeling
    - Hydrocarbon generation

    Attributes
    ----------
    name : str
        Model name
    layer_stack : LayerStack
        Stratigraphic column
    surface_temperature : float
        Surface temperature (°C)
    basal_heat_flow : float
        Present-day basal heat flow (mW/m²)
    heat_flow_history : Optional[Dict]
        Heat flow through time
    water_depth : float
        Water depth (m), 0 for continental
    """

    model_config = {"arbitrary_types_allowed": True}

    name: str = Field("1D Basin Model", description="Model name")
    layer_stack: LayerStack = Field(..., description="Layer stack")
    surface_temperature: float = Field(
        15.0, ge=-50.0, le=50.0, description="Surface temperature (°C)"
    )
    basal_heat_flow: float = Field(
        60.0, ge=10.0, le=200.0, description="Basal heat flow (mW/m²)"
    )
    heat_flow_history: Optional[Dict[float, float]] = Field(
        None, description="Heat flow through time {age_ma: heat_flow_mw_m2}"
    )
    water_depth: float = Field(0.0, ge=0.0, description="Water depth (m)")

    # Computational settings
    num_time_steps: int = Field(100, ge=10, description="Number of time steps")
    num_depth_points: int = Field(100, ge=10, description="Number of depth points")

    # Results storage
    _burial_history: Optional[Dict[str, np.ndarray]] = None
    _temperature_history: Optional[Dict[str, np.ndarray]] = None
    _maturity_results: Optional[Dict[str, np.ndarray]] = None

    def model_post_init(self, __context: Any) -> None:
        """Post-initialization setup."""
        if self.heat_flow_history is None:
            # Use constant heat flow if no history provided
            age_min, age_max = self.layer_stack.age_range
            self.heat_flow_history = {
                age_min: self.basal_heat_flow,
                age_max: self.basal_heat_flow,
            }
        logger.info(f"Initialized {self.name}")
        logger.info(f"  Layers: {self.layer_stack.num_layers}")
        logger.info(f"  Total thickness: {self.layer_stack.total_thickness:.1f} m")
        logger.info(f"  Age range: {self.layer_stack.age_range}")

    def get_heat_flow_at_age(self, age_ma: float) -> float:
        """
        Get heat flow at a specific age using linear interpolation.

        Parameters
        ----------
        age_ma : float
            Age in Ma

        Returns
        -------
        heat_flow : float
            Heat flow in mW/m²
        """
        if not self.heat_flow_history:
            return self.basal_heat_flow

        ages = np.array(sorted(self.heat_flow_history.keys()))
        heat_flows = np.array([self.heat_flow_history[age] for age in ages])

        return float(np.interp(age_ma, ages, heat_flows))

    def calculate_burial_history(self) -> Dict[str, np.ndarray]:
        """
        Calculate burial history for all layers.

        Returns
        -------
        results : dict
            Dictionary with burial history arrays:
            - 'time': time array (Ma)
            - 'depths': depth array for each layer (m)
            - 'layer_names': layer names
        """
        logger.info("Calculating burial history...")

        age_min, age_max = self.layer_stack.age_range
        time_array = np.linspace(age_max, age_min, self.num_time_steps)

        # Initialize depth arrays for each layer
        num_layers = self.layer_stack.num_layers
        depth_top = np.zeros((num_layers, self.num_time_steps))
        depth_bottom = np.zeros((num_layers, self.num_time_steps))

        # Calculate burial history for each time step
        for i, time_ma in enumerate(time_array):
            current_depth = 0.0

            for j, layer in enumerate(self.layer_stack.layers):
                if time_ma <= layer.age_top:
                    # Layer not yet deposited
                    depth_top[j, i] = np.nan
                    depth_bottom[j, i] = np.nan
                elif time_ma >= layer.age_bottom:
                    # Layer fully deposited
                    depth_top[j, i] = current_depth
                    depth_bottom[j, i] = current_depth + layer.thickness_present
                    current_depth += layer.thickness_present
                else:
                    # Layer being deposited
                    fraction_deposited = (time_ma - layer.age_top) / layer.duration
                    partial_thickness = layer.thickness_present * fraction_deposited
                    depth_top[j, i] = current_depth
                    depth_bottom[j, i] = current_depth + partial_thickness
                    current_depth += partial_thickness

        self._burial_history = {
            "time": time_array,
            "depth_top": depth_top,
            "depth_bottom": depth_bottom,
            "layer_names": [layer.name for layer in self.layer_stack.layers],
        }

        logger.info("✓ Burial history calculated")
        return self._burial_history

    def calculate_temperature_history(self) -> Dict[str, np.ndarray]:
        """
        Calculate temperature history using steady-state heat conduction.

        T(z) = T_surface + q * Σ(Δz_i / λ_i)

        Returns
        -------
        results : dict
            Temperature history arrays
        """
        logger.info("Calculating temperature history...")

        if self._burial_history is None:
            self.calculate_burial_history()

        time_array = self._burial_history["time"]
        depth_bottom = self._burial_history["depth_bottom"]
        num_layers = len(self.layer_stack.layers)

        temp_top = np.zeros((num_layers, self.num_time_steps))
        temp_bottom = np.zeros((num_layers, self.num_time_steps))

        for i, time_ma in enumerate(time_array):
            heat_flow = self.get_heat_flow_at_age(time_ma) * 1e-3  # Convert to W/m²
            temp_current = self.surface_temperature

            for j, layer in enumerate(self.layer_stack.layers):
                if np.isnan(depth_bottom[j, i]):
                    temp_top[j, i] = np.nan
                    temp_bottom[j, i] = np.nan
                    continue

                # Get layer thickness at this time
                thickness = depth_bottom[j, i] - (
                    depth_bottom[j - 1, i] if j > 0 else 0.0
                )

                if thickness <= 0:
                    temp_top[j, i] = temp_current
                    temp_bottom[j, i] = temp_current
                    continue

                # Calculate porosity and effective thermal conductivity
                depth_km = depth_bottom[j, i] / 1000.0
                porosity = layer.lithology.porosity_at_depth(depth_km)
                thermal_cond = layer.lithology.effective_thermal_conductivity(porosity)

                # Temperature at layer boundaries
                temp_top[j, i] = temp_current
                delta_temp = heat_flow * thickness / thermal_cond
                temp_bottom[j, i] = temp_current + delta_temp
                temp_current = temp_bottom[j, i]

        self._temperature_history = {
            "time": time_array,
            "temp_top": temp_top,
            "temp_bottom": temp_bottom,
            "layer_names": [layer.name for layer in self.layer_stack.layers],
        }

        logger.info("✓ Temperature history calculated")
        return self._temperature_history

    def get_present_day_profile(self) -> Dict[str, np.ndarray]:
        """
        Get present-day depth-temperature profile.

        Returns
        -------
        profile : dict
            Arrays for depth, temperature, lithology
        """
        if self._temperature_history is None:
            self.calculate_temperature_history()

        # Present day is at time index 0 (youngest)
        depths = []
        temperatures = []
        lithology_names = []

        for j, layer in enumerate(self.layer_stack.layers):
            depth_top = self._burial_history["depth_top"][j, -1]
            depth_bottom = self._burial_history["depth_bottom"][j, -1]
            temp_top = self._temperature_history["temp_top"][j, -1]
            temp_bottom = self._temperature_history["temp_bottom"][j, -1]

            if not np.isnan(depth_top):
                depths.extend([depth_top, depth_bottom])
                temperatures.extend([temp_top, temp_bottom])
                lithology_names.extend([layer.lithology.name, layer.lithology.name])

        return {
            "depth": np.array(depths),
            "temperature": np.array(temperatures),
            "lithology": lithology_names,
        }

    def summary(self) -> str:
        """Generate model summary."""
        summary = [
            f"Basin Model: {self.name}",
            f"{'=' * 60}",
            f"Number of layers: {self.layer_stack.num_layers}",
            f"Total thickness: {self.layer_stack.total_thickness:.1f} m",
            f"Age range: {self.layer_stack.age_range[0]:.1f} - {self.layer_stack.age_range[1]:.1f} Ma",
            f"Surface temperature: {self.surface_temperature:.1f} °C",
            f"Basal heat flow: {self.basal_heat_flow:.1f} mW/m²",
            f"Water depth: {self.water_depth:.1f} m",
            "",
            "Layers:",
        ]

        for i, layer in enumerate(self.layer_stack.layers):
            summary.append(
                f"  {i + 1}. {layer.name}: {layer.thickness_present:.1f} m, "
                f"{layer.age_top:.1f}-{layer.age_bottom:.1f} Ma, "
                f"{layer.lithology.name}"
            )

        return "\n".join(summary)

    def __repr__(self) -> str:
        return (
            f"BasinModel1D(name='{self.name}', "
            f"layers={self.layer_stack.num_layers}, "
            f"thickness={self.layer_stack.total_thickness:.1f} m)"
        )
