"""Tests for advanced 1D modeling features."""

import pytest
import numpy as np

from petro.pressure.pore_pressure import (
    PorePressureModel,
    calculate_hydrostatic_pressure,
    calculate_lithostatic_pressure,
)
from petro.generation.cracking import SecondaryCrackingModel
from petro.generation.expulsion import SaturationBasedExpulsion
from petro.thermal.transient import TransientThermalModel, mckenzie_stretching_factor
from petro.burial.compaction import MechanicalCompactionModel
from petro.core.lithology import LithologyDatabase


class TestPorePressure:
    """Test pore pressure modeling."""

    def test_hydrostatic_pressure(self):
        """Test hydrostatic pressure calculation."""
        depth = 1000.0  # m
        P_hydro = calculate_hydrostatic_pressure(depth)

        # Expected: ~10 MPa at 1 km
        assert 9.0 < P_hydro < 11.0

    def test_lithostatic_pressure(self):
        """Test lithostatic pressure calculation."""
        depth = 1000.0  # m
        P_litho = calculate_lithostatic_pressure(depth)

        # Expected: ~23 MPa at 1 km (with density 2400 kg/m³)
        assert 20.0 < P_litho < 26.0

    def test_pore_pressure_model(self):
        """Test pore pressure model."""
        model = PorePressureModel()

        result = model.calculate_pore_pressure(
            depth=3000.0,
            porosity=0.15,
            temperature=100.0,
            burial_rate=100.0,  # Fast burial -> overpressure
            hc_saturation=0.0,
            lithology_type="shale",
        )

        assert "pore_pressure" in result
        assert "overpressure" in result
        assert "effective_stress" in result

        # Overpressure should be positive for fast burial
        assert result["overpressure"] > 0.0

        # Effective stress should be positive
        assert result["effective_stress"] > 0.0

        # Pore pressure should be between hydrostatic and lithostatic
        assert result["hydrostatic"] < result["pore_pressure"] <= result["lithostatic"]


class TestSecondaryCracking:
    """Test secondary cracking."""

    def test_cracking_initialization(self):
        """Test cracking model initialization."""
        model = SecondaryCrackingModel(oil_type="normal")
        assert model.oil_type == "normal"
        assert model.gas_yield == 0.85

    def test_cracking_calculation(self):
        """Test cracking calculation."""
        model = SecondaryCrackingModel()

        # High temperature history -> significant cracking
        temp_history = np.full(100, 170.0)  # 170°C
        time_step = 1e6  # 1 Ma

        initial_oil = 100.0  # kg/m²
        initial_gas = 10.0

        result = model.calculate_cracking(temp_history, time_step, initial_oil, initial_gas)

        assert "cracking_ratio" in result
        assert "oil_remaining" in result
        assert "gas_from_cracking" in result

        # Should have significant cracking at 170°C
        assert result["cracking_ratio"] > 0.3

        # Oil should be reduced
        assert result["oil_remaining"] < initial_oil

        # Gas should increase
        assert result["gas_from_cracking"] > 0.0

    def test_critical_temperature(self):
        """Test critical temperature estimation."""
        model = SecondaryCrackingModel()
        T_crit = model.critical_temperature(1e6)

        # Critical temp should be around 140-160°C for 1 Ma
        assert 130.0 < T_crit < 170.0


