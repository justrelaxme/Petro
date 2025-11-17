"""Decompaction and backstripping calculations."""

from typing import List, Tuple
import numpy as np
from loguru import logger

from petro.core.layers import Layer, LayerStack
from petro.burial.compaction import AthyCompaction


class BackstripCalculator:
    """
    Backstripping calculator for decompaction analysis.

    Performs sequential decompaction to reconstruct burial history.
    """

    def __init__(self, layer_stack: LayerStack, water_depth: float = 0.0):
        """
        Initialize backstripping calculator.

        Parameters
        ----------
        layer_stack : LayerStack
            Stratigraphic column
        water_depth : float
            Present-day water depth (m)
        """
        self.layer_stack = layer_stack
        self.water_depth = water_depth
        self.compaction_model = AthyCompaction()

    def decompact_layer(
        self, layer: Layer, burial_depth: float
    ) -> Tuple[float, float]:
        """
        Decompact a single layer.

        Parameters
        ----------
        layer : Layer
            Layer to decompact
        burial_depth : float
            Current burial depth to top of layer (m)

        Returns
        -------
        decompacted_thickness : float
            Original thickness (m)
        average_porosity : float
            Average porosity during burial
        """
        current_thickness = layer.thickness_present

        # Calculate average porosity over the layer
        n_points = 50
        depths = np.linspace(burial_depth, burial_depth + current_thickness, n_points)
        porosities = self.compaction_model.porosity(depths, layer.lithology)
        avg_porosity = np.mean(porosities)

        # Decompacted thickness using porosity difference
        surface_porosity = layer.lithology.porosity_surface
        decompacted_thickness = current_thickness * (1 - avg_porosity) / (
            1 - surface_porosity
        )

        return decompacted_thickness, avg_porosity

    def calculate_burial_curve(self, layer_name: str) -> Tuple[np.ndarray, np.ndarray]:
        """
        Calculate burial curve for a specific layer.

        Parameters
        ----------
        layer_name : str
            Name of the layer

        Returns
        -------
        time : ndarray
            Time array (Ma)
        depth : ndarray
            Burial depth array (m)
        """
        target_layer = self.layer_stack.get_layer_by_name(layer_name)
        if target_layer is None:
            raise ValueError(f"Layer '{layer_name}' not found")

        # Get layers above target (younger)
        layers_above = [
            layer
            for layer in self.layer_stack.layers
            if layer.age_top < target_layer.age_top
        ]

        # Time points: deposition and present
        times = [target_layer.age_bottom, 0.0]
        depths = [0.0, 0.0]

        # Calculate present-day burial depth
        present_depth = sum(layer.thickness_present for layer in layers_above)
        depths[1] = present_depth

        # Add intermediate time points for each overlying layer
        for layer in reversed(layers_above):
            times.append(layer.age_top)
            # Calculate depth at this time
            layers_at_time = [
                lay for lay in layers_above if lay.age_top <= layer.age_top
            ]
            depth_at_time = sum(lay.thickness_present for lay in layers_at_time)
            depths.append(depth_at_time)

        # Sort by time
        sorted_indices = np.argsort(times)
        times = np.array(times)[sorted_indices]
        depths = np.array(depths)[sorted_indices]

        return times, depths

    def full_backstrip(self) -> dict:
        """
        Perform full backstripping analysis for all layers.

        Returns
        -------
        results : dict
            Backstripping results including:
            - decompacted_thicknesses: dict of layer -> decompacted thickness
            - subsidence_history: burial history accounting for compaction
        """
        logger.info("Performing backstripping analysis...")

        results = {
            "decompacted_thicknesses": {},
            "original_thicknesses": {},
            "compaction_ratios": {},
        }

        cumulative_depth = 0.0

        for layer in self.layer_stack.layers:
            decompacted, avg_porosity = self.decompact_layer(layer, cumulative_depth)

            results["decompacted_thicknesses"][layer.name] = decompacted
            results["original_thicknesses"][layer.name] = layer.thickness_present
            results["compaction_ratios"][layer.name] = (
                decompacted / layer.thickness_present
            )

            logger.debug(
                f"  {layer.name}: {layer.thickness_present:.1f} m -> "
                f"{decompacted:.1f} m (ratio: {decompacted/layer.thickness_present:.2f})"
            )

            cumulative_depth += layer.thickness_present

        logger.info("✓ Backstripping analysis complete")
        return results

    def tectonic_subsidence(self) -> Tuple[np.ndarray, np.ndarray]:
        """
        Calculate tectonic subsidence curve.

        This removes the effect of sediment loading to reveal
        tectonic subsidence.

        Returns
        -------
        time : ndarray
            Time array (Ma)
        subsidence : ndarray
            Tectonic subsidence (m)
        """
        # Simplified tectonic subsidence calculation
        # Full implementation would include isostatic corrections

        age_min, age_max = self.layer_stack.age_range
        time = np.linspace(age_max, age_min, 100)
        subsidence = np.zeros_like(time)

        # This is a placeholder - full implementation would be more complex
        logger.warning("Tectonic subsidence calculation is simplified")

        return time, subsidence
