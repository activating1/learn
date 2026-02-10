import json
import os, io
import requests
import staticmap

CURR_DIR = os.path.dirname(os.path.abspath(__file__))
CURR_DIR = os.path.dirname(CURR_DIR)


COLORS = {
    'black': '#000000', 'brown': '#8B4513', 'green': '#008000',
    'purple': '#800080', 'yellow': '#FFFF00', 'blue': '#0000FF',
    'gray': '#808080', 'orange': '#FFA500', 'red': '#FF0000', 'white': '#FFFFFF',
}



class RideDataParser:
    def __init__(self, file_name):
        self.file_name = file_name

        self.raw_data = self.load_json_data()

    def load_json_data(self):
        with open(os.path.join(CURR_DIR, self.file_name), 'r') as f:
            return json.loads(f.read())

    def get_coordinates(self):
        coordinates = self.raw_data["features"][0]["geometry"]["coordinates"]
        return coordinates


class RequestBuilder:
    def __init__(self, file_name):
        self.parser = RideDataParser(file_name=file_name)
        self.coordinates = self.parser.get_coordinates()

    def get_static_details(self):
        return {
            "width": 400,
            "height": 600,
            "zoom": 13,
        }

    def compute_centre(self):
        return {
            "lat": sum([coordinate[1] for coordinate in self.coordinates])/len(self.coordinates),
            "lon": sum([coordinate[0] for coordinate in self.coordinates])/len(self.coordinates)
        }

    def get_markers(self):
        return [
            {
              "color": "blue",
              "label": "Chief Sealth Trail",
              "coord": {
                "lat": self.coordinates[0][1],
                "lon": self.coordinates[0][0],
              }
            },
            {
              "color": "yellow",
              "coord": {
                "lat": self.coordinates[-1][1],
                "lon": self.coordinates[-1][0],
              }
            }
          ]

    def parse_position(self, coordinates):
        return [
            {
                "lat": coordinate[1],
                "lon": coordinate[0],
            } for coordinate in coordinates
        ]

    def get_positions(self):
        return [
            {
                "color": "purple",
                "positions": self.parse_position(self.coordinates)
            }
        ]

    def find_local_maxima(self, window_size):
        altitudes = [(index, item[2]) for index, item in enumerate(self.coordinates) if len(item)>2]
        local_maximas = []
        half = window_size//2
        for index in range(half, len(altitudes)-half):
            maxima_left = max([item[1] for item in altitudes[index-half:index]])
            maxima_right = max([item[1] for item in altitudes[index+1:index+half]])
            if altitudes[index][1] > max(maxima_left, maxima_right):
                local_maximas.append(
                    {
                        "lat": self.coordinates[index][1],
                        "lon": self.coordinates[index][0],
                    }
                )
        return local_maximas

    def build_altitude_markers(self):
        local_maximas = self.find_local_maxima(10)
        markers = []
        for index, maxima in enumerate(local_maximas):
            markers.append(
                {
                    "color": "blue",
                    "label": f"Maxima {index}",
                    "coord": maxima
                }
            )
        return markers

    def build_request(self):
        return {
            "centre": self.compute_centre(),
            **self.get_static_details(),
            "markers": self.get_markers(),
            "paths": self.get_positions()
        }

    def build_altitude_request(self):
        final_markers = self.get_markers()
        final_markers.extend(self.build_altitude_markers())

        return {
            "centre": self.compute_centre(),
            **self.get_static_details(),
            "markers": final_markers,
            "paths": self.get_positions()
        }

class MapClient:
    def __init__(self, file_name):
        self.request_builder = RequestBuilder(file_name=file_name)
        self.request = self.request_builder.build_altitude_request()

    def render(self, request: dict) -> bytes:
        """Render request to PNG bytes."""
        m = staticmap.StaticMap(request.get("width", 400), request.get("height", 600))

        # Add paths
        for path in request.get("paths", []):
            color = COLORS.get(path["color"], path["color"])
            coords = [(p["lon"], p["lat"]) for p in path["positions"]]
            if len(coords) >= 2:
                m.add_line(staticmap.Line(coords, color, 3))

        # Add markers
        for marker in request.get("markers", []):
            color = COLORS.get(marker["color"], marker["color"])
            coord = marker["coord"]
            m.add_marker(staticmap.CircleMarker((coord["lon"], coord["lat"]), color, 12))

        # Render
        center = request.get("center", {})
        zoom = request.get("zoom", 13)
        if center:
            image = m.render(zoom, (center["lon"], center["lat"]))
        else:
            image = m.render(zoom)

        buf = io.BytesIO()
        image.save(buf, format='PNG')
        return buf.getvalue()

    def save(self, filename: str) -> str:
        """Render and save to file."""
        content = self.render(self.request)
        path = os.path.join(filename)
        with open(path, 'wb') as f:
            f.write(content)
        return path


print(RideDataParser("ride-simple.json").get_coordinates())

MapClient("ride-altitude-timestamp-name.json").save("Nikhil2.png")