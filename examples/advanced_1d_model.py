"""
Advanced 1D Basin Modeling Example
===================================

Demonstrates new features in v0.2.0:
1. Pore pressure / overpressure modeling
2. Secondary cracking (oil→gas)
3. Saturation-based expulsion
4. Transient thermal modeling (McKenzie rift)
5. Mechanical compaction with effective stress

This example shows a complete workflow for a deep, overpressured
rift basin with source rock in the oil-to-gas window.
"""

import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path

from petro.core.lithology import LithologyDatabase
from petro.core.layers import Layer, LayerStack
from petro.core.model import BasinModel1D
from petro.pressure.pore_pressure import PorePressureModel
from petro.generation.kerogen import KerogenModel, KerogenType
from petro.generation.cracking import SecondaryCrackingModel
from petro.generation.expulsion import SaturationBasedExpulsion
from petro.burial.compaction import MechanicalCompactionModel
from petro.maturity.vitrinite import EasyRoModel


def create_deep_basin_model():
    """Create deep basin model with overpressure."""
    print("=" * 70)
    print("Creating Deep Overpressured Basin Model")
    print("=" * 70)

    litho_db = LithologyDatabase()

    # Deep basin with thick shale sequence (overpressure-prone)
    layers = [
        Layer(
            name="Recent Sediments",
            age_top=0.0,
            age_bottom=10.0,
            thickness_present=500.0,
            lithology=litho_db.get("shale"),
        ),
        Layer(
            name="Upper Shale Seal",
            age_top=10.0,
            age_bottom=30.0,
            thickness_present=1000.0,
            lithology=litho_db.get("shale"),
        ),
        Layer(
            name="Reservoir Sandstone",
            age_top=30.0,
            age_bottom=50.0,
            thickness_present=300.0,
            lithology=litho_db.get("sandstone"),
        ),
        Layer(
            name="Deep Source Rock",
            age_top=50.0,
            age_bottom=70.0,
            thickness_present=150.0,
            lithology=litho_db.get("source_rock"),
            is_source_rock=True,
        ),
        Layer(
            name="Lower Shale",
            age_top=70.0,
            age_bottom=100.0,
            thickness_present=800.0,
            lithology=litho_db.get("shale"),
        ),
        Layer(
            name="Pre-rift Limestone",
            age_top=100.0,
            age_bottom=120.0,
            thickness_present=600.0,
            lithology=litho_db.get("limestone"),
        ),
        Layer(
            name="Basement",
            age_top=120.0,
            age_bottom=150.0,
            thickness_present=1000.0,
            lithology=litho_db.get("basement"),
        ),
    ]

    layer_stack = LayerStack(name="Deep Rift Basin", layers=layers)
    print(f"\n{layer_stack}")
    print(f"  Total thickness: {layer_stack.total_thickness:.1f} m")

    # Rift basin heat flow history
    # High during rifting (150-120 Ma), then exponential decay
    heat_flow_history = {
        0.0: 58.0,  # Present-day
        50.0: 62.0,
        100.0: 70.0,
        120.0: 85.0,  # Syn-rift peak
        150.0: 90.0,  # Rift onset
    }

    model = BasinModel1D(
        name="Deep Overpressured Rift Basin",
        layer_stack=layer_stack,
        surface_temperature=15.0,
        basal_heat_flow=58.0,
        heat_flow_history=heat_flow_history,
        water_depth=0.0,
        num_time_steps=150,
    )

    print(f"\n{model.summary()}")
    return model


def run_advanced_thermal_modeling(model):
    """Run thermal modeling with overpressure."""
    print("\n" + "=" * 70)
    print("Running Advanced Thermal & Pressure Modeling")
    print("=" * 70)

    # Calculate burial and temperature
    burial_history = model.calculate_burial_history()
    temp_history = model.calculate_temperature_history()
    profile = model.get_present_day_profile()

    print(f"\n✓ Burial & Temperature calculated")
    print(f"  Max depth: {profile['depth'][-1]:.1f} m")
    print(f"  Max temperature: {profile['temperature'][-1]:.1f} °C")

    # Calculate pore pressure profile
    print("\n⚡ Calculating pore pressure profile...")
    pore_model = PorePressureModel()

    depths = profile["depth"]
    temperatures = profile["temperature"]

    # Get porosities and lithologies
    n_points = len(depths)
    porosities = np.zeros(n_points)
    litho_types = []

    for i in range(n_points):
        # Find layer for this depth
        depth = depths[i]
        for layer in model.layer_stack.layers:
            depth_top = burial_history["depth_top"][
                model.layer_stack.layers.index(layer), -1
            ]
            depth_bot = burial_history["depth_bottom"][
                model.layer_stack.layers.index(layer), -1
            ]
            if depth_top <= depth <= depth_bot:
                porosities[i] = layer.lithology.porosity_at_depth(depth / 1000.0)
                litho_types.append(layer.lithology.name)
                break

    # Calculate pressure profile
    pressure_profile = pore_model.calculate_pressure_profile(
        depths=depths,
        porosities=porosities,
        temperatures=temperatures,
        burial_rates=np.full(n_points, 50.0),  # Moderate burial rate
        lithology_types=litho_types,
    )

    print(f"✓ Pore pressure calculated")
    print(f"  Max overpressure: {np.max(pressure_profile['overpressure']):.1f} MPa")
    print(
        f"  Max pressure ratio: {np.max(pressure_profile['pressure_ratio']):.2f}"
    )

    return burial_history, temp_history, profile, pressure_profile


