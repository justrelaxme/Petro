# Petro Quick Start Guide

Get started with Petro basin modeling in 5 minutes!

## Installation

```bash
# Clone repository
git clone https://github.com/justrelaxme/Petro.git
cd Petro

# Install dependencies
pip install -r requirements.txt

# Install Petro
pip install -e .
```

## Basic 1D Basin Model (Simple API)

```python
from petro.core.lithology import LithologyDatabase
from petro.core.layers import Layer, LayerStack
from petro.workflows import AdvancedBasinModel1D

# Get lithology database
litho_db = LithologyDatabase()

# Create layers (youngest to oldest)
layers = [
    Layer(
        name="Shale Cap",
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

# Create layer stack
layer_stack = LayerStack(name="My Basin", layers=layers)

# Create advanced model (all v0.2.0 features enabled by default)
model = AdvancedBasinModel1D(
    name="My First Basin Model",
    layer_stack=layer_stack,
    surface_temperature=15.0,
    basal_heat_flow=60.0,
    enable_overpressure=True,          # Pore pressure modeling
    enable_secondary_cracking=True,     # Oil→Gas cracking
    enable_saturation_expulsion=True,   # Advanced expulsion
)

# Run complete analysis
results = model.run_full_analysis()

# Access results
print(f"Max depth: {results['present_day_profile']['depth'][-1]:.0f} m")
print(f"Max temperature: {results['present_day_profile']['temperature'][-1]:.1f} °C")

if 'pore_pressure' in results:
    print(f"Max overpressure: {max(results['pore_pressure']['overpressure']):.1f} MPa")

if 'source_rocks' in results and len(results['source_rocks']) > 0:
    sr = results['source_rocks'][0]
    print(f"\nSource Rock Analysis:")
    print(f"  Vitrinite Reflectance: {sr['maturity']['ro']:.2f}%")
    print(f"  Oil Generated: {sr['generation']['oil_generated']:.1f} kg/m²")
    print(f"  Gas Generated: {sr['generation']['gas_generated']:.1f} kg/m²")

    if 'cracking' in sr:
        print(f"  Oil after Cracking: {sr['cracking']['oil_remaining']:.1f} kg/m²")
        print(f"  Gas after Cracking: {sr['cracking']['total_gas']:.1f} kg/m²")

    if 'expulsion' in sr:
        print(f"  Oil Expelled: {sr['expulsion']['expelled_oil']:.1f} kg/m²")
        print(f"  Gas Expelled: {sr['expulsion']['expelled_gas']:.1f} kg/m²")
```

## Run Example

```bash
# Simple example
python examples/simple_1d_model.py

# Advanced example (with all v0.2.0 features)
python examples/advanced_1d_model.py
```

Output files will be in `output/` directory.

## Available Lithologies

```python
from petro.core.lithology import LithologyDatabase

litho_db = LithologyDatabase()

# Available lithologies:
# - "shale"
# - "sandstone"
# - "limestone"
# - "dolomite"
# - "source_rock"
# - "basement"
# - "salt"
# - "coal"

# Get lithology
shale = litho_db.get("shale")
print(f"Shale thermal conductivity: {shale.thermal_conductivity} W/m/K")
```

## Customizing Models

### Custom Heat Flow History

```python
# Variable heat flow (rift basin)
heat_flow_history = {
    0.0: 55.0,      # Present-day
    50.0: 60.0,     # 50 Ma ago
    100.0: 80.0,    # Syn-rift peak
}

model = AdvancedBasinModel1D(
    name="Rift Basin",
    layer_stack=layer_stack,
    heat_flow_history=heat_flow_history,
)
```

### Disable Specific Features

```python
# Disable secondary cracking and saturation expulsion
model = AdvancedBasinModel1D(
    name="Simple Model",
    layer_stack=layer_stack,
    enable_overpressure=True,
    enable_secondary_cracking=False,     # Disabled
    enable_saturation_expulsion=False,   # Disabled
)
```

### Custom Source Rock

