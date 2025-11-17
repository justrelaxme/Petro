"""Tests for basin model."""

import pytest
import numpy as np
from petro.core.lithology import LithologyDatabase
from petro.core.layers import Layer, LayerStack
from petro.core.model import BasinModel1D


class TestBasinModel1D:
    """Test 1D basin model."""

    @pytest.fixture
    def simple_model(self):
        """Create a simple test model."""
        litho_db = LithologyDatabase()

        layers = [
            Layer(
                name="Layer 1",
                age_top=0.0,
                age_bottom=10.0,
                thickness_present=100.0,
                lithology=litho_db.get("sandstone"),
            ),
            Layer(
                name="Layer 2",
                age_top=10.0,
                age_bottom=20.0,
                thickness_present=200.0,
                lithology=litho_db.get("shale"),
            ),
        ]

        layer_stack = LayerStack(layers=layers)

        model = BasinModel1D(
            name="Test Model",
            layer_stack=layer_stack,
            surface_temperature=15.0,
            basal_heat_flow=60.0,
        )

        return model

    def test_model_creation(self, simple_model):
        """Test model creation."""
        assert simple_model.name == "Test Model"
        assert simple_model.surface_temperature == 15.0
        assert simple_model.basal_heat_flow == 60.0

    def test_burial_history_calculation(self, simple_model):
        """Test burial history calculation."""
        burial_history = simple_model.calculate_burial_history()

        assert "time" in burial_history
        assert "depth_top" in burial_history
        assert "depth_bottom" in burial_history

        # Check array shapes
        n_layers = simple_model.layer_stack.num_layers
        n_time = simple_model.num_time_steps

        assert burial_history["depth_top"].shape == (n_layers, n_time)
        assert burial_history["depth_bottom"].shape == (n_layers, n_time)

    def test_temperature_calculation(self, simple_model):
        """Test temperature calculation."""
        simple_model.calculate_burial_history()
        temp_history = simple_model.calculate_temperature_history()

        assert "temp_top" in temp_history
        assert "temp_bottom" in temp_history

        # Temperature should increase with depth
        profile = simple_model.get_present_day_profile()
        temps = profile["temperature"]
        assert temps[-1] > temps[0]

    def test_heat_flow_interpolation(self, simple_model):
        """Test heat flow interpolation."""
        # Set up heat flow history
        simple_model.heat_flow_history = {0.0: 50.0, 10.0: 60.0, 20.0: 70.0}

        # Test interpolation
        hf_5ma = simple_model.get_heat_flow_at_age(5.0)
        assert 50.0 < hf_5ma < 60.0

        hf_15ma = simple_model.get_heat_flow_at_age(15.0)
        assert 60.0 < hf_15ma < 70.0
