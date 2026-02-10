#!/usr/bin/env python3
"""
Mock BikeMap Server - A local replacement for stripe-bikemap.appspot.com

This server mimics the Stripe BikeMap API using staticmap library.
Run with: python mock_server.py
Then use: http://localhost:8080/map.png

Install dependencies:
    pip install flask staticmap pillow
"""

from flask import Flask, request, send_file
import staticmap
import json
import io

app = Flask(__name__)

# Color mapping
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

def get_color(color_name):
    """Convert color name to hex."""
    if not color_name:
        return '#FF0000'  # default red
    if color_name.startswith('0x') or color_name.startswith('#'):
        return color_name.replace('0x', '#')
    return COLORS.get(color_name.lower(), '#FF0000')


@app.route('/map.png', methods=['GET', 'POST'])
def render_map():
    """Render a static map based on query params or JSON body."""
    
    if request.method == 'POST':
        # Parse JSON body
        data = request.get_json(force=True)
    else:
        # Parse query params (GET request)
        center = request.args.get('center', '0,0')
        lat, lon = map(float, center.split(','))
        zoom = int(request.args.get('zoom', 10))
        size = request.args.get('size', '400x400')
        width, height = map(int, size.split('x'))
        data = {
            'center': {'lat': lat, 'lon': lon},
            'zoom': zoom,
            'width': width,
            'height': height
        }
    
    # Extract parameters
    width = data.get('width', 400)
    height = data.get('height', 400)
    zoom = data.get('zoom', 10)
    center = data.get('center', {})
    
    # Create the map
    m = staticmap.StaticMap(width, height)
    
    # Add paths
    for path_data in data.get('paths', []):
        color = get_color(path_data.get('color'))
        positions = path_data.get('positions', [])
        if len(positions) >= 2:
            coords = [(p['lon'], p['lat']) for p in positions]
            line = staticmap.Line(coords, color, 3)
            m.add_line(line)
    
    # Add markers
    for marker_data in data.get('markers', []):
        color = get_color(marker_data.get('color'))
        coord = marker_data.get('coord', {})
        if coord:
            marker = staticmap.CircleMarker(
                (coord['lon'], coord['lat']), 
                color, 
                12
            )
            m.add_marker(marker)
    
    # Render the map
    try:
        if center and center.get('lat') and center.get('lon'):
            image = m.render(zoom, (center['lon'], center['lat']))
        else:
            image = m.render(zoom)
    except Exception as e:
        # Fallback: render without explicit center
        image = m.render()
    
    # Save to bytes buffer
    buf = io.BytesIO()
    image.save(buf, format='PNG')
    buf.seek(0)
    
    return send_file(buf, mimetype='image/png')


@app.route('/')
def index():
    return '''
    <h1>BikeMap Mock Server</h1>
    <p>This server mimics the Stripe BikeMap API.</p>
    <h2>Usage:</h2>
    <ul>
        <li>GET: <a href="/map.png?center=47.6,-122.3&zoom=9&size=800x500">/map.png?center=47.6,-122.3&zoom=9&size=800x500</a></li>
        <li>POST: Send JSON body to /map.png</li>
    </ul>
    <h2>Example curl:</h2>
    <pre>curl --request POST --data-binary "@staticmap_example.json" http://localhost:8080/map.png --output example.png</pre>
    '''


if __name__ == '__main__':
    print("=" * 50)
    print("BikeMap Mock Server")
    print("=" * 50)
    print("Server running at: http://localhost:8080")
    print("")
    print("Test with:")
    print("  curl 'http://localhost:8080/map.png?center=47.6,-122.3&zoom=9&size=400x300' -o test.png")
    print("")
    print("Or POST JSON:")
    print('  curl --request POST --data-binary "@staticmap_example.json" http://localhost:8080/map.png -o example.png')
    print("=" * 50)
    app.run(host='0.0.0.0', port=8080, debug=True)