```python
from petro.core.lithology import Lithology

# Create custom source rock
custom_source = Lithology(
    name="Rich Source Rock",
    density_grain=2700.0,
    porosity_surface=0.60,
    porosity_depth=0.51,  # 1/km
    thermal_conductivity=2.0,
    toc=5.0,              # 5% Total Organic Carbon
    hi=600.0,             # 600 mg HC/g TOC (oil-prone)
)

layer = Layer(
    name="Custom Source",
    age_top=50.0,
    age_bottom=70.0,
    thickness_present=120.0,
    lithology=custom_source,
    is_source_rock=True,
)
```

## Using Individual Components

You can also use individual components directly:

### Pore Pressure Only

```python
from petro.pressure.pore_pressure import PorePressureModel

pore_model = PorePressureModel()

result = pore_model.calculate_pore_pressure(
    depth=3000.0,           # 3 km depth
    porosity=0.15,
    temperature=100.0,      # 100°C
    burial_rate=100.0,      # Fast burial
    lithology_type="shale",
)

print(f"Pore pressure: {result['pore_pressure']:.1f} MPa")
print(f"Overpressure: {result['overpressure']:.1f} MPa")
```

### Secondary Cracking Only

```python
from petro.generation.cracking import SecondaryCrackingModel
import numpy as np

cracking_model = SecondaryCrackingModel(oil_type="normal")

# High temperature history
temps = np.full(100, 170.0)  # 170°C
time_step = 1e6  # 1 Ma

result = cracking_model.calculate_cracking(
    temperature_history=temps,
    time_step=time_step,
    initial_oil=100.0,  # kg/m²
    initial_gas=10.0,
)

print(f"Cracking ratio: {result['cracking_ratio']:.1%}")
print(f"Oil remaining: {result['oil_remaining']:.1f} kg/m²")
print(f"Gas produced: {result['gas_from_cracking']:.1f} kg/m²")
```

### Saturation-Based Expulsion Only

```python
from petro.generation.expulsion import SaturationBasedExpulsion

expulsion_model = SaturationBasedExpulsion(saturation_threshold=0.10)

result = expulsion_model.calculate_expulsion_from_saturation(
    oil_mass=80.0,          # kg/m²
    gas_mass=20.0,
    porosity=0.15,
    thickness=100.0,        # m
    permeability=0.01,      # mD
)

print(f"HC Saturation: {result['S_hc']:.1%}")
print(f"Oil expelled: {result['expelled_oil']:.1f} kg/m²")
print(f"Gas expelled: {result['expelled_gas']:.1f} kg/m²")
```

## Visualization

```python
from petro.visualization.burial_plot import BurialHistoryPlot
from petro.visualization.temperature_plot import TemperaturePlot
import matplotlib.pyplot as plt

# After running model
results = model.run_full_analysis()

# Burial history
burial_plot = BurialHistoryPlot(model)
fig = burial_plot.plot()
fig.savefig("burial_history.png", dpi=300)

# Temperature profile
temp_plot = TemperaturePlot(model)
fig = temp_plot.plot_present_day_profile()
fig.savefig("temperature_profile.png", dpi=300)

plt.show()
```

## Next Steps

1. **Read Examples:**
   - `examples/simple_1d_model.py` - Basic workflow
   - `examples/advanced_1d_model.py` - All v0.2.0 features

2. **Explore API:**
   - `petro.core` - Core modeling components
   - `petro.pressure` - Pore pressure modeling
   - `petro.generation` - HC generation, cracking, expulsion
   - `petro.thermal` - Heat flow and temperature
   - `petro.maturity` - Organic matter maturity
   - `petro.workflows` - High-level workflows

3. **Read Documentation:**
   - See `docs/` for detailed documentation
   - Check `README.md` for feature overview

## Common Issues

### Import Error

If you get `ModuleNotFoundError`:

```bash
# Make sure dependencies are installed
pip install -r requirements.txt

# Install Petro in development mode
pip install -e .
```

### Missing Lithology

If you get "Lithology not found":

```python
# Check available lithologies
litho_db = LithologyDatabase()
print(litho_db.list_lithologies())
```

## Getting Help

- **Issues:** [GitHub Issues](https://github.com/justrelaxme/Petro/issues)
- **Examples:** Check `examples/` directory
- **Documentation:** See `docs/` directory

Happy modeling! 🎉
