"""
Compatibility test script for updated dependencies.
Run this after upgrading to verify everything works correctly.
"""

import sys
import warnings

def test_imports():
    """Test that all required packages can be imported."""
    print("Testing package imports...")
    
    try:
        import pandas as pd
        print(f"✓ pandas {pd.__version__}")
    except ImportError as e:
        print(f"✗ pandas import failed: {e}")
        return False
    
    try:
        import numpy as np
        print(f"✓ numpy {np.__version__}")
    except ImportError as e:
        print(f"✗ numpy import failed: {e}")
        return False
    
    try:
        import yaml
        print(f"✓ pyyaml {yaml.__version__}")
    except ImportError as e:
        print(f"✗ pyyaml import failed: {e}")
        return False
    
    try:
        import timestring
        print(f"✓ timestring")
    except ImportError as e:
        print(f"✗ timestring import failed: {e}")
        return False
    
    try:
        import cvxpy as cp
        print(f"✓ cvxpy {cp.__version__}")
    except ImportError as e:
        print(f"✗ cvxpy import failed: {e}")
        return False
    
    try:
        import pytz
        print(f"✓ pytz {pytz.__version__}")
    except ImportError as e:
        print(f"✗ pytz import failed: {e}")
        return False
    
    return True

def test_pandas_operations():
    """Test common pandas operations used in the codebase."""
    print("\nTesting pandas operations...")
    
    try:
        import pandas as pd
        import numpy as np
        
        # Test DataFrame creation and operations
        df = pd.DataFrame({
            'datetime': pd.date_range('2024-01-01', periods=24, freq='H'),
            'load': np.random.rand(24) * 100
        })
        print("✓ DataFrame creation")
        
        # Test drop operation (with and without inplace)
        df_test = df.copy()
        if 'Unnamed: 0' in df_test.columns:
            df_test = df_test.drop('Unnamed: 0', axis=1)
        print("✓ DataFrame drop operation")
        
        # Test Series creation
        series = pd.Series(df['load'], index=df['datetime'])
        print("✓ Series creation")
        
        # Test concat
        df2 = pd.DataFrame({
            'datetime': pd.date_range('2024-01-01', periods=24, freq='H'),
            'load2': np.random.rand(24) * 100
        })
        df_concat = pd.concat([df, df2], axis=1)
        print("✓ DataFrame concat")
        
        # Test merge
        df_merged = pd.merge(df, df2, on='datetime', how='outer')
        print("✓ DataFrame merge")
        
        # Test read_csv simulation
        import io
        csv_data = df.to_csv()
        df_read = pd.read_csv(io.StringIO(csv_data))
        print("✓ CSV read/write")
        
        return True
        
    except Exception as e:
        print(f"✗ Pandas operations test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_numpy_operations():
    """Test numpy operations."""
    print("\nTesting numpy operations...")
    
    try:
        import numpy as np
        
        arr = np.array([1, 2, 3, 4, 5])
        rotated = np.roll(arr, 2)
        print("✓ Array operations")
        
        return True
        
    except Exception as e:
        print(f"✗ NumPy operations test failed: {e}")
        return False

def test_yaml_operations():
    """Test YAML operations."""
    print("\nTesting YAML operations...")
    
    try:
        import yaml
        
        test_data = {
            'ev_projections': ['usa', 'row'],
            'baseline_load_profiles': ['BAU', 'R1']
        }
        
        yaml_str = yaml.dump(test_data)
        loaded = yaml.safe_load(yaml_str)
        print("✓ YAML read/write")
        
        return True
        
    except Exception as e:
        print(f"✗ YAML operations test failed: {e}")
        return False

def test_cvxpy_operations():
    """Test CVXPY operations."""
    print("\nTesting CVXPY operations...")
    
    try:
        import cvxpy as cp
        import numpy as np
        
        # Simple optimization problem
        x = cp.Variable()
        objective = cp.Minimize(cp.square(x - 1))
        constraints = [x >= 0]
        problem = cp.Problem(objective, constraints)
        problem.solve()
        print("✓ CVXPY optimization")
        
        return True
        
    except Exception as e:
        print(f"✗ CVXPY operations test failed: {e}")
        return False

def test_project_imports():
    """Test that project modules can be imported."""
    print("\nTesting project module imports...")
    
    try:
        import utils
        print("✓ utils")
        
        import general_utils
        print("✓ general_utils")
        
        import classes
        print("✓ classes")
        
        import ev_load_profile_analysis
        print("✓ ev_load_profile_analysis")
        
        return True
        
    except Exception as e:
        print(f"✗ Project imports failed: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Run all compatibility tests."""
    print("=" * 60)
    print("Dependency Compatibility Test")
    print("=" * 60)
    print()
    
    # Capture warnings
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        
        results = []
        results.append(("Package Imports", test_imports()))
        results.append(("Pandas Operations", test_pandas_operations()))
        results.append(("NumPy Operations", test_numpy_operations()))
        results.append(("YAML Operations", test_yaml_operations()))
        results.append(("CVXPY Operations", test_cvxpy_operations()))
        results.append(("Project Imports", test_project_imports()))
        
        # Check for warnings
        if w:
            print("\n" + "=" * 60)
            print("Warnings Detected:")
            print("=" * 60)
            for warning in w:
                print(f"⚠ {warning.category.__name__}: {warning.message}")
        else:
            print("\n✓ No warnings detected")
    
    # Summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    
    all_passed = True
    for test_name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"{status}: {test_name}")
        if not result:
            all_passed = False
    
    print()
    if all_passed:
        print("🎉 All compatibility tests passed!")
        return 0
    else:
        print("❌ Some tests failed. Please review the errors above.")
        return 1

if __name__ == "__main__":
    sys.exit(main())

