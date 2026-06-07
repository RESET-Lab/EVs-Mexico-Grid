#!/bin/bash
# Setup script for Linux/Mac
# Requires Python 3.10 or higher

set -e  # Exit on error

echo "Checking Python version..."
python3 --version
if ! python3 -c "import sys; exit(0 if sys.version_info >= (3, 10) else 1)"; then
    echo "ERROR: Python 3.10 or higher is required!"
    echo "Please install Python 3.10+ from https://www.python.org/downloads/"
    exit 1
fi

echo "Creating virtual environment..."
python3 -m venv venv

echo "Activating virtual environment..."
source venv/bin/activate

echo "Upgrading pip..."
pip install --upgrade pip

echo "Installing project dependencies..."
pip install -e .

echo ""
echo "========================================"
echo "Setup complete!"
echo "========================================"
echo ""
echo "To activate the virtual environment in the future, run:"
echo "  source venv/bin/activate"
echo ""
echo "To run the analysis:"
echo "  python run_ev_analysis.py"
echo ""

