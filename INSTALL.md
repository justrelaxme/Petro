# Petro Installation Guide

## System Requirements

- **Python**: 3.11 or higher
- **Operating System**: Linux, macOS, or Windows
- **RAM**: Minimum 4GB (8GB recommended)
- **Disk Space**: ~500MB for installation

## Quick Installation

### Option 1: Standard Installation (Recommended)

```bash
# Clone repository
git clone https://github.com/justrelaxme/Petro.git
cd Petro

# Create virtual environment (recommended)
python -m venv venv

# Activate virtual environment
source venv/bin/activate  # On Linux/macOS
# OR
venv\Scripts\activate  # On Windows

# Install dependencies
pip install -r requirements.txt

# Install Petro
pip install -e .

# Verify installation
python -c "from petro.workflows import AdvancedBasinModel1D; print('✓ Petro installed successfully!')"
```

### Option 2: Minimal Installation (Core Only)

If you only need core functionality without GUI and advanced visualization:

```bash
pip install numpy scipy numba pandas matplotlib pydantic loguru
pip install -e .
```

## Dependencies

### Core Dependencies (Required)
- **numpy** >= 1.24.0 - Numerical computations
- **scipy** >= 1.11.0 - Scientific algorithms
- **numba** >= 0.58.0 - JIT compilation for performance
- **pandas** >= 2.0.0 - Data management
- **matplotlib** >= 3.7.0 - 2D visualization
- **pydantic** >= 2.0.0 - Data validation
- **loguru** >= 0.7.0 - Logging

### Optional Dependencies
- **pytest** >= 7.4.0 - Testing framework
- **PyQt6** >= 6.5.0 - GUI framework (future)
- **pyvista** >= 0.42.0 - 3D visualization (future)
- **h5py** >= 3.9.0 - HDF5 data storage

## Installation on Different Platforms

### Ubuntu/Debian Linux

```bash
# Install system dependencies
sudo apt-get update
sudo apt-get install python3.11 python3-pip python3-venv git

# Clone and install
git clone https://github.com/justrelaxme/Petro.git
cd Petro
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

### macOS

```bash
# Install Homebrew if not installed
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install Python 3.11+
brew install python@3.11 git

# Clone and install
git clone https://github.com/justrelaxme/Petro.git
cd Petro
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

### Windows

```bash
# Install Python 3.11+ from python.org
# Open Command Prompt or PowerShell

# Clone and install
git clone https://github.com/justrelaxme/Petro.git
cd Petro
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```

## Troubleshooting

### Problem: `ModuleNotFoundError: No module named 'petro'`

**Solution:**
```bash
# Make sure you're in the Petro directory
cd /path/to/Petro

# Install in editable mode
pip install -e .
```

### Problem: `ImportError: DLL load failed` (Windows)

**Solution:**
```bash
# Install Microsoft Visual C++ Redistributable
# Download from: https://aka.ms/vs/17/release/vc_redist.x64.exe

# Reinstall numpy and scipy
pip uninstall numpy scipy
pip install numpy scipy
```

### Problem: Numba compilation errors

**Solution:**
```bash
# Update numba and LLVM
pip install --upgrade numba llvmlite
```

### Problem: Permission denied errors

**Solution:**
```bash
# Don't use sudo with pip
# Use virtual environment instead
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Verify Installation

Run the test suite:

```bash
# Run all tests
pytest tests/ -v

# Run specific test
pytest tests/test_advanced_features.py -v

# Run minimal example
python examples/minimal_example.py
```

Expected output:
```
✓ Test completed successfully!

All v0.2.0 features working:
  ✓ Pore pressure / overpressure
  ✓ Secondary cracking (oil→gas)
  ✓ Saturation-based expulsion
  ✓ Mechanical compaction
  ✓ Maturity modeling
```

## Development Installation

For contributors:

```bash
# Clone with development branch
git clone https://github.com/justrelaxme/Petro.git
cd Petro

# Install development dependencies
pip install -r requirements.txt
pip install -e ".[dev]"

# Install pre-commit hooks
pip install pre-commit
pre-commit install

# Run linters
black petro/
flake8 petro/
mypy petro/
```

## Performance Optimization

### Enable Numba Caching

```python
# Add to your script or ~/.bashrc
export NUMBA_CACHE_DIR=/tmp/numba_cache
```

### Use Multiple Cores

Petro automatically uses multiple cores for parallel computations. To control:

```python
import os
os.environ['NUMBA_NUM_THREADS'] = '4'  # Use 4 cores
```

## Uninstallation

```bash
# Uninstall Petro
pip uninstall petro

# Remove virtual environment
deactivate
rm -rf venv/

# Remove repository
cd ..
rm -rf Petro/
```

## Updating

```bash
# Pull latest changes
cd Petro
git pull origin main

# Update dependencies
pip install -r requirements.txt --upgrade

# Reinstall
pip install -e .
```

## Support

If you encounter issues:

1. **Check Documentation**: See [QUICKSTART.md](QUICKSTART.md) and [README.md](README.md)
2. **Search Issues**: Check [GitHub Issues](https://github.com/justrelaxme/Petro/issues)
3. **Create Issue**: If problem persists, create a new issue with:
   - Python version (`python --version`)
   - Operating system
   - Error message and traceback
   - Steps to reproduce

## Next Steps

After installation:

1. **Quick Start**: See [QUICKSTART.md](QUICKSTART.md)
2. **Run Examples**: Try `python examples/simple_1d_model.py`
3. **Read Documentation**: Explore `docs/` directory
4. **Join Community**: Star the repository and watch for updates!

---

**Installation successful? Start modeling!** 🎉

See [QUICKSTART.md](QUICKSTART.md) for your first basin model.
