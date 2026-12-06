import networkx as nx
import hashlib

# Simulated emergency vehicle speed factors
VEHICLE_SPEED_FACTORS = {
    "Ambulance": 1.20,
    "Fire Brigade": 1.00,
    "Police": 1.15
}

# Traffic simulation settings
TRAFFIC_LEVELS = {
    "Low": (0.9, 1.2),
    "Medium": (1.2, 1.8),
    "Heavy": (1.8, 3.0)
}


# Default road speeds in KM/H
SPEED_MAPPING = {
    "motorway": 80,
    "trunk": 65,
    "primary": 50,
    "secondary": 40,
    "tertiary": 35,
    "residential": 25,
    "service": 15
}


def get_default_speed(highway):

    if isinstance(highway, list):
        highway = highway[0] if highway else "unknown"

    return SPEED_MAPPING.get(highway, 30)


def get_congestion_factor(u, v, key, traffic_level):

    minimum, maximum = TRAFFIC_LEVELS[traffic_level]

    # Generate reproducible road-specific values
    seed_text = f"{u}-{v}-{key}-{traffic_level}"

    seed = int(
        hashlib.sha256(seed_text.encode()).hexdigest()[:8],
        16
    )

    # Deterministic pseudo-random factor
    ratio = seed / 0xFFFFFFFF

    factor = minimum + ratio * (maximum - minimum)

    return round(factor, 2)


def apply_traffic_conditions(
    G,
    traffic_level,
    vehicle_type="Ambulance"
):

    if vehicle_type not in VEHICLE_SPEED_FACTORS:
     raise ValueError("Invalid emergency vehicle")

    vehicle_factor = VEHICLE_SPEED_FACTORS[vehicle_type]

    print(f"\nApplying {traffic_level} traffic conditions...")

    for u, v, key, data in G.edges(keys=True, data=True):

        length = float(data.get("length", 0))

        highway = data.get("highway", "unknown")

        speed = get_default_speed(highway)

        # Convert KM/H to M/S
        speed_mps = speed / 3.6

        # Normal travel time
        base_time = length / speed_mps if speed_mps > 0 else 0

        # Different congestion for each road
        factor = get_congestion_factor(
            u, v, key, traffic_level
        )

        # Traffic-adjusted travel time
        traffic_time = base_time * factor / vehicle_factor

        # Save edge information
        data["base_travel_time_sec"] = base_time
        data["congestion_factor"] = factor
        data["travel_time_sec"] = traffic_time

        if factor < 1.3:
            data["congestion_level"] = "Low"

        elif factor < 2.0:
            data["congestion_level"] = "Medium"

        else:
            data["congestion_level"] = "Heavy"

    print("Traffic conditions applied successfully!")

    return G


def find_fastest_route(G, source, destination):

    route = nx.shortest_path(
        G,
        source=source,
        target=destination,
        weight="travel_time_sec",
        method="dijkstra"
    )

    total_time = nx.path_weight(
        G,
        route,
        weight="travel_time_sec"
    )

    total_distance = nx.path_weight(
        G,
        route,
        weight="length"
    )

    return {
        "route": route,
        "distance_km": round(total_distance / 1000, 2),
        "travel_time_minutes": round(total_time / 60, 2)
    }


def get_route_congestion(G, route):

    levels = []

    for u, v in zip(route[:-1], route[1:]):

        edge_data = G.get_edge_data(u, v)

        if not edge_data:
            continue

        # Select the edge with minimum travel time
        best_edge = min(
            edge_data.values(),
            key=lambda edge: edge.get("travel_time_sec", float("inf"))
        )

        levels.append(best_edge.get("congestion_level", "Unknown"))

    return levels