import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import osmnx as ox

from src.traffic import (
    apply_traffic_conditions,
    find_fastest_route
)

from src.route_optimizer import get_nearest_node


# Load actual Indore road network
G = ox.load_graphml(
    ROOT_DIR / "data" / "indore_roads.graphml"
)


# Source: Vijay Nagar
source = get_nearest_node(
    G, 22.7533, 75.8937
)

# Destination: Rajwada
destination = get_nearest_node(
    G, 22.7196, 75.8577
)


results = {}


# Test different traffic conditions
for condition in ["Low", "Medium", "Heavy"]:

    apply_traffic_conditions(G, condition)

    result = find_fastest_route(
        G, source, destination
    )

    results[condition] = result

    print("\n================================")

    print("TRAFFIC:", condition)

    print("Distance:", result["distance_km"], "KM")

    print(
        "Travel Time:",
        result["travel_time_minutes"],
        "Minutes"
    )

    print(
        "Intersections:",
        len(result["route"])
    )

    print("================================")


# Compare route selection
print("\n========== ROUTE COMPARISON ==========")

for condition, result in results.items():

    print(
        condition,
        "Traffic -",
        len(result["route"]),
        "intersections"
    )


low_route = results["Low"]["route"]

heavy_route = results["Heavy"]["route"]

if low_route != heavy_route:

    print("\nDifferent routes selected under different traffic conditions!")

else:

    print("\nThe same route was selected under both conditions.")

print("\nDynamic traffic testing completed!")