import json
import os
from urllib.request import urlretrieve
import time

# Directory setup
OUTPUT_DIR = "figma_output"
ASSETS_DIR = f"{OUTPUT_DIR}/assets"

# Ensure assets directory exists
os.makedirs(ASSETS_DIR, exist_ok=True)

# Load figma_images.json
IMAGES_JSON_PATH = f"{OUTPUT_DIR}/figma_images.json"
if not os.path.exists(IMAGES_JSON_PATH):
    raise FileNotFoundError(
        f"Could not find {IMAGES_JSON_PATH}. Make sure the file exists."
    )

with open(IMAGES_JSON_PATH, "r") as f:
    images_data = json.load(f)

# Check if "meta" and "images" keys exist
if "meta" not in images_data or "images" not in images_data["meta"]:
    print("No images found in figma_images.json.")
    exit()

# Extract the images dictionary from the nested structure
images = images_data["meta"]["images"]

if not images:
    print("The 'images' dictionary is empty in figma_images.json.")
    exit()


# Lazy download function
def lazy_download_images():
    for node_id, image_url in images.items():
        if not image_url:
            print(f"Skipping node {node_id}: No image URL available.")
            continue

        # Construct the filename
        image_filename = f"{ASSETS_DIR}/image_{node_id.replace(':', '_')}.png"

        # Check if the file already exists (to avoid re-downloading)
        if os.path.exists(image_filename):
            print(f"Skipping node {node_id}: Image already downloaded.")
            continue

        # Download the image
        try:
            print(f"Downloading image for node {node_id}...")
            urlretrieve(image_url, image_filename)
            print(f"Downloaded: {image_filename}")
            time.sleep(0.5)  # Rate limiting to avoid overloading
        except Exception as e:
            print(f"Error downloading image for node {node_id}: {e}")


# Start lazy downloading
print("Starting lazy download of images...")
lazy_download_images()
print("\n🎉 Lazy download complete!")
