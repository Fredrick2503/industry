import subprocess
import sys
import time
import signal
import os
from pathlib import Path


def run_data_collector():
    return subprocess.Popen(
        [sys.executable, "data_collector.py"],
        cwd=Path(__file__).parent,
    )


def run_dashboard():
    return subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", "analytics_dashboard.py"],
        cwd=Path(__file__).parent,
    )


def main():
    print("Starting Motor Monitoring System services...")
    print("=" * 50)

    collector = run_data_collector()
    print(f"Data collector started (PID: {collector.pid})")

    time.sleep(2)

    dashboard = run_dashboard()
    print(f"Dashboard started (PID: {dashboard.pid})")

    print("=" * 50)
    print("Services running. Press Ctrl+C to stop.")
    print("Dashboard available at http://localhost:8501")

    try:
        collector.wait()
        dashboard.wait()
    except KeyboardInterrupt:
        print("\nShutting down...")
        collector.terminate()
        dashboard.terminate()
        collector.wait(timeout=5)
        dashboard.wait(timeout=5)
        print("Stopped.")


if __name__ == "__main__":
    main()