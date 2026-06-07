# Installation Guide

This guide will help you set up the EV Load Profile Analysis project on your system.

## Prerequisites

- **Python 3.10 or higher** (required)
- pip (Python package installer) OR conda/miniconda

**Note**: If you have Python 3.8 or 3.9, you need to upgrade to Python 3.10 or higher before proceeding.

## Quick Start

### 1. Clone the Repository

```bash
git clone <repository-url>
cd EVs-Mexico
```

### 2. Create a Virtual Environment (Recommended)

**Option A: Using Conda (Recommended for scientific computing)**

If you have conda or miniconda installed:

```bash
# Create and activate the conda environment
conda env create -f environment.yml
conda activate ev-load-profile-analysis
```

**Option B: Using Python venv**

**Windows:**

**Option 1: Using PowerShell (if execution policy allows):**
```powershell
python -m venv venv
venv\Scripts\activate
```

**Option 2: Using Command Prompt or bypassing execution policy:**
```powershell
# First, set execution policy for current session
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process
# Then activate
venv\Scripts\activate
```

**Option 3: Using activate.bat (no execution policy needed):**
```cmd
python -m venv venv
venv\Scripts\activate.bat
```

**Linux/Mac:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

**If using conda:** The dependencies are automatically installed when you create the environment from `environment.yml`. You can skip this step.

**If using venv:**

**Option A: Using pyproject.toml (Recommended)**
```bash
pip install -e .
```

This installs the project in "editable" mode, meaning changes to the code are immediately available.

**Option B: Using requirements.txt**
```bash
pip install -r requirements.txt
```

**Note for conda users:** If you need to install additional packages or update dependencies in a conda environment, you can use pip within the activated conda environment:
```bash
conda activate ev-load-profile-analysis
pip install -e .
```

### 4. Verify Installation

```bash
python run_ev_analysis.py --help
```

## Development Setup

For development work, install with optional development dependencies:

**Using pip:**
```bash
pip install -e ".[dev]"
```

**Using conda:**
```bash
conda activate ev-load-profile-analysis
pip install -e ".[dev]"
```

This includes:
- pytest (testing framework)
- pytest-cov (coverage reporting)
- flake8 (linting)
- black (code formatting)
- mypy (type checking)

## Jupyter Notebook Support

If you plan to use Jupyter notebooks for analysis:

**Using pip:**
```bash
pip install -e ".[jupyter]"
```

**Using conda:**
```bash
conda activate ev-load-profile-analysis
pip install -e ".[jupyter]"
```

Alternatively, you can install Jupyter via conda:
```bash
conda activate ev-load-profile-analysis
conda install -c conda-forge jupyter ipykernel
```

## Troubleshooting

### Common Issues

1. **Import errors**: Make sure your virtual environment is activated
2. **Package not found**: Try `pip install --upgrade pip` first
3. **CVXPY installation issues**: CVXPY may require additional system dependencies on some platforms
   - Linux: May need `sudo apt-get install python3-dev gcc g++`
   - Mac: May need Xcode command line tools
4. **PowerShell execution policy error** (Windows): If you see "running scripts is disabled on this system" when activating the venv:
   
   **Permanent fix (recommended, no admin required):**
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
   ```
   This sets the policy for your user account and persists across sessions.
   
   **Temporary fix (current session only):**
   ```powershell
   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process
   venv\Scripts\activate
   ```
   
   **Alternative (no execution policy change needed):**
   Use `activate.bat` instead: `venv\Scripts\activate.bat` (works in both CMD and PowerShell)

### Checking Your Installation

Verify all packages are installed correctly:

```bash
python -c "import pandas, numpy, yaml, timestring, cvxpy, pytz; print('All packages installed successfully!')"
```

## Updating Dependencies

**Using pip:**
To update all packages to their latest compatible versions:

```bash
pip install --upgrade -e .
```

**Using conda:**
To update the conda environment:

```bash
conda env update -f environment.yml --prune
```

Or update individual packages:
```bash
conda activate ev-load-profile-analysis
conda update pandas numpy pyyaml pytz
pip install --upgrade timestring cvxpy pydantic
```

## Uninstalling

**Using pip:**
To remove the package:

```bash
pip uninstall ev-load-profile-analysis
```

**Using conda:**
To remove the conda environment:

```bash
conda deactivate
conda env remove -n ev-load-profile-analysis
```

## Next Steps

1. Configure your input data in `inputs_config.yaml`
2. Set up your scenarios in `scenario_config.yaml`
3. Run your first analysis: `python run_ev_analysis.py`

For more information, see the main README.md file.


