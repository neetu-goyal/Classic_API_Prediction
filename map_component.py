
import json
import streamlit as st
import streamlit.components.v1 as components


OPENFREEMAP_STYLE = "https://tiles.openfreemap.org/styles/bright"


def render_route_map(route_data, height=560):

    if not route_data or not route_data.get("success"):
        st.warning("Route information is not available.")
        return

    geometry = route_data.get("geometry", {})
    coordinates = geometry.get("coordinates", [])

    if not coordinates or len(coordinates) < 2:
        st.warning("Valid route coordinates are not available.")
        return

    route_json = json.dumps(geometry)
    pickup_json = json.dumps(route_data.get("pickup", "Pickup"))
    drop_json = json.dumps(route_data.get("drop", "Drop"))
    style_json = json.dumps(OPENFREEMAP_STYLE)

    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">

        <link
            href="https://unpkg.com/maplibre-gl@6.22.0/dist/maplibre-gl.css"
            rel="stylesheet"
        />

        <style>
            html, body {{
                margin: 0;
                padding: 0;
                width: 100%;
                height: 100%;
            }}

            #map {{
                width: 100%;
                height: {height}px;
                border-radius: 14px;
            }}

            .map-error {{
                padding: 20px;
                font-family: Arial;
                color: #b91c1c;
            }}
        </style>
    </head>

    <body>

        <div id="map"></div>

        <script type="module">

            import * as maplibregl from
            "https://unpkg.com/maplibre-gl@6.22.0/dist/maplibre-gl.mjs";

            const routeGeometry = {route_json};
            const pickupName = {pickup_json};
            const dropName = {drop_json};
            const mapStyle = {style_json};

            try {{

                const map = new maplibregl.Map({{
                    container: "map",
                    style: mapStyle,
                    center: [73.0243, 26.2389],
                    zoom: 6
                }});

                map.addControl(
                    new maplibregl.NavigationControl(),
                    "top-right"
                );

                map.on("load", function() {{

                    map.addSource("route", {{
                        type: "geojson",
                        data: {{
                            type: "Feature",
                            geometry: routeGeometry,
                            properties: {{}}
                        }}
                    }});

                    map.addLayer({{
                        id: "route-line",
                        type: "line",
                        source: "route",
                        layout: {{
                            "line-cap": "round",
                            "line-join": "round"
                        }},
                        paint: {{
                            "line-color": "#2563eb",
                            "line-width": 5
                        }}
                    }});

                    const coords = routeGeometry.coordinates;

                    const start = coords[0];
                    const end = coords[coords.length - 1];

                    new maplibregl.Marker({{
                        color: "#16a34a"
                    }})
                    .setLngLat(start)
                    .setPopup(
                        new maplibregl.Popup().setText(pickupName)
                    )
                    .addTo(map);

                    new maplibregl.Marker({{
                        color: "#dc2626"
                    }})
                    .setLngLat(end)
                    .setPopup(
                        new maplibregl.Popup().setText(dropName)
                    )
                    .addTo(map);

                    const bounds = new maplibregl.LngLatBounds();

                    coords.forEach(function(point) {{
                        bounds.extend(point);
                    }});

                    map.fitBounds(bounds, {{
                        padding: 65,
                        maxZoom: 15
                    }});

                }});

                map.on("error", function(event) {{
                    console.error("MapLibre error:", event.error);
                }});

            }} catch (error) {{

                document.getElementById("map").innerHTML =
                    '<div class="map-error">Map initialization failed. Check browser console.</div>';

                console.error(error);

            }}

        </script>

    </body>
    </html>
    """

    components.html(
        html_code,
        height=height + 10,
        scrolling=False
    )
