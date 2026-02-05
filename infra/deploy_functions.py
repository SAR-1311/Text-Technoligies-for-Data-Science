#!/usr/bin/env python3
"""Deploy Firebase Functions for Dreamscape."""

import subprocess
import os
import sys


def deploy_functions(functions_dir: str = "../functions") -> bool:
    """
    Deploy Firebase functions.

    Args:
        functions_dir: Path to the functions directory

    Returns:
        True if deployment succeeded
    """
    # Get absolute path
    if not os.path.isabs(functions_dir):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        functions_dir = os.path.abspath(os.path.join(script_dir, functions_dir))

    if not os.path.exists(functions_dir):
        print(f"Error: Functions directory not found: {functions_dir}")
        return False

    print(f"Deploying functions from {functions_dir}...")

    try:
        result = subprocess.run(
            ["firebase", "deploy", "--only", "functions"],
            cwd=functions_dir,
            capture_output=False,
            text=True
        )
        return result.returncode == 0
    except FileNotFoundError:
        print("Error: firebase CLI not found. Install with: npm install -g firebase-tools")
        return False
    except Exception as e:
        print(f"Deployment failed: {e}")
        return False


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Deploy Firebase Functions")
    parser.add_argument("--dir", default="../functions", help="Path to functions directory")
    args = parser.parse_args()

    success = deploy_functions(args.dir)
    sys.exit(0 if success else 1)