class TestSaturationExpulsion:
    """Test saturation-based expulsion."""

    def test_saturation_calculation(self):
        """Test HC saturation calculation."""
        model = SaturationBasedExpulsion()

        oil_mass = 50.0  # kg/m²
        gas_mass = 10.0
        porosity = 0.20
        thickness = 100.0  # m

        sat = model.calculate_hc_saturation(oil_mass, gas_mass, porosity, thickness)

        assert "S_hc" in sat
        assert "S_oil" in sat
        assert "S_gas" in sat
        assert "S_water" in sat

        # Saturations should be valid fractions
        assert 0.0 <= sat["S_hc"] <= 1.0
        assert sat["S_oil"] + sat["S_gas"] + sat["S_water"] == pytest.approx(1.0, abs=0.01)

    def test_expulsion_from_saturation(self):
        """Test expulsion calculation from saturation."""
        model = SaturationBasedExpulsion(saturation_threshold=0.10)

        # Low HC -> no expulsion
        result_low = model.calculate_expulsion_from_saturation(
            oil_mass=5.0, gas_mass=1.0, porosity=0.20, thickness=100.0, permeability=0.01
        )

        assert result_low["expelled_oil"] == 0.0
        assert result_low["expelled_gas"] == 0.0

        # High HC -> expulsion
        result_high = model.calculate_expulsion_from_saturation(
            oil_mass=100.0, gas_mass=20.0, porosity=0.20, thickness=100.0, permeability=1.0
        )

        assert result_high["expelled_oil"] > 0.0
        assert result_high["expelled_gas"] > 0.0
        assert result_high["S_hc"] > 0.10

    def test_critical_saturation(self):
        """Test critical saturation for expulsion."""
        model = SaturationBasedExpulsion(saturation_threshold=0.10)

        critical_mass = model.critical_saturation_for_expulsion(
            porosity=0.15, thickness=100.0, kerogen_type="II"
        )

        assert critical_mass > 0.0


class TestTransientThermal:
    """Test transient thermal modeling."""

    def test_transient_model_initialization(self):
        """Test transient thermal model initialization."""
        model = TransientThermalModel(
            thermal_diffusivity=1e-6, surface_temperature=15.0, depth_max=5000.0
        )

        assert model.thermal_diffusivity == 1e-6
        assert model.surface_temperature == 15.0

    def test_mckenzie_beta(self):
        """Test McKenzie stretching factor."""
        beta = mckenzie_stretching_factor(
            crustal_thickness_initial=35000.0, crustal_thickness_final=25000.0
        )

        # β = 35/25 = 1.4
        assert beta == pytest.approx(1.4, abs=0.01)


class TestMechanicalCompaction:
    """Test mechanical compaction."""

    def test_mechanical_compaction_initialization(self):
        """Test initialization."""
        model = MechanicalCompactionModel()
        assert model.use_overpressure is True

    def test_compressibility_by_lithology(self):
        """Test compressibility varies by lithology."""
        model = MechanicalCompactionModel()
        litho_db = LithologyDatabase()

        # Shale should have high compressibility
        beta_shale = model.get_compressibility(litho_db.get("shale"))
        beta_sand = model.get_compressibility(litho_db.get("sandstone"))
        beta_carb = model.get_compressibility(litho_db.get("limestone"))

        # Shale > Sandstone > Carbonate
        assert beta_shale > beta_sand
        assert beta_sand > beta_carb

    def test_porosity_with_overpressure(self):
        """Test porosity calculation with overpressure."""
        model = MechanicalCompactionModel()
        litho_db = LithologyDatabase()
        shale = litho_db.get("shale")

        depth = 3000.0  # m

        # Normal pressure (hydrostatic)
        phi_normal = model.porosity(depth, shale, pore_pressure=None)

        # Overpressure (higher pore pressure)
        # P_hydro at 3 km ~ 30 MPa
        # Overpressured: 40 MPa
        phi_over = model.porosity(depth, shale, pore_pressure=40e6)

        # Overpressure reduces effective stress -> higher porosity
        assert phi_over > phi_normal

    def test_effective_stress(self):
        """Test effective stress calculation."""
        model = MechanicalCompactionModel()

        depth = 2000.0  # m

        # Normal pressure
        sigma_eff_normal = model.effective_stress(depth, pore_pressure=None)

        # Overpressure
        P_over = 30e6  # 30 MPa (higher than hydrostatic ~20 MPa)
        sigma_eff_over = model.effective_stress(depth, pore_pressure=P_over)

        # Overpressure reduces effective stress
        assert sigma_eff_over < sigma_eff_normal


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
