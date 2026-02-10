"""
BikeMap Solution - Clean OOP Implementation
Solves all 5 parts of the bikemap problem in a modular, scalable way.
"""
import json
import os
import io
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional, Tuple
from enum import Enum

import staticmap


# ============================================================================
# CONSTANTS & CONFIGURATION
# ============================================================================

CURR_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(CURR_DIR)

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


class SpeedCategory(Enum):
    """Speed categories for color-coded path visualization."""
    SLOW = ("green", 0, 10)      # 0-10 km/h
    MEDIUM = ("yellow", 10, 20)  # 10-20 km/h
    FAST = ("orange", 20, 30)    # 20-30 km/h
    VERY_FAST = ("red", 30, float('inf'))  # 30+ km/h
    
    @property
    def color(self) -> str:
        return self.value[0]
    
    @property
    def min_speed(self) -> float:
        return self.value[1]
    
    @property
    def max_speed(self) -> float:
        return self.value[2]
    
    @classmethod
    def from_speed(cls, speed_kmh: float) -> 'SpeedCategory':
        """Get the category for a given speed."""
        for category in cls:
            if category.min_speed <= speed_kmh < category.max_speed:
                return category
        return cls.VERY_FAST


# ============================================================================
# DATA MODELS
# ============================================================================

@dataclass
class Coordinate:
    """Represents a single coordinate point with optional metadata."""
    lon: float
    lat: float
    altitude: Optional[float] = None
    timestamp: Optional[datetime] = None
    name: Optional[str] = None
    
    @classmethod
    def from_geojson(cls, coord: list) -> 'Coordinate':
        """Create Coordinate from GeoJSON format [lon, lat, alt?, ts?, name?]."""
        lon, lat = coord[0], coord[1]
        altitude = coord[2] if len(coord) > 2 else None
        timestamp = None
        name = None
        
        if len(coord) > 3 and coord[3]:
            try:
                timestamp = datetime.fromisoformat(coord[3].replace('Z', '+00:00'))
            except (ValueError, AttributeError):
                pass
        
        if len(coord) > 4:
            name = coord[4]
            
        return cls(lon=lon, lat=lat, altitude=altitude, timestamp=timestamp, name=name)
    
    def to_api_format(self) -> dict:
        """Convert to API format {"lat": ..., "lon": ...}."""
        return {"lat": self.lat, "lon": self.lon}
    
    def distance_to(self, other: 'Coordinate') -> float:
        """Calculate distance to another coordinate using Haversine formula (meters)."""
        R = 6371000  # Earth radius in meters
        
        lat1, lat2 = math.radians(self.lat), math.radians(other.lat)
        dlat = math.radians(other.lat - self.lat)
        dlon = math.radians(other.lon - self.lon)
        
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
        
        return R * c
    
    def __str__(self) -> str:
        parts = [f"({self.lat:.5f}, {self.lon:.5f})"]
        if self.altitude is not None:
            parts.append(f"alt={self.altitude:.1f}m")
        if self.name:
            parts.append(f'"{self.name}"')
        return " ".join(parts)


@dataclass
class Marker:
    """Represents a map marker."""
    coord: Coordinate
    color: str = "red"
    label: Optional[str] = None
    
    def to_api_format(self) -> dict:
        result = {"coord": self.coord.to_api_format(), "color": self.color}
        if self.label:
            result["label"] = self.label
        return result


@dataclass
class Path:
    """Represents a path on the map."""
    positions: List[Coordinate]
    color: str = "red"
    
    def to_api_format(self) -> dict:
        return {
            "color": self.color,
            "positions": [p.to_api_format() for p in self.positions]
        }


@dataclass
class MapRequest:
    """Represents a complete map request."""
    center: Coordinate
    width: int = 400
    height: int = 600
    zoom: int = 13
    markers: List[Marker] = field(default_factory=list)
    paths: List[Path] = field(default_factory=list)
    
    def to_api_format(self) -> dict:
        return {
            "center": self.center.to_api_format(),
            "width": self.width,
            "height": self.height,
            "zoom": self.zoom,
            "markers": [m.to_api_format() for m in self.markers],
            "paths": [p.to_api_format() for p in self.paths]
        }


# ============================================================================
# DATA LOADER
# ============================================================================

