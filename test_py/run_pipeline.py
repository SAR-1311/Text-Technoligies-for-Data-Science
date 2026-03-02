import subprocess
import sys
import time


def run_step(label, command, cwd=None):
    """Run a single pipeline step and exit on failure"""

    print(f"\n{'=' * 60}")
    print(f"  {label}")
    print(f"{'=' * 60}\n")

    result = subprocess.run(
        command,
        shell=True,
        cwd=cwd,
    )

    if result.returncode != 0:
        print(f"\n  FAILED: {label}")
        print(f"  Command: {command}")
        print(f"  Exit code: {result.returncode}")
        sys.exit(1)

    print(f"\n  PASSED: {label}")


if __name__ == "__main__":

    # The root project directory
    project_root = "/Users/matthewgiles/PycharmProjects/app"

    # The functions directory
    functions_dir = f"{project_root}/functions"

    # The test directory
    test_dir = f"{project_root}/test_py"

    # Step 1: Deploy Firebase functions
    run_step(
        "Deploy Firebase Functions",
        "firebase deploy --only functions",
        cwd=project_root,
    )

    # Wait for deployment propagation
    print("\n  Waiting 10s for deployment propagation...")
    time.sleep(10)

    # Step 2: Run REST API integration tests
    run_step(
        "REST API Integration Tests",
        "python -m pytest test_py/ -v --tb=short",
        cwd=project_root,
    )

    # Step 3: Run Flutter tests
    run_step(
        "Flutter Unit Tests",
        "flutter test",
        cwd=project_root,
    )

    # Step 4: Run Flutter analyze
    run_step(
        "Flutter Analyze",
        "flutter analyze",
        cwd=project_root,
    )

    # Step 5: Build Flutter web
    run_step(
        "Flutter Build Web",
        "flutter build web",
        cwd=project_root,
    )

    # Pipeline complete
    print(f"\n{'=' * 60}")
    print("  ALL STEPS PASSED")
    print(f"{'=' * 60}\n")
