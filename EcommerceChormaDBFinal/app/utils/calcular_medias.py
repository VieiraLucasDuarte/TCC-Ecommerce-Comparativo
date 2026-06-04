import csv
from pathlib import Path

METRICS_DIR = Path(__file__).resolve().parents[2] / "metricas"


def main():
    if not METRICS_DIR.exists():
        print(f"Pasta de métricas não encontrada: {METRICS_DIR}")
        return

    print("Médias por arquivo")
    for csv_path in sorted(METRICS_DIR.glob("*/metricas.csv")):
        with csv_path.open("r", newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            rows = list(reader)
        media = next((row for row in rows if (row.get("Endpoint") or "").upper() == "MÉDIA"), None)
        if media is None:
            print(f"{csv_path.parent.name}: sem linha MÉDIA")
            continue
        print(f"{csv_path.parent.name}: {media['Tempo de Operação (ms)']} ms")


if __name__ == "__main__":
    main()
