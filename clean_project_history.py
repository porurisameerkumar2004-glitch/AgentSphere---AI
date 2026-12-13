
from pathlib import Path
import pandas as pd

# Project folder location
BASE_DIR = Path(__file__).resolve().parent

DATASET_DIR = BASE_DIR / "datasets"

MAIN_FILE = DATASET_DIR / "project_history.csv"
NEW_FILE = DATASET_DIR / "new_project_records.csv"

REQUIRED_COLUMNS = [
    "project_id",
    "project_name",
    "planned_days",
    "days_elapsed",
    "progress_percent",
    "workload_percent",
    "team_size",
    "complexity_score",
    "delay_days"
]


def clean_project_csv():

    DATASET_DIR.mkdir(parents=True, exist_ok=True)

    if not MAIN_FILE.exists():
        raise FileNotFoundError(
            f"Project history file not found: {MAIN_FILE}"
        )

    # Read existing project records
    old_data = pd.read_csv(MAIN_FILE)

    # Check required columns
    missing_columns = [
        col for col in REQUIRED_COLUMNS
        if col not in old_data.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing columns in project_history.csv: {missing_columns}"
        )

    old_data = old_data[REQUIRED_COLUMNS].copy()

    # Read new records if available
    if NEW_FILE.exists():

        new_data = pd.read_csv(NEW_FILE)

        missing_columns = [
            col for col in REQUIRED_COLUMNS
            if col not in new_data.columns
        ]

        if missing_columns:
            raise ValueError(
                f"Missing columns in new_project_records.csv: {missing_columns}"
            )

        new_data = new_data[REQUIRED_COLUMNS].copy()

        combined = pd.concat(
            [old_data, new_data],
            ignore_index=True
        )

    else:
        combined = old_data.copy()

    # Clean project IDs
    combined["project_id"] = (
        combined["project_id"]
        .astype("string")
        .str.strip()
    )

    combined = combined.dropna(subset=["project_id"])
    combined = combined[combined["project_id"] != ""]

    # Clean text columns
    for column in ["project_name"]:
        combined[column] = (
            combined[column]
            .astype("string")
            .str.strip()
        )

    # Convert numerical columns
    numeric_columns = [
        "planned_days",
        "days_elapsed",
        "progress_percent",
        "workload_percent",
        "team_size",
        "complexity_score",
        "delay_days"
    ]

    for column in numeric_columns:
        combined[column] = pd.to_numeric(
            combined[column],
            errors="coerce"
        )

    # Remove missing or invalid values
    combined = combined.dropna(
        subset=REQUIRED_COLUMNS
    )

    combined = combined[
        combined["project_name"] != ""
    ]

    # Remove duplicate project IDs
    before_id_check = len(combined)

    combined = combined.drop_duplicates(
        subset=["project_id"],
        keep="first"
    )

    skipped_ids = before_id_check - len(combined)

    # Remove duplicate complete records
    before_row_check = len(combined)

    combined = combined.drop_duplicates(
        keep="first"
    )

    skipped_rows = before_row_check - len(combined)

    # Validate reasonable data ranges
    valid = (
        (combined["planned_days"] > 0)
        & (combined["days_elapsed"] >= 0)
        & (combined["progress_percent"].between(0, 100))
        & (combined["workload_percent"].between(0, 100))
        & (combined["team_size"] >= 1)
        & (combined["team_size"] % 1 == 0)
        & (combined["complexity_score"].between(1, 5))
        & (combined["complexity_score"] % 1 == 0)
        & (combined["delay_days"] >= 0)
        & (combined["delay_days"] % 1 == 0)
    )

    combined = combined[valid].copy()

    # Save cleaned data
    combined.to_csv(MAIN_FILE, index=False)

    print("\nCSV cleaning completed!")
    print("Duplicate project IDs skipped:", skipped_ids)
    print("Duplicate complete rows skipped:", skipped_rows)
    print("Unique project records:", len(combined))
    print("Updated file:", MAIN_FILE)


if __name__ == "__main__":
    clean_project_csv()
