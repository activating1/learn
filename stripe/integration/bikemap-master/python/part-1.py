import json

import requests



def extract_coordinates(filename):

    with open(filename, 'r') as f:

        data = f.read()

        ride_data_json = json.loads(data)

        return ride_data_json['features'][0]['geometry']['coordinates']

def generate_image():

    coordinates = extract_coordinates('ride-simple.json')

    paths = []

    for i in range(0, len(coordinates), 20):

        blue_pos = [{'lat': pos[1], 'lon': pos[0]} for pos in coordinates[i:i+10]]
        brown_pos = [{'lat': pos[1], 'lon': pos[0]} for pos in coordinates[i+10:i+20]]

        paths.append({
            'color': 'blue',
            'positions': blue_pos
        })
        paths.append({
            'color': 'brown',
            'positions': brown_pos
        })


    req_data = {
          "center": {
            "lat": 47.579,
            "lon": -122.31
          },
          "width": 400,
          "height": 600,
          "zoom": 13,
            "paths": paths,
            "markers": [
                {
                    "color": "white",
                    "label": "Start",
                    "coord": {
                        "lat": coordinates[0][1],
                        "lon": coordinates[0][0]
                    }
                },
                {
                    "color": "blue",
                    "label": "Stripe",
                    "coord": {
                        "lat": coordinates[-1][1],
                        "lon": coordinates[-1][0]
                    }
                }
            ],
        }

    response = requests.post(
        url='https://stripe-bikemap.appspot.com/map.png',
        json=req_data

    )

    if response.status_code != 200:
        raise Exception('Failed to generate image')

    with open('bikemap2.png', 'wb') as f:
        f.write(response.content)


# for ind, coord in enumerate(extract_coordinates(filename='ride-simple.json')):
#     print(f'{ind+1}: {coord}')

generate_image()

