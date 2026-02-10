"""
BikeMap Interview Solution - Lean OOP, works directly with JSON
Time-efficient: ~45-60 min to write in interview
"""
import json
import os
import io
import math
from datetime import datetime
from typing import List, Dict, Any

import staticmap

CURR_DIR = os.path.dirname(os.path.abspath(__file__))
PARENT_DIR = os.path.dirname(CURR_DIR)

COLORS = {
    'black': '#000000', 'brown': '#8B4513', 'green': '#008000',
    'purple': '#800080', 'yellow': '#FFFF00', 'blue': '#0000FF',
    'gray': '#808080', 'orange': '#FFA500', 'red': '#FF0000', 'white': '#FFFFFF',
}


# ============================================================================
# REQUEST BUILDER - Works directly with JSON
# ============================================================================

class RequestBuilder:
    """Builds map requests from GeoJSON ride data."""
    
    def __init__(self, filename: str):
        self.filename = filename
        self.raw_coords = self._load_coordinates()
    
    def _load_coordinates(self) -> List[List]:
        """Load raw coordinate arrays from GeoJSON."""
        filepath = os.path.join(PARENT_DIR, self.filename)
        with open(filepath) as f:
            data = json.load(f)
        return data["features"][0]["geometry"]["coordinates"]
    
    def get_first_n(self, n: int = 10) -> List[List]:
        """Part 1: Get first N coordinates."""
        return self.raw_coords[:n]
    
    def _to_position(self, coord: List) -> Dict:
        """Convert [lon, lat, ...] to {"lat": ..., "lon": ...}."""
        return {"lat": coord[1], "lon": coord[0]}
    
    def _get_center(self) -> Dict:
        """Calculate center of all coordinates."""
        avg_lat = sum(c[1] for c in self.raw_coords) / len(self.raw_coords)
        avg_lon = sum(c[0] for c in self.raw_coords) / len(self.raw_coords)
        return {"lat": avg_lat, "lon": avg_lon}
    
    def build_basic_request(self) -> Dict:
        """Part 2 & 3: Basic map with path."""
        positions = [self._to_position(c) for c in self.raw_coords]
        return {
            "center": self._get_center(),
            "width": 400, "height": 600, "zoom": 13,
            "markers": [
                {"color": "green", "label": "Start", "coord": positions[0]},
                {"color": "red", "label": "End", "coord": positions[-1]},
            ],
            "paths": [{"color": "purple", "positions": positions}]
        }
    
    def build_altitude_request(self, window_size: int = 10) -> Dict:
        """Part 4: Map with local altitude maxima marked."""
        positions = [self._to_position(c) for c in self.raw_coords]
        local_maxima = self._find_local_maxima(window_size)
        
        markers = [
            {"color": "green", "label": "Start", "coord": positions[0]},
            {"color": "red", "label": "End", "coord": positions[-1]},
        ]
        
        # Add blue markers at altitude peaks
        for idx, alt in local_maxima:
            markers.append({
                "color": "blue",
                "label": f"Peak {alt:.0f}m",
                "coord": positions[idx]
            })
        
        return {
            "center": self._get_center(),
            "width": 400, "height": 600, "zoom": 13,
            "markers": markers,
            "paths": [{"color": "purple", "positions": positions}]
        }
    
    def _find_local_maxima(self, window_size: int) -> List[tuple]:
        """Find local maxima in altitude. Returns [(index, altitude), ...]."""
        # Only coords with altitude (index 2)
        coords_with_alt = [(i, c[2]) for i, c in enumerate(self.raw_coords) if len(c) > 2]
        
        maxima = []
        half = window_size // 2
        
        for i in range(half, len(coords_with_alt) - half):
            idx, alt = coords_with_alt[i]
            window = [coords_with_alt[j][1] for j in range(i - half, i + half + 1)]
            
            # Check if it's the max in window AND higher than neighbors
            if alt == max(window):
                prev_alt = coords_with_alt[i - 1][1]
                next_alt = coords_with_alt[i + 1][1]
                if alt > prev_alt and alt > next_alt:
                    maxima.append((idx, alt))
        
        return maxima
    
    def build_speed_request(self) -> Dict:
        """Part 5: Map with speed-colored paths."""
        segments = self._calculate_speeds()
        paths = self._group_by_speed(segments)
        
        positions = [self._to_position(c) for c in self.raw_coords]
        
        # Find max speed segment for marker
        max_seg = max(segments, key=lambda x: x[2]) if segments else None
        
        markers = [
            {"color": "green", "label": "Start", "coord": positions[0]},
            {"color": "red", "label": "End", "coord": positions[-1]},
        ]
        
        if max_seg:
            markers.append({
                "color": "orange",
                "label": f"Max: {max_seg[2]:.1f} km/h",
                "coord": self._to_position(self.raw_coords[max_seg[1]])
            })
        
        return {
            "center": self._get_center(),
            "width": 400, "height": 600, "zoom": 13,
            "markers": markers,
            "paths": paths
        }
    
    def _calculate_speeds(self) -> List[tuple]:
        """Calculate speed between consecutive points. Returns [(start_idx, end_idx, speed_kmh), ...]."""
        segments = []
        
        for i in range(len(self.raw_coords) - 1):
            c1, c2 = self.raw_coords[i], self.raw_coords[i + 1]
            
            # Need timestamps (index 3)
            if len(c1) > 3 and len(c2) > 3 and c1[3] and c2[3]:
                dist = self._haversine(c1[1], c1[0], c2[1], c2[0])
                t1 = datetime.fromisoformat(c1[3].replace('Z', '+00:00'))
                t2 = datetime.fromisoformat(c2[3].replace('Z', '+00:00'))
                time_sec = (t2 - t1).total_seconds()
                
                if time_sec > 0:
                    speed_kmh = (dist / 1000) / (time_sec / 3600)
                    segments.append((i, i + 1, speed_kmh))
        
        return segments
    
    def _haversine(self, lat1, lon1, lat2, lon2) -> float:
        """Distance in meters between two points."""
        R = 6371000
        dlat = math.radians(lat2 - lat1)
        dlon = math.radians(lon2 - lon1)
        a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    
    def _speed_to_color(self, speed: float) -> str:
        """Map speed to color."""
        if speed < 10: return "green"
        if speed < 20: return "yellow"
        if speed < 30: return "orange"
        return "red"
    
    def _group_by_speed(self, segments: List[tuple]) -> List[Dict]:
        """Group consecutive segments by speed category into paths."""
        if not segments:
            return [{"color": "gray", "positions": [self._to_position(c) for c in self.raw_coords]}]
        
        paths = []
        current_color = self._speed_to_color(segments[0][2])
        current_positions = [self._to_position(self.raw_coords[segments[0][0]])]
        
        for start_idx, end_idx, speed in segments:
            color = self._speed_to_color(speed)
            
            if color != current_color:
                # Save current path and start new one
                current_positions.append(self._to_position(self.raw_coords[start_idx]))
                if len(current_positions) >= 2:
                    paths.append({"color": current_color, "positions": current_positions})
                current_positions = [self._to_position(self.raw_coords[start_idx])]
                current_color = color
            
            current_positions.append(self._to_position(self.raw_coords[end_idx]))
        
        # Add last path
        if len(current_positions) >= 2:
            paths.append({"color": current_color, "positions": current_positions})
        
        return paths
    
    def get_speed_stats(self) -> Dict:
        """Get speed statistics."""
        segments = self._calculate_speeds()
        speeds = [s[2] for s in segments if s[2] > 0]
        if not speeds:
            return {"avg": 0, "max": 0, "min": 0}
        return {"avg": sum(speeds)/len(speeds), "max": max(speeds), "min": min(speeds)}


