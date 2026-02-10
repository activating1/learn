#!/usr/bin/env python3
"""
BikeMap Practice Solution

This script demonstrates how to:
1. Parse GeoJSON ride data
2. Transform coordinates for the map API
3. Render the map (using local staticmap library since Stripe's API is down)

Run with: python bikemap_solution.py
"""

import json
import staticmap
import os

# Get the directory where this script is located
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(SCRIPT_DIR)


def load_ride_data(filename="ride-simple.json"):
    """Load GeoJSON ride data from file."""
    filepath = os.path.join(PARENT_DIR, filename)
    with open(filepath, 'r') as f:
        return json.load(f)


def load_landmarks(filename="landmarks.json"):
    """Load landmarks data from file."""
    filepath = os.path.join(PARENT_DIR, filename)
    with open(filepath, 'r') as f:
        return json.load(f)


def extract_coordinates(geojson):
    """
    Extract coordinates from GeoJSON and convert to lat/lon format.
    
    GeoJSON format: [longitude, latitude, ...optional...]
    Output format: [{"lat": float, "lon": float}, ...]
    """
    features = geojson.get("features", [])
    if not features:
        return []
    
    geometry = features[0].get("geometry", {})
    raw_coords = geometry.get("coordinates", [])
    
    # Transform: GeoJSON is [lon, lat], we need {"lat": ..., "lon": ...}
    positions = []
    for coord in raw_coords:
        positions.append({
            "lat": coord[1],  # latitude is second in GeoJSON
            "lon": coord[0],  # longitude is first in GeoJSON
        })
    
    return positions


def calculate_center(positions):
    """Calculate the center point of a list of positions."""
    if not positions:
        return {"lat": 0, "lon": 0}
    
    avg_lat = sum(p["lat"] for p in positions) / len(positions)
    avg_lon = sum(p["lon"] for p in positions) / len(positions)
    
    return {"lat": avg_lat, "lon": avg_lon}


def calculate_bounds(positions):
    """Calculate the bounding box of positions."""
    if not positions:
        return None
    
    min_lat = min(p["lat"] for p in positions)
    max_lat = max(p["lat"] for p in positions)
    min_lon = min(p["lon"] for p in positions)
    max_lon = max(p["lon"] for p in positions)
    
    return {
        "min_lat": min_lat,
        "max_lat": max_lat,
        "min_lon": min_lon,
        "max_lon": max_lon
    }


def render_map_local(positions, landmarks=None, output_file="bikemap_output.png"):
    """
    Render the map locally using staticmap library.
    This replaces the call to stripe-bikemap.appspot.com
    """
    # Create map with dimensions
    m = staticmap.StaticMap(800, 600)
    
    # Add the ride path (blue line)
    if len(positions) >= 2:
        coords = [(p["lon"], p["lat"]) for p in positions]
        line = staticmap.Line(coords, 'blue', 3)
        m.add_line(line)
    
    # Add start marker (green)
    if positions:
        start = positions[0]
        start_marker = staticmap.CircleMarker(
            (start["lon"], start["lat"]), 
            'green', 
            15
        )
        m.add_marker(start_marker)
    
    # Add end marker (red)
    if positions:
        end = positions[-1]
        end_marker = staticmap.CircleMarker(
            (end["lon"], end["lat"]), 
            'red', 
            15
        )
        m.add_marker(end_marker)
    
    # Add landmarks (yellow markers)
    if landmarks:
        for landmark in landmarks.get("landmarks", []):
            marker = staticmap.CircleMarker(
                (landmark["longitude"], landmark["latitude"]),
                'yellow',
                10
            )
            m.add_marker(marker)
    
    # Render and save
    image = m.render()
    image.save(output_file)
    print(f"Map saved to: {output_file}")
    return output_file


def build_api_request(positions, center=None, width=800, height=600, zoom=13):
    """
    Build the JSON request body that would be sent to the BikeMap API.
    This shows what the API call would look like.
    """
    if center is None:
        center = calculate_center(positions)
    
    request_body = {
        "center": center,
        "width": width,
        "height": height,
        "zoom": zoom,
        "markers": [
            {
                "color": "green",
                "label": "Start",
                "coord": positions[0] if positions else {"lat": 0, "lon": 0}
            },
            {
                "color": "red", 
                "label": "End",
                "coord": positions[-1] if positions else {"lat": 0, "lon": 0}
            }
        ],
        "paths": [
            {
                "color": "blue",
                "positions": positions
            }
        ]
    }
    
    return request_body


def main():
    print("=" * 60)
    print("BikeMap Practice Solution")
    print("=" * 60)
    
    # Step 1: Load the ride data
    print("\n1. Loading ride data...")
    ride_data = load_ride_data("ride-simple.json")
    print(f"   Loaded GeoJSON with {len(ride_data.get('features', []))} feature(s)")
    
    # Step 2: Extract coordinates
    print("\n2. Extracting coordinates...")
    positions = extract_coordinates(ride_data)
    print(f"   Found {len(positions)} coordinate points")
    print(f"   First point: {positions[0]}")
    print(f"   Last point: {positions[-1]}")
    
    # Step 3: Calculate center and bounds
    print("\n3. Calculating center and bounds...")
    center = calculate_center(positions)
    bounds = calculate_bounds(positions)
    print(f"   Center: lat={center['lat']:.5f}, lon={center['lon']:.5f}")
    print(f"   Bounds: lat=[{bounds['min_lat']:.5f}, {bounds['max_lat']:.5f}]")
    print(f"           lon=[{bounds['min_lon']:.5f}, {bounds['max_lon']:.5f}]")
    
    # Step 4: Load landmarks
    print("\n4. Loading landmarks...")
    landmarks = load_landmarks()
    print(f"   Found {len(landmarks.get('landmarks', []))} landmarks")
    for lm in landmarks.get("landmarks", [])[:3]:
        print(f"   - {lm['place']}")
    print("   ...")
    
    # Step 5: Build API request (for reference)
    print("\n5. Building API request body...")
    api_request = build_api_request(positions, center)
    print(f"   Request body preview:")
    print(f"   - center: {api_request['center']}")
    print(f"   - size: {api_request['width']}x{api_request['height']}")
    print(f"   - markers: {len(api_request['markers'])}")
    print(f"   - path points: {len(api_request['paths'][0]['positions'])}")
    
    # Save the API request for reference
    api_request_file = os.path.join(SCRIPT_DIR, "api_request.json")
    with open(api_request_file, 'w') as f:
        json.dump(api_request, f, indent=2)
    print(f"   Saved full request to: api_request.json")
    
    # Step 6: Render the map locally
    print("\n6. Rendering map locally...")
    output_file = os.path.join(SCRIPT_DIR, "bikemap_output.png")
    render_map_local(positions, landmarks, output_file)
    
    print("\n" + "=" * 60)
    print("Done! Open bikemap_output.png to see your map.")
    print("=" * 60)
    
    # Open the image (macOS)
    import subprocess
    try:
        subprocess.run(["open", output_file], check=False)
    except:
        pass


if __name__ == "__main__":
    main()


