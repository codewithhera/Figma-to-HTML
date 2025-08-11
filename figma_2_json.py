import requests
import json
import os
import time
from urllib.request import urlretrieve

# === CONFIG ===
FIGMA_FILE_ID = "FIGMA_FILE_ID" #"EQK8tNlXnnkjyCBO9hWxNr" something like that
ACCESS_TOKEN = "YOUR_ACCESS_TOKEN"
HEADERS = {"X-Figma-Token": ACCESS_TOKEN}

# === DIRECTORIES SETUP ===
OUTPUT_DIR = "figma_output"
ASSETS_DIR = f"{OUTPUT_DIR}/assets"
CSS_DIR = f"{OUTPUT_DIR}/css"
HTML_DIR = f"{OUTPUT_DIR}"

# Create directories if they don't exist
os.makedirs(ASSETS_DIR, exist_ok=True)
os.makedirs(CSS_DIR, exist_ok=True)
os.makedirs(HTML_DIR, exist_ok=True)

# === ENDPOINTS ===
FILE_URL = f"https://api.figma.com/v1/files/{FIGMA_FILE_ID}"
STYLES_URL = f"https://api.figma.com/v1/files/{FIGMA_FILE_ID}/styles"
IMAGES_URL = f"https://api.figma.com/v1/files/{FIGMA_FILE_ID}/images"

# === FETCH FILE DATA ===
print("📄 Fetching file data...")
file_response = requests.get(FILE_URL, headers=HEADERS)
file_data = file_response.json()

if "document" not in file_data:
    raise Exception("Failed to fetch file data. Check your token and file ID.")

# Save file data
with open(f"{OUTPUT_DIR}/figma_data.json", "w") as f:
    json.dump(file_data, f, indent=2)
print("✅ File data saved")

# === COLLECT IMAGE IDs ===
print("🖼️ Collecting image node IDs...")
image_ids = []


def collect_image_nodes(node):
    if (
        node.get("type") == "RECTANGLE"
        and node.get("fills")
        and any(fill.get("type") == "IMAGE" for fill in node.get("fills", []))
    ):
        image_ids.append(node["id"])

    if (
        node.get("type") == "FRAME"
        and node.get("fills")
        and any(fill.get("type") == "IMAGE" for fill in node.get("fills", []))
    ):
        image_ids.append(node["id"])

    if (
        node.get("type") == "COMPONENT"
        and node.get("fills")
        and any(fill.get("type") == "IMAGE" for fill in node.get("fills", []))
    ):
        image_ids.append(node["id"])

    if (
        node.get("type") == "INSTANCE"
        and node.get("fills")
        and any(fill.get("type") == "IMAGE" for fill in node.get("fills", []))
    ):
        image_ids.append(node["id"])

    # Check for children nodes
    for child in node.get("children", []):
        collect_image_nodes(child)


# Process all pages
document = file_data["document"]
for page in document["children"]:
    collect_image_nodes(page)

print(f"Found {len(image_ids)} image nodes")

# === FETCH IMAGES ===
if image_ids:
    print("🖼️ Fetching image URLs...")
    # Join IDs with commas for the API request
    ids_param = ",".join(image_ids)

    # Request image URLs
    images_response = requests.get(
        f"{IMAGES_URL}?ids={ids_param}&format=png", headers=HEADERS
    )
    images_data = images_response.json()

    # Save images data
    with open(f"{OUTPUT_DIR}/figma_images.json", "w") as f:
        json.dump(images_data, f, indent=2)

    # Download images
    if "images" in images_data:
        print("⬇️ Downloading images...")
        for node_id, image_url in images_data["images"].items():
            if image_url:
                try:
                    image_filename = (
                        f"{ASSETS_DIR}/image_{node_id.replace(':', '_')}.png"
                    )
                    urlretrieve(image_url, image_filename)
                    print(f"  Downloaded: {image_filename}")
                    # Rate limiting to avoid overloading
                    time.sleep(0.5)
                except Exception as e:
                    print(f"  Error downloading {node_id}: {e}")

# === EXTRACT STYLES ===
print("🎨 Fetching styles...")
styles_response = requests.get(STYLES_URL, headers=HEADERS)
styles_data = styles_response.json()

# Save styles data
with open(f"{OUTPUT_DIR}/figma_styles.json", "w") as f:
    json.dump(styles_data, f, indent=2)

# === EXTRACT COLORS ===
print("🌈 Extracting color styles...")
colors = {}


