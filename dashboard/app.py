import time
import math
import streamlit as st
import osmnx as ox
import folium
import networkx as nx
from streamlit_folium import st_folium
from pathlib import Path
import sys
import sqlite3
import pandas as pd
from datetime import datetime
from folium.plugins import MarkerCluster
import math
# Project root
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
sys.path.insert(0, str(ROOT_DIR))
# ==========================================
# ROUTE HISTORY DATABASE
# ==========================================

DB_PATH = ROOT_DIR / "route_history.db"


def initialize_database():

    conn = sqlite3.connect(DB_PATH)

    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS route_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            vehicle TEXT,
            source TEXT,
            destination TEXT,
            traffic TEXT,
            distance_km REAL,
            travel_time_minutes REAL
        )
    """)

    conn.commit()
    conn.close()


def save_route(vehicle, source, destination,
               traffic, distance, travel_time):

    conn = sqlite3.connect(DB_PATH)

    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO route_history (
            timestamp,
            vehicle,
            source,
            destination,
            traffic,
            distance_km,
            travel_time_minutes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        vehicle,
        source,
        destination,
        traffic,
        distance,
        travel_time
    ))

    conn.commit()
    conn.close()


initialize_database()

from src.traffic import (
    apply_traffic_conditions,
    find_fastest_route
)

from src.route_optimizer import (
    dijkstra_route,
    astar_route,
    get_nearest_node
)


# Page configuration
st.set_page_config(
    page_title="Emergency Route Optimization",
    page_icon="🚑",
    layout="wide"
)


# Title
st.title("🚑 Emergency Route Optimization System")

st.markdown(
    "### Intelligent Emergency Vehicle Routing - Indore, India"
)


# Load road network
@st.cache_resource
def load_graph():

    graph_path = ROOT_DIR / "data" / "indore_roads.graphml"

    return ox.load_graphml(graph_path)


G = load_graph()


# Indore locations
locations = {

    "Vijay Nagar": (22.7533, 75.8937),

    "Rajwada": (22.7196, 75.8577),

    "Palasia": (22.7244, 75.8839),

    "Bhawarkua": (22.6921, 75.8650),

    "Rau": (22.6410, 75.8070),

    "Airport": (22.7210, 75.8010),

    "Geeta Bhawan": (22.7260, 75.8750)

}


# Sidebar
st.sidebar.header("Emergency Configuration")

vehicle = st.sidebar.selectbox(
    "Emergency Vehicle",
    ["Ambulance", "Fire Brigade", "Police"]
)

source_name = st.sidebar.selectbox(
    "Starting Location",
    list(locations.keys()),
    index=0
)

destination_name = st.sidebar.selectbox(
    "Destination",
    list(locations.keys()),
    index=1
)

traffic = st.sidebar.selectbox(
    "Traffic Condition",
    ["Low", "Medium", "Heavy"]
)

# Initialize session state
if "route_results" not in st.session_state:
    st.session_state.route_results = None


# Calculate route when button is clicked
if st.sidebar.button("Find Optimal Route"):

    if source_name == destination_name:

        st.error("Please select different locations.")
        st.session_state.route_results = None

    else:

        try:

            source_lat, source_lon = locations[source_name]
            dest_lat, dest_lon = locations[destination_name]

            # Find nearest road nodes
            source = get_nearest_node(
                G, source_lat, source_lon
            )

            destination = get_nearest_node(
                G, dest_lat, dest_lon
            )

            # Dijkstra algorithm
            start_time = time.perf_counter()

            dijkstra_path, dijkstra_distance = dijkstra_route(
                G, source, destination
            )

            dijkstra_time = time.perf_counter() - start_time

            # A* algorithm
            start_time = time.perf_counter()

            astar_path, astar_distance = astar_route(
                G, source, destination
            )

            astar_time = time.perf_counter() - start_time

            # Apply dynamic traffic
            apply_traffic_conditions(
                G,
                traffic,
                vehicle_type=vehicle
            )

            # Find fastest route
            fastest = find_fastest_route(
                G, source, destination
            )
            # ==========================================
            # ROAD-BASED NEAREST HOSPITAL FINDER
            # ==========================================

            hospital_route_info = None

            hospital_file = DATA_DIR / "indore_hospitals.csv"

            if hospital_file.exists():

                hospitals_df = pd.read_csv(hospital_file)

                hospitals_df["Latitude"] = pd.to_numeric(
                    hospitals_df["Latitude"], errors="coerce"
                )

                hospitals_df["Longitude"] = pd.to_numeric(
                    hospitals_df["Longitude"], errors="coerce"
                )

                valid_hospitals = hospitals_df.dropna(
                    subset=["Latitude", "Longitude"]
                )

                # Calculate travel time from destination to all reachable nodes
                travel_times = nx.single_source_dijkstra_path_length(
                    G,
                    destination,
                    weight="travel_time_sec"
                )

                best_hospital = None
                best_node = None
                best_time = float("inf")

                for _, hospital in valid_hospitals.iterrows():

                    try:
                        hospital_node = ox.distance.nearest_nodes(
                            G,
                            X=float(hospital["Longitude"]),
                            Y=float(hospital["Latitude"])
                        )

                        if hospital_node not in travel_times:
                            continue

                        estimated_time = travel_times[hospital_node]

                        if estimated_time < best_time:

                            best_time = estimated_time
                            best_hospital = hospital
                            best_node = hospital_node

                    except Exception:
                        continue

                if best_hospital is not None:

                    hospital_route = nx.shortest_path(
                        G,
                        source=destination,
                        target=best_node,
                        weight="travel_time_sec"
                    )

                    hospital_distance = nx.path_weight(
                        G,
                        hospital_route,
                        weight="length"
                    )

                    hospital_route_info = {
                        "name": str(best_hospital["Hospital_Name"]),
                        "latitude": float(best_hospital["Latitude"]),
                        "longitude": float(best_hospital["Longitude"]),
                        "distance_km": round(hospital_distance / 1000, 2),
                        "travel_time_minutes": round(best_time / 60, 2),
                        "route": hospital_route,
                        "phone": best_hospital["Phone"],
                        "address": best_hospital["Address"]
                    }

            # Store all results
            st.session_state.route_results = {

                "vehicle": vehicle,
                "source_name": source_name,
                "destination_name": destination_name,

                "source_lat": source_lat,
                "source_lon": source_lon,

                "dest_lat": dest_lat,
                "dest_lon": dest_lon,

                "traffic": traffic,

                "dijkstra_path": dijkstra_path,
                "astar_path": astar_path,

                "dijkstra_distance": dijkstra_distance,
                "astar_distance": astar_distance,

                "dijkstra_time": dijkstra_time,
                "astar_time": astar_time,

                "fastest": fastest,
"nearest_hospital": hospital_route_info
            }
            # Save successful route to database

            save_route(
                vehicle,
                source_name,
                destination_name,
                traffic,
                fastest["distance_km"],
                fastest["travel_time_minutes"]
            )

        except Exception as e:
            st.error(f"Route calculation failed: {e}")


def format_travel_time(minutes):

    total_seconds = int(round(minutes * 60))

    hours = total_seconds // 3600
    remaining_seconds = total_seconds % 3600

    mins = remaining_seconds // 60
    secs = remaining_seconds % 60

    if hours > 0:
        return f"{hours} hr {mins} min {secs} sec"

    return f"{mins} min {secs} sec"


# ==========================================
# DISPLAY STORED RESULTS
# ==========================================

results = st.session_state.route_results


# ==========================================
# EMERGENCY CONTROL OVERVIEW
# ==========================================

if results is not None:

    st.success(
        f"{results['vehicle']} route calculated successfully!"
    )

    st.divider()

    st.subheader("🚨 Emergency Control Overview")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Emergency Vehicle",
        results["vehicle"]
    )

    col2.metric(
        "Traffic Status",
        results["traffic"]
    )

    col3.metric(
        "Route Distance",
        f"{results['fastest']['distance_km']} km"
    )

    col4.metric(
        "Estimated Arrival",
        format_travel_time(
            results["fastest"]["travel_time_minutes"]
        )
    )

    st.divider()


# ==========================================
# EMERGENCY VEHICLE MANAGEMENT
# ==========================================

st.subheader("🚑 Emergency Vehicle Management")

vehicles = {
    "Ambulance": {
        "icon": "🚑",
        "priority": "Critical",
        "status": "Medical Emergency"
    },

    "Fire Brigade": {
        "icon": "🚒",
        "priority": "High",
        "status": "Fire Emergency"
    },

    "Police": {
        "icon": "🚓",
        "priority": "High",
        "status": "Law Enforcement"
    }
}

# Use the calculated vehicle if available
active_vehicle = (
    results["vehicle"] if results is not None else vehicle
)

vehicle_cols = st.columns(3)

for col, (name, details) in zip(vehicle_cols, vehicles.items()):

    with col:

        st.markdown(
            f"### {details['icon']} {name}"
        )

        if name == active_vehicle:

            st.success("ACTIVE VEHICLE")

        else:

            st.info("AVAILABLE VEHICLE")

        st.write("Priority:", details["priority"])

        st.write("Category:", details["status"])


# ==========================================
# ROUTE ANALYSIS
# ==========================================

if results is None:

    st.info(
        "Select your locations and click "
        "Find Optimal Route to calculate a route."
    )

else:

    st.divider()

    st.subheader("📊 Route Analysis")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Dijkstra Distance",
        f"{results['dijkstra_distance']/1000:.2f} km"
    )

    col2.metric(
        "A* Distance",
        f"{results['astar_distance']/1000:.2f} km"
    )

    col3.metric(
        "Estimated Travel Time",
        format_travel_time(
            results['fastest']['travel_time_minutes']
        )
    )

    st.info(
        f"Traffic Condition: {results['traffic']}"
    )


    # ======================================
    # INTERACTIVE ROUTE MAP
    # ======================================

    m = folium.Map(
        location=[
            results["source_lat"],
            results["source_lon"]
        ],
        zoom_start=13
    )
    # ==========================================
    # REAL HOSPITAL LOCATIONS FROM OPENSTREETMAP
    # ==========================================

    hospital_file = DATA_DIR / "indore_hospitals.csv"

    if hospital_file.exists():

        hospitals_df = pd.read_csv(hospital_file)

        hospital_cluster = MarkerCluster(
            name="Indore Hospitals"
        ).add_to(m)

        for _, hospital in hospitals_df.iterrows():

            lat = hospital["Latitude"]
            lon = hospital["Longitude"]

            if pd.isna(lat) or pd.isna(lon):
                continue

            name = hospital["Hospital_Name"]
            address = hospital["Address"]
            phone = hospital["Phone"]

            name = "Unknown Hospital" if pd.isna(name) else str(name)
            address = "Not available" if pd.isna(address) else str(address)
            phone = "Not available" if pd.isna(phone) else str(phone)

            popup_text = f"""
            <b>{name}</b><br>
            Address: {address}<br>
            Phone: {phone}
            """

            folium.Marker(
                location=[float(lat), float(lon)],
                popup=folium.Popup(popup_text, max_width=300),
                tooltip=name,
                icon=folium.Icon(
                    color="red",
                    icon="plus-sign",
                    prefix="glyphicon"
                )
            ).add_to(hospital_cluster)

        print(f"Loaded {len(hospitals_df)} hospital records.")

    else:
        st.warning("Hospital dataset not found.")

    # ==========================================
    # FIND NEAREST HOSPITAL TO DESTINATION
    # ==========================================

    valid_hospitals = hospitals_df.dropna(
        subset=["Latitude", "Longitude"]
    ).copy()

    def calculate_distance(lat1, lon1, lat2, lon2):
        R = 6371  # Earth's radius in kilometers

        lat1, lon1, lat2, lon2 = map(
            math.radians, [lat1, lon1, lat2, lon2]
        )

        dlat = lat2 - lat1
        dlon = lon2 - lon1

        a = (
            math.sin(dlat / 2) ** 2
            + math.cos(lat1) * math.cos(lat2)
            * math.sin(dlon / 2) ** 2
        )

        return 2 * R * math.asin(math.sqrt(a))

    valid_hospitals["Distance_km"] = valid_hospitals.apply(
        lambda row: calculate_distance(
            results["dest_lat"],
            results["dest_lon"],
            float(row["Latitude"]),
            float(row["Longitude"])
        ),
        axis=1
    )

    nearest_hospital = valid_hospitals.loc[
        valid_hospitals["Distance_km"].idxmin()
    ]

    # Add nearest hospital marker
    folium.Marker(
        location=[
            nearest_hospital["Latitude"],
            nearest_hospital["Longitude"]
        ],
        popup=f"Nearest Hospital: {nearest_hospital['Hospital_Name']}",
        tooltip="Nearest Hospital",
        icon=folium.Icon(
            color="purple",
            icon="plus-sign",
            prefix="glyphicon"
        )
    ).add_to(m)

    # Display nearest hospital information
    st.subheader("🏥 Nearest Hospital to Emergency Destination")

    st.success(
        f"Nearest Hospital: {nearest_hospital['Hospital_Name']}"
    )

    col1, col2 = st.columns(2)

    # ==========================================
# ROAD-BASED HOSPITAL RECOMMENDATION
# ==========================================

hospital_info = (
    results.get("nearest_hospital")
    if results is not None
    else None
)

if hospital_info is not None:

    st.subheader("🏥 Recommended Hospital")

    st.success(
        f"Nearest Hospital: {hospital_info['name']}"
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Road Distance",
        f"{hospital_info['distance_km']} km"
    )

    col2.metric(
        "Estimated Travel Time",
        format_travel_time(
            hospital_info["travel_time_minutes"]
        )
    )

    phone = hospital_info["phone"]

    col3.metric(
        "Contact Number",
        "Not available" if pd.isna(phone) else str(phone)
    )

    address = hospital_info["address"]

    st.write(
        "**Address:**",
        "Not available" if pd.isna(address) else str(address)
    )

elif results is not None:
    st.warning("No reachable hospital was found.")


# ==========================================
# DISPLAY INTERACTIVE MAP
# ==========================================

if results is not None:

    # Starting marker
    folium.Marker(
        [
            results["source_lat"],
            results["source_lon"]
        ],
        popup=results["source_name"],
        tooltip="Starting Location",
        icon=folium.Icon(color="green")
    ).add_to(m)

    # Destination marker
    folium.Marker(
        [
            results["dest_lat"],
            results["dest_lon"]
        ],
        popup=results["destination_name"],
        tooltip="Destination",
        icon=folium.Icon(color="red")
    ).add_to(m)


    # Convert graph nodes to coordinates
    def get_coordinates(path):

        return [
            (G.nodes[node]["y"], G.nodes[node]["x"])
            for node in path
        ]


    # Dijkstra route
    folium.PolyLine(
        get_coordinates(results["dijkstra_path"]),
        color="blue",
        weight=4,
        tooltip="Dijkstra Route"
    ).add_to(m)

    # A* route
    folium.PolyLine(
        get_coordinates(results["astar_path"]),
        color="orange",
        weight=4,
        tooltip="A* Route"
    ).add_to(m)

    # Traffic optimized route
    folium.PolyLine(
        get_coordinates(results["fastest"]["route"]),
        color="green",
        weight=6,
        tooltip="Fastest Route"
    ).add_to(m)

    st.subheader("🗺️ Interactive Route Map")

    st_folium(
        m,
        height=550,
        use_container_width=True,
        key="emergency_route_map_main"
    )


    # ======================================
    # FASTEST ROUTE DETAILS
    # ======================================

    st.subheader("🚑 Fastest Route Details")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Distance",
        f"{results['fastest']['distance_km']} km"
    )

    col2.metric(
        "Travel Time",
        format_travel_time(
            results['fastest']['travel_time_minutes']
        )
    )

    col3.metric(
        "Intersections",
        len(results["fastest"]["route"])
    )


    # ======================================
    # ALGORITHM PERFORMANCE
    # ======================================

    st.divider()

    st.subheader("⚡ Algorithm Performance Comparison")

    col1, col2 = st.columns(2)

    col1.metric(
        "Dijkstra Execution Time",
        f"{results['dijkstra_time'] * 1000:.3f} ms"
    )

    col2.metric(
        "A* Execution Time",
        f"{results['astar_time'] * 1000:.3f} ms"
    )

    import pandas as pd

    performance_df = pd.DataFrame({
        "Algorithm": ["Dijkstra", "A*"],

        "Execution Time (ms)": [
            results["dijkstra_time"] * 1000,
            results["astar_time"] * 1000
        ]
    })

    st.bar_chart(
        performance_df,
        x="Algorithm",
        y="Execution Time (ms)"
    )

    st.caption(
        "Traffic values are simulated and do not represent live traffic."
    )    # ==========================================
    # TRAFFIC ANALYTICS DASHBOARD
    # ==========================================

    st.divider()

    st.header("📊 Traffic Analytics Dashboard")

    st.write(
        "Compare emergency vehicle travel performance "
        "under different traffic conditions."
    )

    import pandas as pd

    # Get source and destination nodes
    source_node = results["fastest"]["route"][0]
    destination_node = results["fastest"]["route"][-1]

    traffic_results = []

    # Create a separate graph for analytics
    analytics_graph = G.copy()

    # Test all traffic conditions
    for level in ["Low", "Medium", "Heavy"]:

        apply_traffic_conditions(
            analytics_graph,
            level,
            vehicle_type=results["vehicle"]
        )

        route_data = find_fastest_route(
            analytics_graph,
            source_node,
            destination_node
        )

        traffic_results.append({
            "Traffic": level,
            "Distance (km)": route_data["distance_km"],
            "Travel Time (minutes)": route_data["travel_time_minutes"]
        })

    # Convert results into DataFrame
    traffic_df = pd.DataFrame(traffic_results)
    traffic_df["Traffic"] = pd.Categorical(
        traffic_df["Traffic"],
        categories=["Low", "Medium", "Heavy"],
        ordered=True
    )

    traffic_df = traffic_df.sort_values("Traffic")

    # Traffic comparison
    st.subheader("🚦 Traffic Condition Comparison")

    st.dataframe(
        traffic_df,
        use_container_width=True,
        hide_index=True
    )

    # Travel time chart
    st.subheader("⏱️ Travel Time Comparison")

    st.bar_chart(
        traffic_df,
        x="Traffic",
        y="Travel Time (minutes)"
    )

    # Distance chart
    st.subheader("📍 Distance Comparison")

    st.bar_chart(
        traffic_df,
        x="Traffic",
        y="Distance (km)"
    )

    # Traffic impact calculation
    low_time = traffic_df.iloc[0]["Travel Time (minutes)"]
    heavy_time = traffic_df.iloc[2]["Travel Time (minutes)"]

    if low_time > 0:

        traffic_impact = (
            (heavy_time - low_time) / low_time
        ) * 100

    else:
        traffic_impact = 0

    st.subheader("⚠️ Traffic Impact Analysis")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Low Traffic Time",
        f"{low_time:.2f} min"
    )

    col2.metric(
        "Heavy Traffic Time",
        f"{heavy_time:.2f} min"
    )

    col3.metric(
        "Traffic Impact",
        f"{traffic_impact:.2f}%"
    )

    st.caption(
        "Traffic analytics are based on simulated traffic conditions, "
        "not real-time traffic data."
    )
# ==========================================
# ROUTE HISTORY & STATISTICS
# ==========================================

st.divider()

st.header("📋 Route History & Emergency Statistics")

# Read database
conn = sqlite3.connect(DB_PATH)

history_df = pd.read_sql_query(
    "SELECT * FROM route_history ORDER BY id DESC",
    conn
)

conn.close()


if not history_df.empty:

    # Statistics
    total_routes = len(history_df)

    ambulance_count = len(
        history_df[history_df["vehicle"] == "Ambulance"]
    )

    fire_count = len(
        history_df[history_df["vehicle"] == "Fire Brigade"]
    )

    police_count = len(
        history_df[history_df["vehicle"] == "Police"]
    )

    average_time = history_df[
        "travel_time_minutes"
    ].mean()

    most_common_destination = (
        history_df["destination"].mode().iloc[0]
    )

    # Overview
    st.subheader("📊 Emergency Response Statistics")

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Routes", total_routes)

    col2.metric("Average Travel Time",
                f"{average_time:.2f} min")

    col3.metric("Popular Destination",
                most_common_destination)

    # Vehicle statistics
    st.subheader("🚑 Vehicle Usage Statistics")

    c1, c2, c3 = st.columns(3)

    c1.metric("Ambulance Routes", ambulance_count)

    c2.metric("Fire Brigade Routes", fire_count)

    c3.metric("Police Routes", police_count)

    # Vehicle usage chart
    vehicle_df = history_df["vehicle"].value_counts()

    st.bar_chart(vehicle_df)

    # Destination statistics
    st.subheader("📍 Popular Emergency Destinations")

    destination_df = history_df[
        "destination"
    ].value_counts()

    st.bar_chart(destination_df)

    # History table
    st.subheader("🕒 Previous Route Records")

    st.dataframe(
        history_df,
        use_container_width=True,
        hide_index=True
    )

    # Download CSV
    st.download_button(
        label="⬇️ Download Route History CSV",
        data=history_df.to_csv(index=False),
        file_name="emergency_route_history.csv",
        mime="text/csv"
    )

else:

    st.info(
        "No route history available. "
        "Calculate your first emergency route!"
    )