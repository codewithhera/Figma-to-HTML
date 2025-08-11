import json
import os
import re
from pathlib import Path


class FigmaToHtmlConverter:
    def __init__(
        self,
        figma_json_path,
        colors_css_path=None,
        typography_css_path=None,
        figma_images_path=None,
        assets_dir=None,
    ):
        """Initialize the converter with paths to Figma JSON, CSS files, and image mappings."""
        self.figma_data = self._load_json(figma_json_path)
        self.colors_css = self._load_file(colors_css_path) if colors_css_path else ""
        self.typography_css = (
            self._load_file(typography_css_path) if typography_css_path else ""
        )
        self.figma_images = (
            self._load_figma_images(figma_images_path) if figma_images_path else {}
        )
        self.assets_dir = assets_dir  # Local assets directory for fallback
        self.html_content = []
        self.css_content = []
        self.fonts = set()
        self.node_map = {}
        self.elements_by_parent = {}
        self.parent_map = {}  # Map child_id -> parent_id
        # Store the coordinate offset to make everything visible
        self.min_x = float("inf")
        self.min_y = float("inf")
        self.max_x = float("-inf")
        self.max_y = float("-inf")

    def _group_into_flex_rows(self, nodes):
        """Group elements into flex rows based on their vertical positions."""
        nodes.sort(key=lambda node: node["absoluteBoundingBox"]["y"])
        rows = []
        current_row = [nodes[0]]

        for i in range(1, len(nodes)):
            prev_node = nodes[i - 1]
            current_node = nodes[i]

            # Group elements into the same row if they overlap vertically
            if (
                current_node["absoluteBoundingBox"]["y"]
                < prev_node["absoluteBoundingBox"]["y"]
                + prev_node["absoluteBoundingBox"]["height"]
            ):
                current_row.append(current_node)
            else:
                rows.append(current_row)
                current_row = [current_node]

        rows.append(current_row)
        return rows

    def _load_figma_images(self, file_path):
        """Load and parse the Figma images JSON to get imageRef to URL mappings."""
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("meta", {}).get("images", {})

    def _load_json(self, file_path):
        """Load and parse JSON data from a file."""
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _load_file(self, file_path):
        """Load content from a file."""
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()

    def _build_node_maps(self):
        """Build a map of node IDs to nodes and parent relationships."""

        def traverse(node, parent_id=None):
            node_id = node["id"]
            self.node_map[node_id] = node

            if parent_id:
                self.parent_map[node_id] = parent_id

            if "children" in node:
                for child in node["children"]:
                    traverse(child, node_id)
                    # Organize elements by parent
                    if node_id not in self.elements_by_parent:
                        self.elements_by_parent[node_id] = []
                    self.elements_by_parent[node_id].append(child)

                    # Update bounding box calculations
                    if "absoluteBoundingBox" in child:
                        box = child["absoluteBoundingBox"]
                        self.min_x = min(self.min_x, box["x"])
                        self.min_y = min(self.min_y, box["y"])
                        self.max_x = max(self.max_x, box["x"] + box["width"])
                        self.max_y = max(self.max_y, box["y"] + box["height"])

        # Start traversal from the document
        traverse(self.figma_data["document"])

    def _get_parent_chain(self, node_id):
        """Get a list of parent nodes for the given node ID."""
        parents = []
        current_id = node_id

        while current_id in self.parent_map:
            parent_id = self.parent_map[current_id]
            if parent_id in self.node_map:
                parents.append(self.node_map[parent_id])
            current_id = parent_id

        return parents

    def _calculate_relative_position(self, node, parent=None):
        """Calculate position relative to parent for more accurate positioning."""
        if "absoluteBoundingBox" not in node:
            return {}

        box = node["absoluteBoundingBox"]
        styles = {
            "width": f"{box['width']}px",
            "height": f"{box['height']}px",
        }

        # No need for absolute positioning in flexbox
        return styles

    def _rgba_to_hex(self, r, g, b, a=1):
        """Convert RGBA values to a hex color code."""
        r = min(255, max(0, int(r * 255)))
        g = min(255, max(0, int(g * 255)))
        b = min(255, max(0, int(b * 255)))

        if a < 1:
            return f"rgba({r}, {g}, {b}, {a})"
        return f"#{r:02x}{g:02x}{b:02x}"

    def _get_color_from_fills(self, fills):
        """Extract color from fills array."""
        if not fills:
            return "transparent"

        # Use the first fill that is SOLID and has color
        for fill in fills:
            if fill.get("type") == "SOLID" and "color" in fill:
                color = fill["color"]
                opacity = fill.get("opacity", 1) * color.get("a", 1)
                return self._rgba_to_hex(color["r"], color["g"], color["b"], opacity)

        return "transparent"

    def _extract_css_var_name(self, node):
        """Generate a CSS variable name based on the node's path in the document."""
        node_path = []
        parents = self._get_parent_chain(node["id"])

        # Build the path from root to node
        for parent in reversed(parents):
            if "name" in parent:
                name = parent["name"].lower().replace(" ", "-")
                node_path.append(name)

        if "name" in node:
            node_path.append(node["name"].lower().replace(" ", "-"))

        return "--color-" + "-".join(node_path)

    def _get_css_var_for_node(self, node):
        """Find the corresponding CSS variable for a node using its ID."""
        node_id = node.get("id", "").replace(":", "-")  # Use ID for the variable name
        var_name = f"--color-{node_id}"
        # Check if the variable exists in the colors CSS
        pattern = re.compile(rf"{var_name}:\s*(.*?);")
        match = pattern.search(self.colors_css)
        if match:
            return f"var({var_name})"
        # If no variable found, extract color directly from node
        if "fills" in node and node["fills"]:
            return self._get_color_from_fills(node["fills"])
        return None

    def _get_typography_class(self, text_node):
        """Find the corresponding typography class for a text node using its ID."""
        node_id = text_node.get("id", "").replace(":", "-")  # Use ID for the class name
        class_name = f"text-{node_id}"
        # Check if the class exists in the typography CSS
        pattern = re.compile(rf"\.{class_name}\s*\{{")
        if pattern.search(self.typography_css):
            return class_name
        return None

    def _get_font_styles(self, text_node):
        """Extract font styles from a text node."""
        styles = {}

        if "style" in text_node:
            style = text_node["style"]

            if "fontFamily" in style:
                styles["font-family"] = f'"{style["fontFamily"]}", sans-serif'
                self.fonts.add(style["fontFamily"])

            if "fontSize" in style:
                styles["font-size"] = f"{style['fontSize']}px"

            if "fontWeight" in style:
                styles["font-weight"] = style["fontWeight"]

            if "lineHeightPx" in style:
                styles["line-height"] = f"{style['lineHeightPx']}px"

            if "letterSpacing" in style:
                styles["letter-spacing"] = f"{style['letterSpacing']}px"

            if "textAlignHorizontal" in style:
                alignment = style["textAlignHorizontal"].lower()
                styles["text-align"] = alignment

        return styles

    def _get_element_styles(self, node):
        """Get all CSS styles for a node."""
        # Get parent node to calculate relative position
        parent = None
        if (
            node["id"] in self.parent_map
            and self.parent_map[node["id"]] in self.node_map
        ):
            parent = self.node_map[self.parent_map[node["id"]]]
        # Get position styles with relative positioning
        styles = self._calculate_relative_position(node, parent)

        # Handle ELLIPSE nodes
        if node["type"] == "ELLIPSE":
            styles["border-radius"] = "50%"  # Ensure ellipses are rendered as circles

        # Add background color if available (skip white background for text nodes)
        if "fills" in node and node["fills"] and node["type"] != "TEXT":
            bg_color = self._get_css_var_for_node(node)
            if bg_color:
                styles["background-color"] = bg_color

        # Handle IMAGE fills
        if "fills" in node and node["fills"]:
            for fill in node["fills"]:
                if fill.get("type") == "IMAGE":
                    image_ref = fill.get("imageRef")
                    if image_ref:
                        # Try to use the Figma-hosted image URL first
                        if image_ref in self.figma_images:
                            styles["background-image"] = (
                                f"url('{self.figma_images[image_ref]}')"
                            )
                        # Fallback to local assets directory if provided
                        elif self.assets_dir:
                            image_name = f"image_{image_ref}.png"
                            image_path = os.path.join(self.assets_dir, image_name)
                            if os.path.exists(
                                image_path
                            ):  # Check if the file exists locally
                                styles["background-image"] = f"url('{image_path}')"
                        # Apply background styles
                        if "background-image" in styles:
                            styles["background-size"] = (
                                "cover"  # Respect scaleMode: FILL
                            )
                            styles["background-position"] = "center"
                        break

        # Add border styles if available
        if "strokes" in node and node["strokes"]:
            for stroke in node["strokes"]:
                if stroke.get("type") == "SOLID" and "color" in stroke:
                    color = stroke["color"]
                    opacity = stroke.get("opacity", 1) * color.get("a", 1)
                    stroke_color = self._rgba_to_hex(
                        color["r"], color["g"], color["b"], opacity
                    )
                    styles["border"] = (
                        f"{node.get('strokeWeight', 1)}px solid {stroke_color}"
                    )
                    break

        # Add border radius if available
        if "cornerRadius" in node:
            # Apply corner radius for rectangles and images
            styles["border-radius"] = f"{node['cornerRadius']}px"

        # Add shadow effects if available
        if "effects" in node and node["effects"]:
            shadows = []
            for effect in node["effects"]:
                if effect["type"] == "DROP_SHADOW" and effect["visible"]:
                    color = effect["color"]
                    opacity = color.get("a", 1)
                    shadow_color = self._rgba_to_hex(
                        color["r"], color["g"], color["b"], opacity
                    )
                    offset_x = effect["offset"]["x"]
                    offset_y = effect["offset"]["y"]
                    blur_radius = effect["radius"]
                    spread_radius = 0  # Figma doesn't support spread radius directly
                    inset = "inset" if effect.get("showShadowBehindNode", False) else ""
                    shadows.append(
                        f"{offset_x}px {offset_y}px {blur_radius}px {spread_radius}px {shadow_color} {inset}"
                    )
            if shadows:
                styles["box-shadow"] = ", ".join(shadows)

        # Add text styles for TEXT nodes
        if node["type"] == "TEXT":
            text_styles = self._get_font_styles(node)
            styles.update(text_styles)
            # Add color for text
            if "fills" in node and node["fills"]:
                color = self._get_css_var_for_node(node)
                if color:
                    styles["color"] = color

        return styles

    def _styles_to_css(self, class_name, styles):
        """Convert a dictionary of styles to a CSS rule."""
        css_rule = [f".{class_name} {{"]

        for prop, value in styles.items():
            css_rule.append(f"  {prop}: {value};")

        css_rule.append("}")
        return "\n".join(css_rule)

    def _generate_container_styles(self):
        """Generate CSS for the container that will hold all elements."""
        width = self.max_x - self.min_x + 40  # Add padding
        height = self.max_y - self.min_y + 40  # Add padding
        return f"""        
        .figma-canvas {{        
            display: flex;        
            flex-direction: column;        
            gap: 20px;        
            width: {width}px;        
            height: {height}px;        
            margin: 0 auto;        
            overflow: hidden;        
        }}        
        """

    def _node_to_html(self, node):
        """Convert a Figma node to HTML with flexbox layout."""
        node_id = node["id"].replace(":", "-")
        class_name = f"node-{node_id}"
        node_type = node["type"]
        node_name = node.get("name", "").lower().replace(" ", "-")
        class_str = class_name
        if node_name:
            class_str += f" {node_name}"

        # Generate CSS for this element
        styles = self._get_element_styles(node)
        self.css_content.append(self._styles_to_css(class_name, styles))

        # Handle IMAGE fills
        if "fills" in node and node["fills"]:
            for fill in node["fills"]:
                if fill.get("type") == "IMAGE":
                    image_ref = fill.get("imageRef")
                    if image_ref:
                        # Try to use the Figma-hosted image URL first
                        if image_ref in self.figma_images:
                            image_url = self.figma_images[image_ref]
                        # Fallback to local assets directory if provided
                        elif self.assets_dir:
                            image_name = f"image_{image_ref}.png"
                            image_path = os.path.join(self.assets_dir, image_name)
                            if os.path.exists(
                                image_path
                            ):  # Check if the file exists locally
                                image_url = image_path
                            else:
                                image_url = ""  # No valid image source
                        else:
                            image_url = ""

                        # Generate <img> tag inside a <div> to respect border-radius
                        if image_url:
                            return f'<div class="{class_str}" style="overflow:hidden; border-radius:{styles.get("border-radius", "0")}"><img src="{image_url}" alt="{node.get("name", "")}" style="width:100%; height:100%; object-fit:cover;" /></div>'

        # Add typography class if it exists
        typography_class = ""
        if node_type == "TEXT":
            typ_class = self._get_typography_class(node)
            if typ_class:
                typography_class = f" {typ_class}"
                class_str += typography_class

        # Generate HTML based on node type
        if node_type == "TEXT":
            text_content = node.get("characters", "")
            return f'<div class="{class_str}">{text_content}</div>'
        elif node_type == "RECTANGLE":
            return f'<div class="{class_str}" title="{node.get("name", "")}"></div>'
        elif node_type in ["FRAME", "GROUP", "SECTION", "CANVAS"]:
            children_html = []
            if "children" in node:
                # Group children into flex rows
                rows = self._group_into_flex_rows(node["children"])
                for row in rows:
                    # Wrap each row in a flex container
                    row_html = "".join([self._node_to_html(child) for child in row])
                    children_html.append(
                        f'<div style="display: flex; gap: 10px;">{row_html}</div>'
                    )
            return f'<div class="{class_str}">{" ".join(children_html)}</div>'
        else:
            return f'<div class="{class_str}"></div>'

    def _debug_elements(self):
        """Generate HTML showing the path and coordinates for each element for debugging."""
        debug_html = ["<div class='debug-panel'>"]
        debug_html.append("<h2>Element Positions</h2>")
        debug_html.append("<table border='1'>")
        debug_html.append(
            "<tr><th>Element</th><th>Figma API Position</th><th>Calculated Position</th></tr>"
        )

        for node_id, node in self.node_map.items():
            if "absoluteBoundingBox" in node and "name" in node:
                box = node["absoluteBoundingBox"]

                # Get parent for relative position
                parent = None
                if (
                    node_id in self.parent_map
                    and self.parent_map[node_id] in self.node_map
                ):
                    parent = self.node_map[self.parent_map[node_id]]

                # Calculate position
                rel_pos = self._calculate_relative_position(node, parent)

                debug_html.append(f"<tr>")
                debug_html.append(f"<td>{node.get('name', node_id)}</td>")
                debug_html.append(
                    f"<td>x: {box['x']}, y: {box['y']}, w: {box['width']}, h: {box['height']}</td>"
                )
                left = rel_pos.get("left", "N/A")
                top = rel_pos.get("top", "N/A")
                debug_html.append(
                    f"<td>left: {left}, top: {top}, w: {box['width']}px, h: {box['height']}px</td>"
                )
                debug_html.append(f"</tr>")

        debug_html.append("</table>")
        debug_html.append("</div>")

        return "\n".join(debug_html)

    def convert(self, include_debug=False):
        """Convert Figma data to HTML and CSS."""
        self._build_node_maps()

        # Start with the first canvas (page)
        canvas = self.figma_data["document"]["children"][0]

        # Generate HTML content
        html = self._node_to_html(canvas)

        # Get background color from canvas if available
        bg_color = "#ffffff"  # Default white
        if "backgroundColor" in canvas:
            color = canvas["backgroundColor"]
            bg_color = self._rgba_to_hex(
                color["r"], color["g"], color["b"], color.get("a", 1)
            )

        # Add container styles
        container_styles = self._generate_container_styles()

        # Build the final HTML document
        font_imports = ""
        if self.fonts:
            fonts_list = "|".join(self.fonts).replace(" ", "+")
            font_imports = f'<link href="https://fonts.googleapis.com/css?family={fonts_list}&display=swap" rel="stylesheet">'

        # Generate debug information if requested
        debug_content = self._debug_elements() if include_debug else ""

        html_document = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{self.figma_data.get("name", "Figma Export")}</title>
    {font_imports}
    <style>
        /* Reset CSS */
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: Arial, sans-serif;
            background-color: {bg_color};
            padding: 20px;
        }}
        
        /* Container styles */
        {container_styles}
        
        /* Colors from colors.css */
        {self.colors_css}
        
        /* Typography from typography.css */
        {self.typography_css}
        
        /* Generated styles */
        {"\n".join(self.css_content)}
        
        /* Button labels */
        .redbutton::after {{
            content: "Red Button";
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            color: white;
            font-family: Arial, sans-serif;
            font-weight: bold;
        }}
        
        .greenbutton::after {{
            content: "Green Button";
            position: absolute;
            top: 50%;
            left: 50%;
            transform: translate(-50%, -50%);
            color: white;
            font-family: Arial, sans-serif;
            font-weight: bold;
        }}
        
        /* Debug panel styles */
        .debug-panel {{
            margin-top: 30px;
            padding: 15px;
            background-color: #f5f5f5;
            border: 1px solid #ddd;
            border-radius: 4px;
        }}
        
        .debug-panel table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 10px;
        }}
        
        .debug-panel th, .debug-panel td {{
            padding: 8px;
            text-align: left;
        }}
        
        /* Responsive styles */
        @media (max-width: 768px) {{
            .figma-canvas {{
                transform-origin: top left;
                transform: scale(0.8);
            }}
        }}
    </style>
</head>
<body>
    <div class="figma-canvas">
        {html}
    </div>
    {debug_content}
</body>
</html>"""

        return html_document

    def save_html(self, output_path, include_debug=False):
        """Save the generated HTML to a file."""
        html_content = self.convert(include_debug)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)

        print(f"HTML saved to {output_path}")


def main():
    # Input files
    figma_json_path = "./figma_output/figma_data.json"
    colors_css_path = "./figma_output/css/colors.css"
    typography_css_path = "./figma_output/css/typography.css"
    figma_images_path = "./figma_output/figma_images.json"
    assets_dir = "./figma_output/assets/"  # Local assets directory

    # Output file
    output_html_path = "figma_export.html"

    # Convert Figma data to HTML
    converter = FigmaToHtmlConverter(
        figma_json_path=figma_json_path,
        colors_css_path=colors_css_path,
        typography_css_path=typography_css_path,
        figma_images_path=figma_images_path,
        assets_dir=assets_dir,  # Pass the assets directory
    )

    # Set to True to include debugging information about element positions
    include_debug = True
    converter.save_html(output_html_path, include_debug)
    print(
        f"Conversion complete. Open {output_html_path} in your browser to view the result."
    )


if __name__ == "__main__":
    main()
