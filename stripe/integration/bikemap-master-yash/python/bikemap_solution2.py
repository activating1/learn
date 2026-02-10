import json
import os
import io
import staticmap

CURR_DIR = os.path.dirname(os.path.abspath(__file__))

# Color mapping (same as the real API)
COLORS = {
    'black': '#000000',
    'brown': '#8B4513',
    'green': '#008000',
    'purple': '#800080',
    'yellow': '#FFFF00',
    'blue': '#0000FF',
    'gray': '#808080',
    'orange': '#FFA500',
    'red': '#FF0000',
    'white': '#FFFFFF',
}


def render_map_local(request_json):
    """
    Mimics the Stripe BikeMap API.
    
    Takes JSON input (dict) and returns PNG bytes (like response.content).
    
    Args:
        request_json: dict with keys: center, width, height, zoom, markers, paths
        
    Returns:
        bytes: PNG image data (use like response.content)
    
    Example:
        request = {
            "center": {"lat": 47.579, "lon": -122.31},
            "width": 400,
            "height": 600,
            "zoom": 13,
            "markers": [...],
            "paths": [...]
        }
        content = render_map_local(request)
        with open("output.png", "wb") as f:
            f.write(content)
    """
    # Extract parameters
    width = request_json.get("width", 800)
    height = request_json.get("height", 600)
    zoom = request_json.get("zoom", 13)
    center = request_json.get("center", {})
    
    # Create the map
    m = staticmap.StaticMap(width, height)
    
    # Add paths
    for path_data in request_json.get("paths", []):
        color = path_data.get("color", "red")
        color_hex = COLORS.get(color.lower(), color)
        positions = path_data.get("positions", [])
        if len(positions) >= 2:
            coords = [(p["lon"], p["lat"]) for p in positions]
            line = staticmap.Line(coords, color_hex, 3)
            m.add_line(line)
    
    # Add markers
    for marker_data in request_json.get("markers", []):
        color = marker_data.get("color", "red")
        color_hex = COLORS.get(color.lower(), color)
        coord = marker_data.get("coord", {})
        if coord and "lat" in coord and "lon" in coord:
            marker = staticmap.CircleMarker(
                (coord["lon"], coord["lat"]),
                color_hex,
                12
            )
            m.add_marker(marker)
    
    # Render the map
    if center and center.get("lat") and center.get("lon"):
        image = m.render(zoom, (center["lon"], center["lat"]))
    else:
        image = m.render(zoom)
    
    # Convert to bytes (like response.content)
    buf = io.BytesIO()
    image.save(buf, format='PNG')
    buf.seek(0)
    
    return buf.read()  # Returns bytes, just like response.content


class RequestBuilder:
    def __init__(self, filename):
        self.filename = filename
        self.ride_data = self.load_ride_data()

    def load_ride_data(self):
        with open(os.path.join(CURR_DIR, self.filename), 'r') as f:
            return json.loads(f.read())

    @property
    def coordinates(self):
        return self.ride_data["features"][0]["geometry"]["coordinates"]

    @property
    def positions(self):
        """Transform GeoJSON [lon, lat] to API format {"lat": ..., "lon": ...}"""
        return [
            {"lat": coord[1], "lon": coord[0]}  # GeoJSON is [lon, lat], API needs {"lat", "lon"}
            for coord in self.coordinates
        ]

    @property
    def center(self):  # Fixed: API expects "center" not "centre"
        return {
            "lat": sum(coord[1] for coord in self.coordinates) / len(self.coordinates),
            "lon": sum(coord[0] for coord in self.coordinates) / len(self.coordinates),  # Fixed: "lon" not "lan"
        }

    def prepare_request(self):
        positions = self.positions  # Use transformed format
        return {
            "center": self.center,  # Fixed: "center" not "centre"
            "width": 400,
            "height": 600,
            "zoom": 13,
            "markers": [
                {
                    "color": "green",
                    "label": "Start",
                    "coord": positions[0]  # Fixed: use {"lat", "lon"} format
                },
                {
                    "color": "red",
                    "label": "End",
                    "coord": positions[-1]  # Fixed: use {"lat", "lon"} format
                }
            ],
            "paths": [
                {
                    "color": "purple",
                    "positions": positions  # Fixed: use [{"lat", "lon"}, ...] format
                },
            ]
        }


def generate_image():
    # Build the request JSON
    request_json = RequestBuilder(filename="ride-simple.json").prepare_request()
    
    # Use render_map_local exactly like you would use requests.post()
    # In real interview: response = requests.post(url, json=request_json)
    #                    content = response.content
    # Here:             content = render_map_local(request_json)
    content = render_map_local(request_json)
    
    # Save the image (same as with response.content)
    with open(os.path.join(CURR_DIR, "bikemap_output2.png"), 'wb') as f:
        f.write(content)
    
    print("Map saved to bikemap_output2.png")


if __name__ == "__main__":
    generate_image()