def extract_colors(node):
    """Extract color styles and store them using the node ID."""
    node_id = node.get("id", "").replace(":", "-")  # Use ID as the key

    # Extract fills (backgrounds, colors)
    if "fills" in node and node["fills"]:
        for fill in node["fills"]:
            if fill.get("type") == "SOLID" and fill.get("visible", True):
                color = fill.get("color", {})
                if color:
                    r = int(color.get("r", 0) * 255)
                    g = int(color.get("g", 0) * 255)
                    b = int(color.get("b", 0) * 255)
                    a = color.get("a", 1)
                    hex_color = (
                        f"#{r:02x}{g:02x}{b:02x}"
                        if a == 1
                        else f"rgba({r}, {g}, {b}, {a})"
                    )
                    colors[node_id] = hex_color  # Store color by node ID

    # Extract stroke colors
    if "strokes" in node and node["strokes"]:
        for stroke in node["strokes"]:
            if stroke.get("type") == "SOLID" and stroke.get("visible", True):
                color = stroke.get("color", {})
                if color:
                    r = int(color.get("r", 0) * 255)
                    g = int(color.get("g", 0) * 255)
                    b = int(color.get("b", 0) * 255)
                    a = color.get("a", 1)
                    hex_color = (
                        f"#{r:02x}{g:02x}{b:02x}"
                        if a == 1
                        else f"rgba({r}, {g}, {b}, {a})"
                    )
                    colors[f"{node_id}-stroke"] = (
                        hex_color  # Append "-stroke" for clarity
                    )

    # Process children
    for child in node.get("children", []):
        extract_colors(child)


# Process main document
for page in document["children"]:
    extract_colors(page)

# Save colors to CSS variables
with open(f"{CSS_DIR}/colors.css", "w") as f:
    f.write(":root {\n")
    for node_id, color in colors.items():
        f.write(f"  --color-{node_id}: {color};\n")
    f.write("}\n")
print(f"✅ Extracted {len(colors)} colors")

# === EXTRACT TYPOGRAPHY ===
print("📝 Extracting typography styles...")
typography = {}


def extract_typography(node):
    """Extract typography styles and store them using the node ID."""
    node_id = node.get("id", "").replace(":", "-")  # Use ID as the key

    # Extract text styles
    if node.get("type") == "TEXT" and "style" in node:
        style = node["style"]
        typography[node_id] = {
            "fontFamily": style.get("fontFamily", "sans-serif"),
            "fontSize": style.get("fontSize", 16),
            "fontWeight": style.get("fontWeight", 400),
            "lineHeight": (
                style.get("lineHeightPx", "normal")
                if "lineHeightPx" in style
                else "normal"
            ),
            "letterSpacing": style.get("letterSpacing", 0),
            "textAlign": style.get("textAlignHorizontal", "LEFT").lower(),
            "textDecoration": style.get("textDecoration", "NONE").lower(),
        }

    # Process children
    for child in node.get("children", []):
        extract_typography(child)


# Save typography to CSS file
with open(f"{CSS_DIR}/typography.css", "w") as f:
    for node_id, style in typography.items():
        f.write(f".text-{node_id} {{\n")  # Use node ID for the class name
        f.write(f"  font-family: {style['fontFamily']};\n")
        f.write(f"  font-size: {style['fontSize']}px;\n")
        f.write(f"  font-weight: {style['fontWeight']};\n")
        f.write(f"  line-height: {style['lineHeight']};\n")
        if style["letterSpacing"] != 0:
            f.write(f"  letter-spacing: {style['letterSpacing']}px;\n")
        if style["textAlign"] != "left":
            f.write(f"  text-align: {style['textAlign']};\n")
        if style["textDecoration"] != "none":
            f.write(f"  text-decoration: {style['textDecoration']};\n")
        f.write("}\n")
print(f"✅ Extracted {len(typography)} typography styles")

# === EXTRACT LAYOUT INFORMATION ===
print("📏 Extracting layout information...")
layouts = {}


def extract_layout(node, parent_name=""):
    node_name = node.get("name", "")
    full_name = f"{parent_name}/{node_name}" if parent_name else node_name

    # Only extract layouts for specific component types
    if node.get("type") in ["FRAME", "COMPONENT", "INSTANCE", "GROUP"]:
        layouts[full_name] = {
            "id": node.get("id", ""),
            "type": node.get("type", ""),
            "width": node.get("absoluteBoundingBox", {}).get("width", 0),
            "height": node.get("absoluteBoundingBox", {}).get("height", 0),
            "x": node.get("absoluteBoundingBox", {}).get("x", 0),
            "y": node.get("absoluteBoundingBox", {}).get("y", 0),
            "background": node.get("backgroundColor", {}),
            "padding": {
                "top": node.get("paddingTop", 0),
                "right": node.get("paddingRight", 0),
                "bottom": node.get("paddingBottom", 0),
                "left": node.get("paddingLeft", 0),
            },
            "cornerRadius": node.get("cornerRadius", 0),
            "layoutMode": node.get("layoutMode", "NONE"),
            "layoutAlign": node.get("layoutAlign", "NONE"),
            "itemSpacing": node.get("itemSpacing", 0),
        }

    # Process children
    for child in node.get("children", []):
        extract_layout(child, full_name)


# Process main document
for page in document["children"]:
    extract_layout(page)

# Save layouts data
with open(f"{OUTPUT_DIR}/layout_info.json", "w") as f:
    json.dump(layouts, f, indent=2)

print(f"✅ Extracted {len(layouts)} layout components")

print("\n🎉 All Figma data extraction complete!")
print(f"Check the '{OUTPUT_DIR}' directory for all extracted data and assets.")