class RideDataLoader:
    """Loads and parses ride data from GeoJSON files."""
    
    def __init__(self, filename: str):
        self.filename = filename
        self._raw_data = None
        self._coordinates: List[Coordinate] = []
    
    def load(self) -> 'RideDataLoader':
        """Load the JSON file."""
        filepath = os.path.join(PARENT_DIR, self.filename)
        with open(filepath, 'r') as f:
            self._raw_data = json.load(f)
        self._parse_coordinates()
        return self
    
    def _parse_coordinates(self):
        """Parse raw GeoJSON coordinates into Coordinate objects."""
        raw_coords = self._raw_data["features"][0]["geometry"]["coordinates"]
        self._coordinates = [Coordinate.from_geojson(c) for c in raw_coords]
    
    @property
    def coordinates(self) -> List[Coordinate]:
        return self._coordinates
    
    def get_first_n(self, n: int) -> List[Coordinate]:
        """Get first N coordinates."""
        return self._coordinates[:n]
    
    def get_center(self) -> Coordinate:
        """Calculate center point of all coordinates."""
        if not self._coordinates:
            raise ValueError("No coordinates loaded")
        avg_lat = sum(c.lat for c in self._coordinates) / len(self._coordinates)
        avg_lon = sum(c.lon for c in self._coordinates) / len(self._coordinates)
        return Coordinate(lon=avg_lon, lat=avg_lat)


# ============================================================================
# REQUEST BUILDER (Strategy Pattern)
# ============================================================================

class RequestBuilder(ABC):
    """Abstract base class for building map requests."""
    
    @abstractmethod
    def build(self) -> MapRequest:
        """Build and return a MapRequest."""
        pass


class BasicRequestBuilder(RequestBuilder):
    """Builds a basic request with start/end markers and a simple path."""
    
    def __init__(self, coordinates: List[Coordinate], path_color: str = "purple"):
        self.coordinates = coordinates
        self.path_color = path_color
    
    def build(self) -> MapRequest:
        center = self._calculate_center()
        
        markers = [
            Marker(coord=self.coordinates[0], color="green", label="Start"),
            Marker(coord=self.coordinates[-1], color="red", label="End"),
        ]
        
        paths = [Path(positions=self.coordinates, color=self.path_color)]
        
        return MapRequest(center=center, markers=markers, paths=paths)
    
    def _calculate_center(self) -> Coordinate:
        avg_lat = sum(c.lat for c in self.coordinates) / len(self.coordinates)
        avg_lon = sum(c.lon for c in self.coordinates) / len(self.coordinates)
        return Coordinate(lon=avg_lon, lat=avg_lat)


class AltitudeRequestBuilder(RequestBuilder):
    """Builds a request highlighting local altitude maxima."""
    
    def __init__(self, coordinates: List[Coordinate], window_size: int = 5):
        self.coordinates = coordinates
        self.window_size = window_size
    
    def build(self) -> MapRequest:
        center = self._calculate_center()
        local_maxima = self._find_local_maxima()
        
        # Base path in purple
        paths = [Path(positions=self.coordinates, color="purple")]
        
        # Markers for start, end, and local maxima
        markers = [
            Marker(coord=self.coordinates[0], color="green", label="Start"),
            Marker(coord=self.coordinates[-1], color="red", label="End"),
        ]
        
        # Add markers for local altitude maxima
        for idx, coord in local_maxima:
            markers.append(Marker(
                coord=coord, 
                color="blue", 
                label=f"Peak {coord.altitude:.0f}m"
            ))
        
        return MapRequest(center=center, markers=markers, paths=paths)
    
    def _calculate_center(self) -> Coordinate:
        avg_lat = sum(c.lat for c in self.coordinates) / len(self.coordinates)
        avg_lon = sum(c.lon for c in self.coordinates) / len(self.coordinates)
        return Coordinate(lon=avg_lon, lat=avg_lat)
    
    def _find_local_maxima(self) -> List[Tuple[int, Coordinate]]:
        """Find local maxima in altitude data using a sliding window."""
        maxima = []
        coords_with_alt = [(i, c) for i, c in enumerate(self.coordinates) if c.altitude is not None]
        
        if len(coords_with_alt) < 3:
            return maxima
        
        half_window = self.window_size // 2
        
        for i, (idx, coord) in enumerate(coords_with_alt):
            # Get window around current point
            start = max(0, i - half_window)
            end = min(len(coords_with_alt), i + half_window + 1)
            
            window_altitudes = [coords_with_alt[j][1].altitude for j in range(start, end)]
            
            # Check if current point is the maximum in its window
            if coord.altitude == max(window_altitudes):
                # Also check it's not at the boundary
                if i > half_window and i < len(coords_with_alt) - half_window:
                    # Ensure it's a true local maximum (higher than neighbors)
                    if (coords_with_alt[i-1][1].altitude < coord.altitude and 
                        coords_with_alt[i+1][1].altitude < coord.altitude):
                        maxima.append((idx, coord))
        
        return maxima
    
    def get_local_maxima_info(self) -> List[Tuple[int, Coordinate]]:
        """Public method to get local maxima info for external use."""
        return self._find_local_maxima()


