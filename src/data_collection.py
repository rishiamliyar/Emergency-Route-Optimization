import osmnx as ox
import os
from pathlib import Path

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

DATA_DIR.mkdir(exist_ok=True)

GRAPH_PATH = DATA_DIR / "indore_roads.graphml"


def download_road_network():

    print("Starting Indore road network download...")

    # Check existing dataset
    if GRAPH_PATH.exists():
        print("Existing road network found.")
        print("Loading saved data...")

        G = ox.load_graphml(GRAPH_PATH)

    else:
        print("Downloading road network from OpenStreetMap...")

        G = ox.graph_from_place(
            "Indore, Madhya Pradesh, India",
            network_type="drive",
            simplify=True
        )

        print("Download completed!")

        # Save graph locally
        ox.save_graphml(G, GRAPH_PATH)

        print("Road network saved successfully.")

    # Display network information
    print("\n========== ROAD NETWORK INFORMATION ==========")

    print("Total intersections:", len(G.nodes))

    print("Total road connections:", len(G.edges))

    print("Network CRS:", G.graph.get("crs"))

    print("==============================================")

    return G


if __name__ == "__main__":

    try:
        graph = download_road_network()

        print("\nSUCCESS: Indore road network is ready!")

    except Exception as e:
        print("\nERROR:", e)
       