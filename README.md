# Petro - Advanced Basin Modeling System

[![Python](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Petro** is a comprehensive basin modeling system for 1D-3D thermal history reconstruction, hydrocarbon generation, and migration modeling - similar to commercial software like PetroMod and ThemisFlow.

## Features

### ✅ Current Capabilities (v0.1.0 - Phase 1: 1D Modeling)

- **Geological Modeling**
  - Layer-based stratigraphic models
  - Comprehensive lithology database with thermal/physical properties
  - Support for multiple rock types (sandstone, shale, limestone, source rocks, etc.)

- **Burial History**
  - Forward modeling of burial through geological time
  - Athy's exponential compaction model
  - Backstripping and decompaction analysis

- **Thermal Modeling**
  - Steady-state heat conduction
  - Variable heat flow through time
  - Temperature-depth profiles
  - Geothermal gradient calculations

- **Maturity Modeling**
  - **Easy%Ro model** (Sweeney & Burnham, 1990) - industry standard
  - 20-reaction parallel kinetics for vitrinite reflectance
  - Time-Temperature Index (TTI) methods
  - Maturity zone identification

- **Hydrocarbon Generation**
  - Multi-kerogen type support (I, II, III, IV)
  - Distributed activation energy models
  - Transformation ratio calculations
  - Oil and gas generation with kinetic modeling
  - Expulsion efficiency modeling

- **Visualization**
  - Burial history diagrams (geohistory plots)
  - Temperature-depth profiles
  - Temperature evolution through time
  - Heat flow history plots
  - Vitrinite reflectance profiles
  - Maturity evolution diagrams

### 🚧 Planned Features

**Phase 2: Advanced 1D** (Q2 2025)
- Pore pressure modeling (overpressure)
- Multiple source rock intervals
- Primary and secondary migration
- PVT modeling for fluids

**Phase 3: 2D Basin Modeling** (Q3 2025)
- 2D cross-sections
- Lateral heat flow
- Fluid migration pathways
- Trap analysis

**Phase 4: 3D Basin Modeling** (Q4 2025)
- Full 3D basin models
- 3D migration and accumulation
- Integration with seismic data
- Reservoir charge modeling

## Technology Stack

- **Python 3.11+** - Core language
- **NumPy** - Numerical computations
- **SciPy** - Scientific algorithms
- **Numba** - JIT compilation for performance
- **Pandas** - Data management
- **Matplotlib** - 2D visualization
- **PyVista** - 3D visualization (planned)
- **PyQt6** - GUI framework (planned)
- **Pydantic** - Data validation
- **HDF5** - Data storage

## Installation

### Prerequisites

- Python 3.11 or higher
- pip package manager

### Install from source

```bash
# Clone the repository
git clone https://github.com/yourusername/Petro.git
cd Petro

# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install in development mode
pip install -e .
```

## Quick Start

### Basic 1D Model

```python
from petro.core.lithology import LithologyDatabase
from petro.core.layers import Layer, LayerStack
from petro.core.model import BasinModel1D

# Get lithology database
litho_db = LithologyDatabase()

# Create layers (youngest to oldest)
layers = [
    Layer(
        name="Shale Cap",
        age_top=0.0,
        age_bottom=10.0,
        thickness_present=300.0,
        lithology=litho_db.get("shale"),
    ),
    Layer(
        name="Reservoir Sandstone",
        age_top=10.0,
        age_bottom=30.0,
        thickness_present=500.0,
        lithology=litho_db.get("sandstone"),
    ),
    Layer(
        name="Source Rock",
        age_top=30.0,
        age_bottom=50.0,
        thickness_present=100.0,
        lithology=litho_db.get("source_rock"),
        is_source_rock=True,
    ),
]

# Create layer stack
layer_stack = LayerStack(name="My Basin", layers=layers)

# Create basin model
model = BasinModel1D(
    name="Example Basin",
    layer_stack=layer_stack,
    surface_temperature=15.0,
    basal_heat_flow=60.0,
    num_time_steps=100,
)

# Run calculations
model.calculate_burial_history()
model.calculate_temperature_history()

# Get results
profile = model.get_present_day_profile()
print(f"Maximum temperature: {profile['temperature'][-1]:.1f} °C")
```

### Calculate Maturity

```python
from petro.maturity.vitrinite import EasyRoModel

# Get temperature history for source rock
temp_history = model._temperature_history
source_temps = temp_history["temp_bottom"][2]  # Layer index 2

# Calculate vitrinite reflectance
ro_model = EasyRoModel()
time_step = 1e6  # 1 Ma in years
ro = ro_model.calculate_ro(source_temps, time_step)

print(f"Vitrinite Reflectance: {ro:.2f}%")
```

### Visualize Results

```python
from petro.visualization.burial_plot import BurialHistoryPlot
from petro.visualization.temperature_plot import TemperaturePlot

# Burial history
burial_plot = BurialHistoryPlot(model)
fig1 = burial_plot.plot()
fig1.savefig("burial_history.png", dpi=300)

# Temperature profile
temp_plot = TemperaturePlot(model)
fig2 = temp_plot.plot_present_day_profile()
fig2.savefig("temperature_profile.png", dpi=300)
```

## Examples

Run the comprehensive example:

```bash
python examples/simple_1d_model.py
```

This creates a complete 1D basin model with:
- 6 geological layers
- Burial history reconstruction
- Thermal modeling with variable heat flow
- Vitrinite reflectance calculation
- Hydrocarbon generation modeling
- Multiple visualization outputs

Output files will be created in the `output/` directory.

## Documentation

Detailed documentation is available in the `docs/` directory:

```bash
cd docs
make html
# Open _build/html/index.html in your browser
```

### Key Modules

- **`petro.core`** - Core modeling components (layers, lithology, units)
- **`petro.burial`** - Burial history and compaction
- **`petro.thermal`** - Heat flow and temperature (planned expansion)
- **`petro.maturity`** - Organic matter maturity (Ro, TTI, kinetics)
- **`petro.generation`** - Hydrocarbon generation and expulsion
- **`petro.visualization`** - Plotting and visualization
- **`petro.data`** - Data management and I/O (planned)
- **`petro.gui`** - Graphical interface (planned)

## Scientific Background

### Thermal Modeling

Steady-state heat conduction:

```
T(z) = T_surface + q × Σ(Δz_i / λ_i)
```

where:
- T(z) = temperature at depth z
- q = heat flow
- λ_i = thermal conductivity of layer i

### Compaction (Athy's Law)

```
φ(z) = φ₀ × exp(-c × z)
```

where:
- φ(z) = porosity at depth z
- φ₀ = surface porosity
- c = compaction coefficient

### Vitrinite Reflectance (Easy%Ro)

Parallel reaction model with 20 reactions:

```
dF_i/dt = A × exp(-E_i/RT) × (1 - F_i)
%Ro = exp(Σ(w_i × F_i × ln(r_i)))
```

### Hydrocarbon Generation

First-order kinetics:

```
dTR/dt = A × exp(-E/RT) × (1 - TR)
```

where TR is transformation ratio (0-1)

## Contributing

Contributions are welcome! Areas for contribution:

1. **Additional kinetic models** - More kerogen types, regional calibrations
2. **Pressure modeling** - Overpressure, fracture pressure
3. **Migration algorithms** - Darcy flow, invasion percolation
4. **GUI development** - PyQt6 interface
5. **3D capabilities** - Full 3D modeling
6. **Documentation** - Tutorials, examples, theory guides

## Testing

Run tests with pytest:

```bash
pytest tests/
```

## Performance

Current performance on typical 1D model (6 layers, 100 time steps):

- Burial history: ~10 ms
- Temperature history: ~20 ms
- Vitrinite reflectance: ~50 ms
- Total runtime: <100 ms

Numba JIT compilation provides 10-100x speedup for intensive calculations.

## References

### Key Papers

1. **Sweeney, J.J. and Burnham, A.K.** (1990). Evaluation of a simple model of vitrinite reflectance based on chemical kinetics. *AAPG Bulletin*, 74(10), 1559-1570.

2. **Athy, L.F.** (1930). Density, porosity, and compaction of sedimentary rocks. *AAPG Bulletin*, 14(1), 1-24.

3. **Tissot, B.P. and Welte, D.H.** (1984). *Petroleum Formation and Occurrence*. Springer-Verlag.

4. **Hantschel, T. and Kauerauf, A.I.** (2009). *Fundamentals of Basin and Petroleum Systems Modeling*. Springer.

## License

MIT License - see [LICENSE](LICENSE) file for details.

## Citation

If you use Petro in your research, please cite:

```bibtex
@software{petro2025,
  title = {Petro: Advanced Basin Modeling System},
  author = {Petro Team},
  year = {2025},
  version = {0.1.0},
  url = {https://github.com/yourusername/Petro}
}
```

## Contact

- **Issues**: [GitHub Issues](https://github.com/yourusername/Petro/issues)
- **Discussions**: [GitHub Discussions](https://github.com/yourusername/Petro/discussions)

## Acknowledgments

Inspired by commercial basin modeling software:
- **PetroMod** (Schlumberger)
- **ThemisFlow** (Beicip-Franlab)
- **Trinity** (ZetaWare)

Built with open-source scientific Python stack.

---

**Version**: 0.1.0 (Phase 1: 1D Modeling)
**Status**: Active Development
**Last Updated**: November 2025