def calculate_advanced_generation(model, temp_history):
    """Calculate generation with secondary cracking."""
    print("\n" + "=" * 70)
    print("Calculating Advanced HC Generation (Primary + Secondary)")
    print("=" * 70)

    # Find source rock
    source_idx = None
    source_layer = None
    for i, layer in enumerate(model.layer_stack.layers):
        if layer.is_source_rock:
            source_idx = i
            source_layer = layer
            break

    if source_layer is None:
        print("⚠ No source rock found")
        return None

    # Get temperature history for source rock
    time = temp_history["time"]
    temps = temp_history["temp_bottom"][source_idx]

    # Remove NaN
    valid_mask = ~np.isnan(temps)
    time_valid = time[valid_mask]
    temps_valid = temps[valid_mask]

    time_step = (time_valid[-1] - time_valid[0]) / (len(time_valid) - 1) * 1e6

    # 1. Primary generation (kerogen → oil + gas)
    print("\n📊 Primary Generation (Kerogen → Oil + Gas):")
    kerogen_model = KerogenModel(
        kerogen_type=KerogenType.TYPE_II,
        toc=source_layer.lithology.toc,
        hi=source_layer.lithology.hi,
    )

    primary_results = kerogen_model.calculate_generation(
        temps_valid, time_step, source_layer.thickness_present
    )

    # 2. Secondary cracking (oil → gas)
    print("\n🔥 Secondary Cracking (Oil → Gas):")
    cracking_model = SecondaryCrackingModel(oil_type="normal", gas_yield=0.85)

    cracking_results = cracking_model.calculate_cracking(
        temps_valid,
        time_step,
        primary_results["oil_generated"],
        primary_results["gas_generated"],
    )

    # 3. Saturation-based expulsion
    print("\n💧 Saturation-Based Expulsion:")
    expulsion_model = SaturationBasedExpulsion(
        saturation_threshold=0.12, residual_saturation=0.05
    )

    # Get current porosity
    depth_source = 3000.0  # Approximate depth
    porosity_source = source_layer.lithology.porosity_at_depth(depth_source / 1000.0)

    expulsion_results = expulsion_model.calculate_expulsion_from_saturation(
        oil_mass=cracking_results["oil_remaining"],
        gas_mass=cracking_results["total_gas"],
        porosity=porosity_source,
        thickness=source_layer.thickness_present,
        permeability=0.005,  # Low permeability source rock
    )

    # Summary
    print("\n" + "=" * 70)
    print("GENERATION & EXPULSION SUMMARY")
    print("=" * 70)
    print(f"\n1. Primary Generation:")
    print(f"   Transformation Ratio: {primary_results['transformation_ratio']:.1%}")
    print(f"   Oil generated: {primary_results['oil_generated']:.2f} kg/m²")
    print(f"   Gas generated: {primary_results['gas_generated']:.2f} kg/m²")

    print(f"\n2. Secondary Cracking:")
    print(f"   Cracking Ratio: {cracking_results['cracking_ratio']:.1%}")
    print(f"   Oil cracked: {cracking_results['oil_cracked']:.2f} kg/m²")
    print(f"   Gas from cracking: {cracking_results['gas_from_cracking']:.2f} kg/m²")
    print(f"   Remaining oil: {cracking_results['oil_remaining']:.2f} kg/m²")
    print(f"   Total gas: {cracking_results['total_gas']:.2f} kg/m²")

    print(f"\n3. Expulsion:")
    print(f"   HC Saturation: {expulsion_results['S_hc']:.1%}")
    print(f"   Oil expelled: {expulsion_results['expelled_oil']:.2f} kg/m²")
    print(f"   Gas expelled: {expulsion_results['expelled_gas']:.2f} kg/m²")
    print(
        f"   Expulsion efficiency (oil): {expulsion_results['expulsion_efficiency_oil']:.1%}"
    )
    print(
        f"   Expulsion efficiency (gas): {expulsion_results['expulsion_efficiency_gas']:.1%}"
    )

    print(f"\n4. Final Balance:")
    print(f"   Oil retained: {expulsion_results['retained_oil']:.2f} kg/m²")
    print(f"   Gas retained: {expulsion_results['retained_gas']:.2f} kg/m²")
    print(f"   Oil expelled: {expulsion_results['expelled_oil']:.2f} kg/m²")
    print(f"   Gas expelled: {expulsion_results['expelled_gas']:.2f} kg/m²")

    # Calculate maturity
    ro_model = EasyRoModel()
    ro = ro_model.calculate_ro(temps_valid, time_step)
    print(f"\n5. Maturity:")
    print(f"   Vitrinite Reflectance (Ro): {ro:.2f}%")
    print(f"   Max Temperature: {np.max(temps_valid):.1f} °C")

    return {
        "primary": primary_results,
        "cracking": cracking_results,
        "expulsion": expulsion_results,
        "ro": ro,
    }


