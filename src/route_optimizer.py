import networkx as nx
import osmnx as ox
import math
from pathlib import Path

# Project directory
BASE_DIR = Path(__file__).resolve().parent.parent

GRAPH_PATH = BASE_DIR / "data" / "indore_roads.graphml"


# Load road network
def load_road_network():

    print("Loading Indore road network...")

    G = ox.load_graphml(GRAPH_PATH)

    print("Road network loaded successfully!")

    return G


# Find nearest road intersection
def get_nearest_node(G, latitude, longitude):

    node = ox.distance.nearest_nodes(
        G,
        X=longitude,
        Y=latitude
    )

    return node


# Calculate geographical distance heuristic
def heuristic(node1, node2, G):

    lat1 = G.nodes[node1]["y"]
    lon1 = G.nodes[node1]["x"]

    lat2 = G.nodes[node2]["y"]
    lon2 = G.nodes[node2]["x"]

    radius = 6371000

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)

    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1)
        * math.cos(phi2)
        * math.sin(dlambda / 2) ** 2
    )

    return 2 * radius * math.asin(math.sqrt(a))


# Dijkstra algorithm
def dijkstra_route(G, source, destination):

    route = nx.shortest_path(
        G,
        source=source,
        target=destination,
        weight="length",
        method="dijkstra"
    )

    distance = nx.path_weight(
        G,
        route,
        weight="length"
    )

    return route, distance


# A* algorithm
def astar_route(G, source, destination):

    route = nx.astar_path(
        G,
        source=source,
        target=destination,
        heuristic=lambda u, v: heuristic(u, v, G),
        weight="length"
    )

    distance = nx.path_weight(
        G,
        route,
        weight="length"
    )

    return route, distance


# Calculate route details
def calculate_route_details(G, route):

    distance = nx.path_weight(
        G,
        route,
        weight="length"
    )

    return {
        "distance_km": round(distance / 1000, 2),
        "intersections": len(route)
    }


# Main route comparison
def compare_routes(G, source_lat, source_lon,
                   destination_lat, destination_lon):

    source = get_nearest_node(
        G, source_lat, source_lon
    )

    destination = get_nearest_node(
        G, destination_lat, destination_lon
    )

    print("\nFinding routes...")

    # Dijkstra
    dijkstra_path, dijkstra_distance = dijkstra_route(
        G, source, destination
    )

    # A*
    astar_path, astar_distance = astar_route(
        G, source, destination
    )

    print("\n========== ROUTE COMPARISON ==========")

    print("\nDIJKSTRA ALGORITHM")

    print("Distance:",
          round(dijkstra_distance / 1000, 2), "KM")

    print("Intersections:", len(dijkstra_path))

    print("\nA* ALGORITHM")

    print("Distance:",
          round(astar_distance / 1000, 2), "KM")

    print("Intersections:", len(astar_path))

    print("\n======================================")

    return {
        "dijkstra": dijkstra_path,
        "astar": astar_path,
        "dijkstra_distance": dijkstra_distance,
        "astar_distance": astar_distance,
        "source": source,
        "destination": destination
    }


if __name__ == "__main__":

    G = load_road_network()

    # Example: Vijay Nagar to Rajwada, Indore

    results = compare_routes(
        G,
        22.7533, 75.8937,
        22.7196, 75.8577
    )