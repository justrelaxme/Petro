"""
Simple 1D Basin Modeling Example
=================================

This example demonstrates basic 1D basin modeling workflow:
1. Create geological layer stack
2. Set up basin model with thermal parameters
3. Calculate burial history
4. Calculate temperature history
5. Calculate maturity (vitrinite reflectance)
6. Calculate hydrocarbon generation
7. Visualize results
"""

import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

from petro.core.lithology import LithologyDatabase
from petro.core.layers import Layer, LayerStack
from petro.core.model import BasinModel1D
from petro.maturity.vitrinite import EasyRoModel
from petro.generation.kerogen import KerogenModel, KerogenType
from petro.visualization.burial_plot import BurialHistoryPlot
from petro.visualization.temperature_plot import TemperaturePlot
from petro.visualization.maturity_plot import MaturityPlot


def create_example_model():
    """Create a simple 1D basin model."""
    print("=" * 60)
    print("Creating Example 1D Basin Model")
    print("=" * 60)

    # Get lithology database
    litho_db = LithologyDatabase()

    # Create layer stack (from youngest to oldest)
    layers = [
        Layer(
            name="Recent Sediments",
            age_top=0.0,
            age_bottom=5.0,
            thickness_present=200.0,
            lithology=litho_db.get("shale"),
        ),
        Layer(
            name="Upper Sandstone",
            age_top=5.0,
            age_bottom=25.0,
            thickness_present=400.0,
            lithology=litho_db.get("sandstone"),
        ),
        Layer(
            name="Middle Shale",
            age_top=25.0,
            age_bottom=50.0,
            thickness_present=600.0,
            lithology=litho_db.get("shale"),
        ),
        Layer(
            name="Source Rock",
            age_top=50.0,
            age_bottom=65.0,
            thickness_present=100.0,
            lithology=litho_db.get("source_rock"),
            is_source_rock=True,
        ),
        Layer(
            name="Lower Limestone",
            age_top=65.0,
            age_bottom=100.0,
            thickness_present=800.0,
            lithology=litho_db.get("limestone"),
        ),
        Layer(
            name="Basement",
            age_top=100.0,
            age_bottom=120.0,
            thickness_present=500.0,
            lithology=litho_db.get("basement"),
        ),
    ]

    # Create layer stack
    layer_stack = LayerStack(name="Example Basin", layers=layers)
    print(f"\n{layer_stack}")
    print(f"  Total thickness: {layer_stack.total_thickness:.1f} m")

    # Create basin model
    # Heat flow decreasing through time (typical rift basin)
    heat_flow_history = {
        0.0: 55.0,  # Present-day: 55 mW/m²
        50.0: 60.0,  # 50 Ma: 60 mW/m²
        100.0: 75.0,  # 100 Ma: 75 mW/m² (rifting)
        120.0: 80.0,  # 120 Ma: 80 mW/m² (peak rifting)
    }

    model = BasinModel1D(
        name="Example Rift Basin",
        layer_stack=layer_stack,
        surface_temperature=15.0,
        basal_heat_flow=55.0,
        heat_flow_history=heat_flow_history,
        water_depth=0.0,
        num_time_steps=100,
    )

    print(f"\n{model.summary()}")

    return model


def run_thermal_modeling(model):
    """Run thermal modeling calculations."""
    print("\n" + "=" * 60)
    print("Running Thermal Modeling")
    print("=" * 60)

    # Calculate burial history
    burial_history = model.calculate_burial_history()
    print(f"✓ Burial history calculated ({len(burial_history['time'])} time steps)")

    # Calculate temperature history
    temp_history = model.calculate_temperature_history()
    print(f"✓ Temperature history calculated")

    # Get present-day profile
    profile = model.get_present_day_profile()
    print(f"\nPresent-day results:")
    print(f"  Maximum depth: {profile['depth'][-1]:.1f} m")
    print(f"  Maximum temperature: {profile['temperature'][-1]:.1f} °C")
    print(f"  Geothermal gradient: {(profile['temperature'][-1] - model.surface_temperature) / (profile['depth'][-1] / 1000.0):.1f} °C/km")

    return burial_history, temp_history, profile


def calculate_maturity(model):
    """Calculate vitrinite reflectance maturity."""
    print("\n" + "=" * 60)
    print("Calculating Organic Matter Maturity")
    print("=" * 60)

    # Find source rock layer
    source_layer = None
    source_idx = None
    for i, layer in enumerate(model.layer_stack.layers):
        if layer.is_source_rock:
            source_layer = layer
            source_idx = i
            break

    if source_layer is None:
        print("⚠ No source rock found, skipping maturity calculation")
        return None

    print(f"  Source rock: {source_layer.name}")
    print(f"  Age: {source_layer.age_top:.1f} - {source_layer.age_bottom:.1f} Ma")

    # Get temperature history for source rock
    temp_history = model._temperature_history
    time = temp_history["time"]
    temps = temp_history["temp_bottom"][source_idx]

    # Remove NaN values
    valid_mask = ~np.isnan(temps)
    time_valid = time[valid_mask]
    temps_valid = temps[valid_mask]

    # Calculate time step
    time_step = (time_valid[-1] - time_valid[0]) / (len(time_valid) - 1)  # Ma
    time_step_years = time_step * 1e6  # years

    # Calculate vitrinite reflectance using Easy%Ro
    ro_model = EasyRoModel()
    ro = ro_model.calculate_ro(temps_valid, time_step_years)

    print(f"\n  Results:")
    print(f"    Maximum temperature: {np.max(temps_valid):.1f} °C")
    print(f"    Present temperature: {temps_valid[-1]:.1f} °C")
    print(f"    Calculated Ro: {ro:.2f}%")

    from petro.maturity.vitrinite import calculate_maturity_stage
    stage = calculate_maturity_stage(ro)
    print(f"    Maturity stage: {stage}")

    return {
        "ro": ro,
        "stage": stage,
        "source_layer": source_layer,
        "source_idx": source_idx,
        "temps": temps_valid,
        "time": time_valid,
    }


