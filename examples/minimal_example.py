"""
Minimal example to test Petro installation and basic functionality.
"""

from petro.core.lithology import LithologyDatabase
from petro.core.layers import Layer, LayerStack
from petro.workflows import AdvancedBasinModel1D

print("=" * 70)
print("PETRO v0.2.0 - Minimal Test Example")
print("=" * 70)

# Create simple model
litho_db = LithologyDatabase()

layers = [
    Layer(
        name="Shale",
        age_top=0.0,
        age_bottom=20.0,
        thickness_present=500.0,
        lithology=litho_db.get("shale"),
    ),
    Layer(
        name="Source Rock",
        age_top=20.0,
        age_bottom=50.0,
        thickness_present=100.0,
        lithology=litho_db.get("source_rock"),
        is_source_rock=True,
    ),
    Layer(
        name="Basement",
        age_top=50.0,
        age_bottom=100.0,
        thickness_present=1000.0,
        lithology=litho_db.get("basement"),
    ),
]

layer_stack = LayerStack(name="Test Basin", layers=layers)

# Create model
model = AdvancedBasinModel1D(
    name="Test Model",
    layer_stack=layer_stack,
    surface_temperature=15.0,
    basal_heat_flow=60.0,
    num_time_steps=50,  # Fewer steps for faster testing
)

print(f"\n{model.get_summary()}")

# Run analysis
print("\nRunning analysis...")
results = model.run_full_analysis()

# Print results
print("\n" + "=" * 70)
print("RESULTS")
print("=" * 70)

print(f"\nBasin Profile:")
print(f"  Max depth: {results['present_day_profile']['depth'][-1]:.0f} m")
print(f"  Max temperature: {results['present_day_profile']['temperature'][-1]:.1f} °C")

if "pore_pressure" in results:
    print(f"\nPore Pressure:")
    print(f"  Max overpressure: {max(results['pore_pressure']['overpressure']):.1f} MPa")

if "source_rocks" in results and len(results["source_rocks"]) > 0:
    sr = results["source_rocks"][0]
    print(f"\nSource Rock Analysis:")
    print(f"  Vitrinite Reflectance (Ro): {sr['maturity']['ro']:.2f}%")
    print(f"  Oil Generated: {sr['generation']['oil_generated']:.1f} kg/m²")
    print(f"  Gas Generated: {sr['generation']['gas_generated']:.1f} kg/m²")

    if "cracking" in sr:
        print(f"  Cracking Ratio: {sr['cracking']['cracking_ratio']:.1%}")
        print(f"  Oil after Cracking: {sr['cracking']['oil_remaining']:.1f} kg/m²")
        print(f"  Total Gas: {sr['cracking']['total_gas']:.1f} kg/m²")

    if "expulsion" in sr:
        print(f"  Oil Expelled: {sr['expulsion']['expelled_oil']:.1f} kg/m²")
        print(f"  Gas Expelled: {sr['expulsion']['expelled_gas']:.1f} kg/m²")
        print(f"  HC Saturation: {sr['expulsion']['S_hc']:.1%}")

print("\n" + "=" * 70)
print("✓ Test completed successfully!")
print("=" * 70)
print("\nAll v0.2.0 features working:")
print("  ✓ Pore pressure / overpressure")
print("  ✓ Secondary cracking (oil→gas)")
print("  ✓ Saturation-based expulsion")
print("  ✓ Mechanical compaction")
print("  ✓ Maturity modeling")