class SpeedRequestBuilder(RequestBuilder):
    """Builds a request with speed-based color coding."""
    
    def __init__(self, coordinates: List[Coordinate]):
        self.coordinates = coordinates
        self._segments: List[Tuple[Coordinate, Coordinate, float]] = []
    
    def build(self) -> MapRequest:
        center = self._calculate_center()
        self._calculate_speeds()
        
        # Group consecutive segments by speed category
        paths = self._create_colored_paths()
        
        markers = [
            Marker(coord=self.coordinates[0], color="green", label="Start"),
            Marker(coord=self.coordinates[-1], color="red", label="End"),
        ]
        
        # Add markers for speed statistics
        stats = self.get_speed_stats()
        if stats["max_speed_coord"]:
            markers.append(Marker(
                coord=stats["max_speed_coord"],
                color="orange",
                label=f"Max: {stats['max_speed']:.1f} km/h"
            ))
        
        return MapRequest(center=center, markers=markers, paths=paths)
    
    def _calculate_center(self) -> Coordinate:
        avg_lat = sum(c.lat for c in self.coordinates) / len(self.coordinates)
        avg_lon = sum(c.lon for c in self.coordinates) / len(self.coordinates)
        return Coordinate(lon=avg_lon, lat=avg_lat)
    
    def _calculate_speeds(self):
        """Calculate speed for each segment between consecutive points."""
        self._segments = []
        
        for i in range(len(self.coordinates) - 1):
            c1, c2 = self.coordinates[i], self.coordinates[i + 1]
            
            if c1.timestamp and c2.timestamp:
                distance_m = c1.distance_to(c2)
                time_diff = (c2.timestamp - c1.timestamp).total_seconds()
                
                if time_diff > 0:
                    speed_kmh = (distance_m / 1000) / (time_diff / 3600)
                else:
                    speed_kmh = 0
            else:
                speed_kmh = 0
                
            self._segments.append((c1, c2, speed_kmh))
    
    def _create_colored_paths(self) -> List[Path]:
        """Create paths grouped by speed category for color coding."""
        if not self._segments:
            return [Path(positions=self.coordinates, color="gray")]
        
        paths = []
        current_positions = [self._segments[0][0]]
        current_category = SpeedCategory.from_speed(self._segments[0][2])
        
        for c1, c2, speed in self._segments:
            category = SpeedCategory.from_speed(speed)
            
            if category != current_category:
                # End current path and start new one
                current_positions.append(c1)
                if len(current_positions) >= 2:
                    paths.append(Path(positions=current_positions, color=current_category.color))
                current_positions = [c1]
                current_category = category
            
            current_positions.append(c2)
        
        # Add the last path
        if len(current_positions) >= 2:
            paths.append(Path(positions=current_positions, color=current_category.color))
        
        return paths
    
    def get_speed_stats(self) -> dict:
        """Get speed statistics for the ride."""
        if not self._segments:
            self._calculate_speeds()
        
        if not self._segments:
            return {"avg_speed": 0, "max_speed": 0, "min_speed": 0, "max_speed_coord": None}
        
        speeds = [s[2] for s in self._segments if s[2] > 0]
        
        if not speeds:
            return {"avg_speed": 0, "max_speed": 0, "min_speed": 0, "max_speed_coord": None}
        
        max_segment = max(self._segments, key=lambda x: x[2])
        
        return {
            "avg_speed": sum(speeds) / len(speeds),
            "max_speed": max(speeds),
            "min_speed": min(speeds),
            "max_speed_coord": max_segment[1]  # End point of fastest segment
        }


# ============================================================================
# REQUEST EXECUTOR
# ============================================================================

class MapRenderer:
    """Executes map requests and renders images."""
    
    def __init__(self, output_dir: str = None):
        self.output_dir = output_dir or CURR_DIR
    
    def render(self, request: MapRequest) -> bytes:
        """Render a map request to PNG bytes."""
        request_json = request.to_api_format()
        return self._render_local(request_json)
    
    def render_and_save(self, request: MapRequest, filename: str) -> str:
        """Render and save to file. Returns the output path."""
        content = self.render(request)
        output_path = os.path.join(self.output_dir, filename)
        
        with open(output_path, 'wb') as f:
            f.write(content)
        
        return output_path
    
    def _render_local(self, request_json: dict) -> bytes:
        """Local rendering using staticmap library."""
        width = request_json.get("width", 800)
        height = request_json.get("height", 600)
        zoom = request_json.get("zoom", 13)
        center = request_json.get("center", {})
        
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
        
        # Convert to bytes
        buf = io.BytesIO()
        image.save(buf, format='PNG')
        buf.seek(0)
        
        return buf.read()


# ============================================================================
# MAIN SOLUTION CLASS
# ============================================================================

