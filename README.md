# Fig2HTML

A Python-based tool to convert Figma designs into responsive HTML/CSS code. This tool extracts design elements, styles, and assets from Figma and generates corresponding HTML and CSS files.

## Features

- Converts Figma designs to HTML/CSS code
- Extracts and downloads Figma assets
- Generates responsive layouts
- Preserves colors and typography from Figma
- Supports flexible row-based layouts

## Prerequisites

- Python 3.6 or higher
- Figma access token
- Internet connection (for fetching Figma data)

## Configuration

1. Set up your Figma credentials in `figma_2_json.py`:

```python
FIGMA_FILE_ID = "your_file_id"
ACCESS_TOKEN = "your_access_token"
```

## Project Structure

- `figma_2_json.py`: Fetches data from Figma API and saves it locally
- `figma_to_html.py`: Converts Figma JSON data to HTML/CSS
- `img_downloader.py`: Downloads image assets from Figma
- `figma_export.html`: Template for exported HTML
- `figma_output/`: Directory containing generated files
  - `assets/`: Downloaded images and resources
  - `css/`: Generated CSS files
  - JSON files containing Figma data

## Usage

1. First, fetch the Figma data:

```bash
python figma_2_json.py
```

2. Convert the Figma data to HTML:

```bash
python figma_to_html.py
```

The generated HTML and assets will be available in the `figma_output` directory.

## Output Structure

The tool generates:

- HTML files with the converted design
- CSS files containing styles and typography
- Downloaded assets in the assets directory
- JSON files containing raw Figma data

## Notes

- Make sure to have proper permissions for the Figma file you're trying to convert
- The tool works best with properly structured Figma designs
- Generated code may need manual optimization for production use
