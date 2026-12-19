import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_step(cmd):
    print(f"\n>>> Running: {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, check=True)


def main():
    py = sys.executable
    run_step([py, str(ROOT / "scripts" / "download_data.py")])
    run_step([py, str(ROOT / "scripts" / "run_camera_ready.py")])
    run_step([py, str(ROOT / "scripts" / "run_ablations.py")])
    run_step([py, str(ROOT / "scripts" / "make_camera_ready_figures.py")])
    print("\nAll reproducibility steps completed successfully.", flush=True)


if __name__ == "__main__":
    main()