# ============================================================================
# MAP RENDERER - Executes requests
# ============================================================================

class MapRenderer:
    """Renders map requests to PNG images."""
    
    def __init__(self, output_dir: str = CURR_DIR):
        self.output_dir = output_dir
    
    def render(self, request: Dict) -> bytes:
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
    
    def save(self, request: Dict, filename: str) -> str:
        """Render and save to file."""
        content = self.render(request)
        path = os.path.join(self.output_dir, filename)
        with open(path, 'wb') as f:
            f.write(content)
        return path


# ============================================================================
# MAIN SOLUTION
# ============================================================================

def main():
    renderer = MapRenderer()
    
    # PART 1: Read and print first 10 coordinates
    print("=" * 50)
    print("PART 1: First 10 Coordinates")
    print("=" * 50)
    builder = RequestBuilder("ride-altitude-timestamp-name.json")
    for i, coord in enumerate(builder.get_first_n(10), 1):
        lat, lon = coord[1], coord[0]
        alt = coord[2] if len(coord) > 2 else "N/A"
        name = coord[4] if len(coord) > 4 else ""
        print(f"{i:2}. ({lat:.5f}, {lon:.5f}) alt={alt}m {name}")
    
    # PART 2 & 3: Basic map with path
    print("\n" + "=" * 50)
    print("PART 2/3: Basic Map with Path")
    print("=" * 50)
    builder = RequestBuilder("ride-simple.json")
    request = builder.build_basic_request()
    path = renderer.save(request, "interview_part2_3.png")
    print(f"Saved to: {path}")
    
    # PART 4: Altitude peaks
    print("\n" + "=" * 50)
    print("PART 4: Altitude Peaks")
    print("=" * 50)
    builder = RequestBuilder("ride-altitude-timestamp-name.json")
    request = builder.build_altitude_request(window_size=10)
    path = renderer.save(request, "interview_part4.png")
    print(f"Found {len(request['markers']) - 2} altitude peaks")
    print(f"Saved to: {path}")
    
    # PART 5: Speed analysis
    print("\n" + "=" * 50)
    print("PART 5: Speed-Colored Paths")
    print("=" * 50)
    request = builder.build_speed_request()
    stats = builder.get_speed_stats()
    print(f"Avg: {stats['avg']:.1f} km/h | Max: {stats['max']:.1f} km/h | Min: {stats['min']:.1f} km/h")
    print("Legend: GREEN (<10) | YELLOW (10-20) | ORANGE (20-30) | RED (30+)")
    path = renderer.save(request, "interview_part5.png")
    print(f"Saved to: {path}")
    
    print("\n✓ All parts complete!")


if __name__ == "__main__":
    main()




