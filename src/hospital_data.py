import osmnx as ox
import pandas as pd
from pathlib import Path

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

DATA_DIR.mkdir(exist_ok=True)

OUTPUT_FILE = DATA_DIR / "indore_hospitals.csv"


def collect_hospitals():

    print("Collecting real hospital data for Indore...")

    # Search OpenStreetMap
    tags = {
        "amenity": "hospital",
        "healthcare": "hospital"
    }

    hospitals = ox.features_from_place(
        "Indore, Madhya Pradesh, India",
        tags=tags
    )

    if hospitals.empty:
        print("No hospital records found.")
        return

    records = []

    for _, row in hospitals.iterrows():

        geometry = row.geometry

        if geometry is None or geometry.is_empty:
            continue

        # Get geographical coordinates
        point = geometry.representative_point()

        records.append({

            "Hospital_Name": row.get("name", "Unknown"),

            "Latitude": point.y,

            "Longitude": point.x,

            "Hospital_Type": row.get(
                "healthcare",
                row.get("amenity", "hospital")
            ),

            "Address": str(
                row.get("addr:full", "")
            ),

            "Phone": str(
                row.get("phone", "")
            ),

            "Website": str(
                row.get("website", "")
            )
        })

    df = pd.DataFrame(records)

    # Remove duplicate records
    df = df.drop_duplicates(
        subset=["Latitude", "Longitude"]
    )

    # Remove records without valid coordinates
    df = df.dropna(
        subset=["Latitude", "Longitude"]
    )

    # Save dataset
    df.to_csv(OUTPUT_FILE, index=False)

    print("\nHospital collection completed!")

    print("Total hospitals:", len(df))

    print("Dataset saved at:", OUTPUT_FILE)

    print("\nSample records:")

    print(df.head(10).to_string(index=False))


if __name__ == "__main__":

    try:
        collect_hospitals()

    except Exception as error:

        print("ERROR:", error)