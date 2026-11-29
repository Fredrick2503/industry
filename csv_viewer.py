import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path
import sys


DATA_DIR = Path("data")


def list_files():
    files = sorted(DATA_DIR.glob("motor_data_*.csv"))
    if not files:
        print("No CSV files found in data/")
        return []
    for i, f in enumerate(files):
        df = pd.read_csv(f)
        print(f"  [{i}] {f.name} - {len(df)} rows, {df['timestamp'].min()} to {df['timestamp'].max()}")
    return files


def load_file(filepath):
    return pd.read_csv(filepath)


def plot_data(df):
    fig, axes = plt.subplots(3, 2, figsize=(14, 10))
    fig.suptitle("Motor Data Analysis", fontsize=16)

    axes[0, 0].plot(df.index, df['rpm'], label='RPM', color='blue')
    axes[0, 0].plot(df.index, df['pwm'], label='PWM', color='red', alpha=0.7)
    axes[0, 0].set_title('RPM & PWM')
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)

    axes[0, 1].plot(df.index, df['total_rms'], label='Total RMS', color='purple')
    axes[0, 1].set_title('Total Vibration RMS')
    axes[0, 1].grid(True, alpha=0.3)

    axes[1, 0].plot(df.index, df['x_rms'], label='X', color='red', alpha=0.7)
    axes[1, 0].plot(df.index, df['y_rms'], label='Y', color='green', alpha=0.7)
    axes[1, 0].plot(df.index, df['z_rms'], label='Z', color='blue', alpha=0.7)
    axes[1, 0].set_title('Vibration RMS by Axis')
    axes[1, 0].legend()
    axes[1, 0].grid(True, alpha=0.3)

    axes[1, 1].plot(df.index, df['x_p2p'], label='X', color='red', alpha=0.7)
    axes[1, 1].plot(df.index, df['y_p2p'], label='Y', color='green', alpha=0.7)
    axes[1, 1].plot(df.index, df['z_p2p'], label='Z', color='blue', alpha=0.7)
    axes[1, 1].set_title('Peak-to-Peak by Axis')
    axes[1, 1].legend()
    axes[1, 1].grid(True, alpha=0.3)

    axes[2, 0].hist(df['rpm'], bins=30, alpha=0.7, color='blue', edgecolor='black')
    axes[2, 0].set_title('RPM Distribution')
    axes[2, 0].grid(True, alpha=0.3)

    axes[2, 1].hist(df['total_rms'], bins=30, alpha=0.7, color='purple', edgecolor='black')
    axes[2, 1].set_title('Total RMS Distribution')
    axes[2, 1].grid(True, alpha=0.3)

    plt.tight_layout()
    plt.show()


def print_stats(df):
    print("\n" + "=" * 60)
    print("STATISTICS")
    print("=" * 60)
    for col in ['rpm', 'pwm', 'total_rms', 'x_rms', 'y_rms', 'z_rms', 'x_p2p', 'y_p2p', 'z_p2p']:
        if col in df.columns:
            print(f"{col:12s}: min={df[col].min():8.2f} max={df[col].max():8.2f} mean={df[col].mean():8.2f} std={df[col].std():8.2f}")


def main():
    if len(sys.argv) > 1:
        filepath = Path(sys.argv[1])
    else:
        files = list_files()
        if not files:
            return
        try:
            idx = int(input("\nSelect file number: "))
            filepath = files[idx]
        except (ValueError, IndexError):
            print("Invalid selection")
            return

    print(f"\nLoading {filepath}...")
    df = load_file(filepath)
    print(f"Loaded {len(df)} rows")

    print_stats(df)
    plot_data(df)


if __name__ == "__main__":
    main()