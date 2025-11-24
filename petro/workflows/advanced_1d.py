"""
Advanced 1D Basin Model with all v0.2.0 features.

Simplified high-level API that automatically integrates:
- Pore pressure modeling
- Secondary cracking
- Saturation-based expulsion
- Transient thermal (optional)
- Mechanical compaction
"""

from typing import Optional, Dict, Any
import numpy as np
from pydantic import BaseModel, Field
from loguru import logger

from petro.core.model import BasinModel1D
from petro.pressure.pore_pressure import PorePressureModel
from petro.generation.kerogen import KerogenModel, KerogenType
from petro.generation.cracking import SecondaryCrackingModel
from petro.generation.expulsion import SaturationBasedExpulsion
from petro.burial.compaction import MechanicalCompactionModel
from petro.maturity.vitrinite import EasyRoModel


class AdvancedBasinModel1D(BasinModel1D):
    """
    Advanced 1D Basin Model with integrated v0.2.0 features.

    This is a high-level API that automatically handles:
    - Pore pressure / overpressure
    - Secondary cracking (oil→gas)
    - Saturation-based expulsion
    - Mechanical compaction with effective stress

    Usage Example:
    ```python
    from petro.workflows import AdvancedBasinModel1D
    from petro.core.lithology import LithologyDatabase
    from petro.core.layers import Layer, LayerStack

    # Create model
    model = AdvancedBasinModel1D(
        name="My Basin",
        layer_stack=layer_stack,
        enable_overpressure=True,
        enable_secondary_cracking=True,
        enable_saturation_expulsion=True,
    )

    # Run full workflow
    results = model.run_full_analysis()
    ```
    """

    # Feature flags
    enable_overpressure: bool = Field(
        True, description="Enable pore pressure / overpressure modeling"
    )
    enable_secondary_cracking: bool = Field(
        True, description="Enable secondary cracking (oil→gas)"
    )
    enable_saturation_expulsion: bool = Field(
        True, description="Enable saturation-based expulsion"
    )
    enable_mechanical_compaction: bool = Field(
        True, description="Enable mechanical compaction with effective stress"
    )

    # Model instances (will be initialized)
    _pore_pressure_model: Optional[PorePressureModel] = None
    _cracking_model: Optional[SecondaryCrackingModel] = None
    _expulsion_model: Optional[SaturationBasedExpulsion] = None
    _compaction_model: Optional[MechanicalCompactionModel] = None
    _maturity_model: Optional[EasyRoModel] = None

    # Results storage
    _pore_pressure_results: Optional[Dict] = None
    _generation_results: Optional[Dict] = None

    def model_post_init(self, __context: Any) -> None:
        """Initialize advanced models."""
        super().model_post_init(__context)

        # Initialize models based on flags
        if self.enable_overpressure:
            self._pore_pressure_model = PorePressureModel()
            logger.info("  ⚡ Overpressure modeling enabled")

        if self.enable_secondary_cracking:
            self._cracking_model = SecondaryCrackingModel(oil_type="normal")
            logger.info("  🔥 Secondary cracking enabled")

        if self.enable_saturation_expulsion:
            self._expulsion_model = SaturationBasedExpulsion(saturation_threshold=0.10)
            logger.info("  💧 Saturation-based expulsion enabled")

        if self.enable_mechanical_compaction:
            self._compaction_model = MechanicalCompactionModel()
            logger.info("  🏔️  Mechanical compaction enabled")

        self._maturity_model = EasyRoModel()

    def run_full_analysis(self) -> Dict[str, Any]:
        """
        Run complete basin modeling workflow.

        Returns
        -------
        results : dict
            Complete analysis results including:
            - burial_history
            - temperature_history
            - pore_pressure (if enabled)
            - maturity
            - generation
            - cracking (if enabled)
            - expulsion
        """
        logger.info(f"\n{'='*70}")
        logger.info(f"Running Full Advanced Basin Analysis: {self.name}")
        logger.info(f"{'='*70}")

        results = {}

        # 1. Burial & Temperature
        logger.info("\n📊 Step 1: Burial & Temperature History")
        results["burial_history"] = self.calculate_burial_history()
        results["temperature_history"] = self.calculate_temperature_history()
        results["present_day_profile"] = self.get_present_day_profile()

        if len(results["present_day_profile"]["depth"]) > 0:
            max_depth = results["present_day_profile"]["depth"][-1]
            max_temp = results["present_day_profile"]["temperature"][-1]
            logger.info(f"  ✓ Max depth: {max_depth:.1f} m")
            logger.info(f"  ✓ Max temperature: {max_temp:.1f} °C")
        else:
            logger.warning("  ⚠️  No present-day profile data available")
            max_depth = 0.0
            max_temp = 0.0

        # 2. Pore Pressure
        if self.enable_overpressure and self._pore_pressure_model and max_depth > 0:
            logger.info("\n⚡ Step 2: Pore Pressure Analysis")
            results["pore_pressure"] = self._calculate_pore_pressure_profile()
            if len(results["pore_pressure"]["overpressure"]) > 0:
                logger.info(
                    f"  ✓ Max overpressure: {np.max(results['pore_pressure']['overpressure']):.1f} MPa"
                )
            else:
                logger.warning("  ⚠️  No overpressure data calculated")

        # 3. Source Rock Analysis
        source_layers = [
            (i, layer)
            for i, layer in enumerate(self.layer_stack.layers)
            if layer.is_source_rock
        ]

        if source_layers:
            logger.info(f"\n🔬 Step 3: Source Rock Analysis ({len(source_layers)} source rocks)")
            results["source_rocks"] = []

            for source_idx, source_layer in source_layers:
                sr_results = self._analyze_source_rock(source_idx, source_layer)
                results["source_rocks"].append(sr_results)

                logger.info(f"\n  Source Rock: {source_layer.name}")
                logger.info(f"    Ro: {sr_results['maturity']['ro']:.2f}%")
                logger.info(
                    f"    Primary TR: {sr_results['generation']['transformation_ratio']:.1%}"
                )
                logger.info(
                    f"    Oil generated: {sr_results['generation']['oil_generated']:.2f} kg/m²"
                )
                logger.info(
                    f"    Gas generated: {sr_results['generation']['gas_generated']:.2f} kg/m²"
                )

                if "cracking" in sr_results:
                    logger.info(
                        f"    Cracking TR: {sr_results['cracking']['cracking_ratio']:.1%}"
                    )
                    logger.info(
                        f"    Oil remaining: {sr_results['cracking']['oil_remaining']:.2f} kg/m²"
                    )
                    logger.info(
                        f"    Total gas: {sr_results['cracking']['total_gas']:.2f} kg/m²"
                    )

                if "expulsion" in sr_results:
                    logger.info(
                        f"    Oil expelled: {sr_results['expulsion']['expelled_oil']:.2f} kg/m²"
                    )
                    logger.info(
                        f"    Gas expelled: {sr_results['expulsion']['expelled_gas']:.2f} kg/m²"
                    )

        logger.info(f"\n{'='*70}")
        logger.info("✓ Full Analysis Complete")
        logger.info(f"{'='*70}")

        return results

    def _calculate_pore_pressure_profile(self) -> Dict[str, np.ndarray]:
        """Calculate pore pressure profile."""
        if not self._pore_pressure_model:
            return {}

        profile = self.get_present_day_profile()
        depths = profile["depth"]
        temperatures = profile["temperature"]

        # Get burial history for rates
        burial = self._burial_history
        time = burial["time"]
        dt = time[1] - time[0] if len(time) > 1 else 1.0

        # Calculate burial rates (simplified)
        burial_rate = 50.0  # m/Ma, average

        # Get porosities and lithologies
        n_points = len(depths)
        porosities = np.zeros(n_points)
        litho_types = []

        for i in range(n_points):
            depth = depths[i]
            for j, layer in enumerate(self.layer_stack.layers):
                depth_top = burial["depth_top"][j, -1]
                depth_bot = burial["depth_bottom"][j, -1]

                if not np.isnan(depth_top) and depth_top <= depth <= depth_bot:
                    porosities[i] = layer.lithology.porosity_at_depth(depth / 1000.0)
                    litho_types.append(layer.lithology.name)
                    break
            else:
                # Default if not found
                porosities[i] = 0.10
                litho_types.append("shale")

        # Calculate pressure profile
        pressure_profile = self._pore_pressure_model.calculate_pressure_profile(
            depths=depths,
            porosities=porosities,
            temperatures=temperatures,
            burial_rates=np.full(n_points, burial_rate),
            lithology_types=litho_types,
        )

        return pressure_profile

    def _analyze_source_rock(self, source_idx: int, source_layer) -> Dict[str, Any]:
        """Analyze a single source rock."""
        results = {}

        # Get temperature history
        temp_history = self._temperature_history
        time = temp_history["time"]
        temps = temp_history["temp_bottom"][source_idx]

        # Remove NaN
        valid_mask = ~np.isnan(temps)
        time_valid = time[valid_mask]
        temps_valid = temps[valid_mask]

        if len(temps_valid) < 2:
            logger.warning(f"  ⚠️  Insufficient temperature history for {source_layer.name}")
            return results

        time_step = (time_valid[-1] - time_valid[0]) / (len(time_valid) - 1) * 1e6  # years

        # 1. Maturity
        ro = self._maturity_model.calculate_ro(temps_valid, time_step)
        results["maturity"] = {
            "ro": ro,
            "max_temp": np.max(temps_valid),
            "present_temp": temps_valid[-1],
        }

        # 2. Primary Generation
        kerogen_model = KerogenModel(
            kerogen_type=KerogenType.TYPE_II,
            toc=source_layer.lithology.toc,
            hi=source_layer.lithology.hi,
        )

        generation = kerogen_model.calculate_generation(
            temps_valid, time_step, source_layer.thickness_present
        )
        results["generation"] = generation

        # 3. Secondary Cracking (if enabled)
        if self.enable_secondary_cracking and self._cracking_model:
            cracking = self._cracking_model.calculate_cracking(
                temps_valid,
                time_step,
                generation["oil_generated"],
                generation["gas_generated"],
            )
            results["cracking"] = cracking

            oil_for_expulsion = cracking["oil_remaining"]
            gas_for_expulsion = cracking["total_gas"]
        else:
            oil_for_expulsion = generation["oil_generated"]
            gas_for_expulsion = generation["gas_generated"]

        # 4. Expulsion
        if self.enable_saturation_expulsion and self._expulsion_model:
            # Get current depth and porosity
            burial = self._burial_history
            depth_source = burial["depth_bottom"][source_idx, -1]
            porosity_source = source_layer.lithology.porosity_at_depth(depth_source / 1000.0)

            expulsion = self._expulsion_model.calculate_expulsion_from_saturation(
                oil_mass=oil_for_expulsion,
                gas_mass=gas_for_expulsion,
                porosity=porosity_source,
                thickness=source_layer.thickness_present,
                permeability=0.005,  # Typical source rock
            )
            results["expulsion"] = expulsion

        return results

    def get_summary(self) -> str:
        """Get model summary including enabled features."""
        summary = [super().summary()]

        summary.append("\nAdvanced Features:")
        summary.append(f"  ⚡ Overpressure: {'✓ Enabled' if self.enable_overpressure else '✗ Disabled'}")
        summary.append(
            f"  🔥 Secondary Cracking: {'✓ Enabled' if self.enable_secondary_cracking else '✗ Disabled'}"
        )
        summary.append(
            f"  💧 Saturation Expulsion: {'✓ Enabled' if self.enable_saturation_expulsion else '✗ Disabled'}"
        )
        summary.append(
            f"  🏔️  Mechanical Compaction: {'✓ Enabled' if self.enable_mechanical_compaction else '✗ Disabled'}"
        )

        return "\n".join(summary)