class BikeMapSolution:
    """Main class orchestrating all parts of the solution."""
    
    def __init__(self):
        self.renderer = MapRenderer()
        self.loader: Optional[RideDataLoader] = None
    
    def part1_read_coordinates(self, filename: str = "ride-altitude-timestamp-name.json", n: int = 10):
        """Part 1: Read JSON and print first N coordinates."""
        print("=" * 60)
        print("PART 1: Read and Print First 10 Coordinates")
        print("=" * 60)
        
        self.loader = RideDataLoader(filename).load()
        first_n = self.loader.get_first_n(n)
        
        print(f"\nLoaded {len(self.loader.coordinates)} total coordinates from {filename}")
        print(f"\nFirst {n} coordinates:")
        print("-" * 60)
        
        for i, coord in enumerate(first_n, 1):
            print(f"{i:2}. {coord}")
        
        return first_n
    
    def part2_basic_map(self, filename: str = "ride-simple.json", output: str = "part2_basic_map.png"):
        """Part 2: Send basic request and save the image."""
        print("\n" + "=" * 60)
        print("PART 2: Generate Basic Map Image")
        print("=" * 60)
        
        loader = RideDataLoader(filename).load()
        builder = BasicRequestBuilder(loader.coordinates)
        request = builder.build()
        
        output_path = self.renderer.render_and_save(request, output)
        print(f"\nMap saved to: {output_path}")
        
        return output_path
    
    def part3_map_with_paths(self, filename: str = "ride-simple.json", output: str = "part3_with_paths.png"):
        """Part 3: Add coordinate paths to the map."""
        print("\n" + "=" * 60)
        print("PART 3: Generate Map with Full Path")
        print("=" * 60)
        
        loader = RideDataLoader(filename).load()
        builder = BasicRequestBuilder(loader.coordinates, path_color="blue")
        request = builder.build()
        
        print(f"\nPath contains {len(loader.coordinates)} coordinates")
        print(f"Start: {loader.coordinates[0]}")
        print(f"End: {loader.coordinates[-1]}")
        
        output_path = self.renderer.render_and_save(request, output)
        print(f"\nMap saved to: {output_path}")
        
        return output_path
    
    def part4_altitude_maxima(self, filename: str = "ride-altitude-timestamp-name.json", 
                               output: str = "part4_altitude_peaks.png", window_size: int = 10):
        """Part 4: Plot local altitude maxima."""
        print("\n" + "=" * 60)
        print("PART 4: Plot Local Altitude Maxima")
        print("=" * 60)
        
        loader = RideDataLoader(filename).load()
        builder = AltitudeRequestBuilder(loader.coordinates, window_size=window_size)
        request = builder.build()
        
        # Print altitude analysis
        local_maxima = builder.get_local_maxima_info()
        print(f"\nFound {len(local_maxima)} local altitude peaks:")
        print("-" * 60)
        
        for idx, coord in local_maxima:
            print(f"  Point {idx}: {coord}")
        
        output_path = self.renderer.render_and_save(request, output)
        print(f"\nMap saved to: {output_path}")
        
        return output_path
    
    def part5_speed_analysis(self, filename: str = "ride-altitude-timestamp-name.json",
                              output: str = "part5_speed_map.png"):
        """Part 5: Calculate speed and plot with different colors."""
        print("\n" + "=" * 60)
        print("PART 5: Speed Analysis with Color-Coded Paths")
        print("=" * 60)
        
        loader = RideDataLoader(filename).load()
        builder = SpeedRequestBuilder(loader.coordinates)
        request = builder.build()
        
        # Print speed statistics
        stats = builder.get_speed_stats()
        print("\nSpeed Statistics:")
        print("-" * 60)
        print(f"  Average Speed: {stats['avg_speed']:.2f} km/h")
        print(f"  Maximum Speed: {stats['max_speed']:.2f} km/h")
        print(f"  Minimum Speed: {stats['min_speed']:.2f} km/h")
        
        print("\nSpeed Color Legend:")
        print("-" * 60)
        for cat in SpeedCategory:
            if cat.max_speed == float('inf'):
                print(f"  {cat.color.upper():8} : {cat.min_speed}+ km/h")
            else:
                print(f"  {cat.color.upper():8} : {cat.min_speed}-{cat.max_speed} km/h")
        
        output_path = self.renderer.render_and_save(request, output)
        print(f"\nMap saved to: {output_path}")
        
        return output_path
    
    def run_all_parts(self):
        """Run all parts of the solution."""
        print("\n" + "#" * 60)
        print("#  BIKEMAP SOLUTION - ALL PARTS")
        print("#" * 60)
        
        self.part1_read_coordinates()
        self.part2_basic_map()
        self.part3_map_with_paths()
        self.part4_altitude_maxima()
        self.part5_speed_analysis()
        
        print("\n" + "#" * 60)
        print("#  ALL PARTS COMPLETED SUCCESSFULLY!")
        print("#" * 60)


# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    solution = BikeMapSolution()
    solution.run_all_parts()