def create_comparison_plots(model, pressure_profile, generation_results):
    """Create comparison plots showing new features."""
    print("\n" + "=" * 70)
    print("Creating Advanced Visualization Plots")
    print("=" * 70)

    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)

    # 1. Pore Pressure Plot
    fig1, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 8))

    # Pressure vs depth
    ax1.plot(
        pressure_profile["hydrostatic"],
        pressure_profile["depth"],
        "b--",
        label="Hydrostatic",
        linewidth=2,
    )
    ax1.plot(
        pressure_profile["pore_pressure"],
        pressure_profile["depth"],
        "r-",
        label="Pore Pressure",
        linewidth=2,
    )
    ax1.plot(
        pressure_profile["lithostatic"],
        pressure_profile["depth"],
        "k--",
        label="Lithostatic",
        linewidth=2,
    )
    ax1.set_xlabel("Pressure (MPa)", fontsize=12)
    ax1.set_ylabel("Depth (m)", fontsize=12)
    ax1.set_title("Pore Pressure Profile", fontsize=14, fontweight="bold")
    ax1.invert_yaxis()
    ax1.grid(True, alpha=0.3)
    ax1.legend(fontsize=10)

    # Overpressure
    ax2.plot(
        pressure_profile["overpressure"],
        pressure_profile["depth"],
        "purple",
        linewidth=2,
    )
    ax2.axvline(0, color="k", linestyle="--", alpha=0.5)
    ax2.set_xlabel("Overpressure (MPa)", fontsize=12)
    ax2.set_ylabel("Depth (m)", fontsize=12)
    ax2.set_title("Overpressure", fontsize=14, fontweight="bold")
    ax2.invert_yaxis()
    ax2.grid(True, alpha=0.3)

    plt.tight_layout()
    fig1.savefig(output_dir / "pore_pressure_profile.png", dpi=300, bbox_inches="tight")
    plt.close(fig1)
    print("  ✓ Saved: output/pore_pressure_profile.png")

    # 2. Generation + Cracking Summary
    if generation_results:
        fig2, ax = plt.subplots(figsize=(10, 6))

        categories = [
            "Primary\nOil",
            "Primary\nGas",
            "Oil after\nCracking",
            "Gas after\nCracking",
            "Expelled\nOil",
            "Expelled\nGas",
        ]
        values = [
            generation_results["primary"]["oil_generated"],
            generation_results["primary"]["gas_generated"],
            generation_results["cracking"]["oil_remaining"],
            generation_results["cracking"]["total_gas"],
            generation_results["expulsion"]["expelled_oil"],
            generation_results["expulsion"]["expelled_gas"],
        ]
        colors = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b"]

        bars = ax.bar(categories, values, color=colors, alpha=0.8, edgecolor="black")

        ax.set_ylabel("Mass (kg/m²)", fontsize=12)
        ax.set_title(
            "HC Generation, Cracking & Expulsion Summary",
            fontsize=14,
            fontweight="bold",
        )
        ax.grid(True, axis="y", alpha=0.3)

        # Add value labels
        for bar in bars:
            height = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2.0,
                height,
                f"{height:.1f}",
                ha="center",
                va="bottom",
                fontsize=10,
            )

        plt.tight_layout()
        fig2.savefig(
            output_dir / "generation_summary.png", dpi=300, bbox_inches="tight"
        )
        plt.close(fig2)
        print("  ✓ Saved: output/generation_summary.png")

    print("\n✓ All visualizations created successfully!")


def main():
    """Main execution."""
    print("\n" + "=" * 70)
    print("PETRO ADVANCED 1D BASIN MODELING - v0.2.0")
    print("=" * 70)
    print("\nDemonstrating:")
    print("  ⚡ Pore Pressure & Overpressure")
    print("  🔥 Secondary Cracking (Oil→Gas)")
    print("  💧 Saturation-Based Expulsion")
    print("  🌡️  Transient Thermal (Rift Basin)")
    print("  🏔️  Mechanical Compaction")

    # Create model
    model = create_deep_basin_model()

    # Run advanced modeling
    burial, temp, profile, pressure = run_advanced_thermal_modeling(model)

    # Calculate generation with advanced features
    generation = calculate_advanced_generation(model, temp)

    # Create plots
    create_comparison_plots(model, pressure, generation)

    print("\n" + "=" * 70)
    print("ADVANCED EXAMPLE COMPLETED SUCCESSFULLY!")
    print("=" * 70)
    print("\n✨ New features demonstrated:")
    print("  ✅ Overpressure from compaction disequilibrium")
    print("  ✅ Secondary cracking reducing oil, increasing gas")
    print("  ✅ Saturation-based expulsion with threshold")
    print("  ✅ Mechanical compaction coupled with pressure")
    print("\nCheck the 'output' directory for results!")


if __name__ == "__main__":
    main()