def calculate_generation(model, maturity_results):
    """Calculate hydrocarbon generation."""
    print("\n" + "=" * 60)
    print("Calculating Hydrocarbon Generation")
    print("=" * 60)

    if maturity_results is None:
        print("⚠ No maturity results, skipping generation calculation")
        return None

    source_layer = maturity_results["source_layer"]

    # Create kerogen model
    kerogen_model = KerogenModel(
        kerogen_type=KerogenType.TYPE_II,
        toc=source_layer.lithology.toc,
        hi=source_layer.lithology.hi,
    )

    # Calculate generation
    time_step_years = (maturity_results["time"][-1] - maturity_results["time"][0]) / (
        len(maturity_results["time"]) - 1
    ) * 1e6

    results = kerogen_model.calculate_generation(
        maturity_results["temps"],
        time_step_years,
        layer_thickness=source_layer.thickness_present,
    )

    print(f"\n  Generation Results:")
    print(f"    Transformation Ratio: {results['transformation_ratio']:.1%}")
    print(f"    HC Potential: {results['hc_potential']:.2f} kg/m²")
    print(f"    Total HC Generated: {results['total_hc']:.2f} kg/m²")
    print(f"    Oil Generated: {results['oil_generated']:.2f} kg/m²")
    print(f"    Gas Generated: {results['gas_generated']:.2f} kg/m²")

    return results


def create_visualizations(model, maturity_results):
    """Create visualization plots."""
    print("\n" + "=" * 60)
    print("Creating Visualizations")
    print("=" * 60)

    # Create output directory
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    # 1. Burial history plot
    print("  Creating burial history plot...")
    burial_plot = BurialHistoryPlot(model)
    fig1 = burial_plot.plot(figsize=(14, 8))
    fig1.savefig(output_dir / "burial_history.png", dpi=300, bbox_inches="tight")
    plt.close(fig1)
    print("    ✓ Saved: output/burial_history.png")

    # 2. Temperature profile
    print("  Creating temperature profile...")
    temp_plot = TemperaturePlot(model)
    fig2 = temp_plot.plot_present_day_profile(figsize=(10, 10))
    fig2.savefig(output_dir / "temperature_profile.png", dpi=300, bbox_inches="tight")
    plt.close(fig2)
    print("    ✓ Saved: output/temperature_profile.png")

    # 3. Temperature evolution
    print("  Creating temperature evolution plot...")
    fig3 = temp_plot.plot_temperature_evolution(figsize=(12, 6))
    fig3.savefig(output_dir / "temperature_evolution.png", dpi=300, bbox_inches="tight")
    plt.close(fig3)
    print("    ✓ Saved: output/temperature_evolution.png")

    # 4. Heat flow history
    print("  Creating heat flow history...")
    fig4 = temp_plot.plot_heat_flow_history(figsize=(10, 6))
    fig4.savefig(output_dir / "heat_flow_history.png", dpi=300, bbox_inches="tight")
    plt.close(fig4)
    print("    ✓ Saved: output/heat_flow_history.png")

    # 5. Maturity evolution (if available)
    if maturity_results:
        print("  Creating maturity evolution plot...")
        fig5 = MaturityPlot.plot_maturity_evolution(
            time=maturity_results["time"],
            ro_history=np.full(len(maturity_results["time"]), maturity_results["ro"]),
            layer_name=maturity_results["source_layer"].name,
            figsize=(12, 5),
        )
        fig5.savefig(output_dir / "maturity_evolution.png", dpi=300, bbox_inches="tight")
        plt.close(fig5)
        print("    ✓ Saved: output/maturity_evolution.png")

    print("\n✓ All visualizations created successfully!")


def main():
    """Main execution function."""
    print("\n" + "=" * 60)
    print("PETRO 1D BASIN MODELING - EXAMPLE")
    print("=" * 60)

    # Create model
    model = create_example_model()

    # Run thermal modeling
    burial_history, temp_history, profile = run_thermal_modeling(model)

    # Calculate maturity
    maturity_results = calculate_maturity(model)

    # Calculate generation
    if maturity_results:
        generation_results = calculate_generation(model, maturity_results)

    # Create visualizations
    create_visualizations(model, maturity_results)

    print("\n" + "=" * 60)
    print("EXAMPLE COMPLETED SUCCESSFULLY!")
    print("=" * 60)
    print("\nCheck the 'output' directory for visualization results.")
    print("\nNext steps:")
    print("  - Modify layer properties in create_example_model()")
    print("  - Adjust heat flow history")
    print("  - Experiment with different kerogen types")
    print("  - Add more layers to the model")


if __name__ == "__main__":
    main()
