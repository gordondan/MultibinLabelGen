#!/usr/bin/env python3
"""
Multiboard Label Generator
Generates 3D-printable STL files for Multiboard labels matching Jonathan's specifications

Label specs: 28mm x 12mm x 0.8mm (0.4mm base + 0.4mm text)

Usage: python label_generator.py "Your Text Here" [options]
"""

import argparse
import sys
from pathlib import Path

try:
    import numpy as np
    import trimesh
    from PIL import Image, ImageDraw, ImageFont
    from scipy import ndimage
except ImportError as e:
    print(f"Error: Missing required package. Install with:")
    print("pip install trimesh numpy Pillow scipy")
    sys.exit(1)


class LabelGenerator:
    """Generate Multiboard-compatible labels"""

    # Jonathan's label dimensions (in mm)
    DEFAULT_WIDTH = 28
    DEFAULT_HEIGHT = 12
    DEFAULT_BASE_HEIGHT = 0.4
    DEFAULT_TEXT_HEIGHT = 0.4
    CU_WIDTH = 28  # 1 cell unit = 28mm
    MIN_STROKE_WIDTH = 0.45  # Minimum stroke width in mm for reliable printing

    def __init__(self, width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT,
                 base_height=DEFAULT_BASE_HEIGHT, text_height=DEFAULT_TEXT_HEIGHT):
        self.width = width
        self.height = height
        self.base_height = base_height
        self.text_height = text_height
        self.total_height = base_height + text_height

    @classmethod
    def calculate_required_cu(cls, text: str, height: float = DEFAULT_HEIGHT,
                               min_stroke: float = MIN_STROKE_WIDTH) -> tuple:
        """
        Calculate required CU for text to have printable stroke width.

        Returns: (required_cu, estimated_stroke_mm, text_width_mm)
        """
        # Load font at reference size to measure text proportions
        font_size = 100  # Reference size for measurement
        font = cls._load_font_static(font_size)

        # Measure text
        temp_img = Image.new('L', (2000, 500), color=0)
        temp_draw = ImageDraw.Draw(temp_img)
        bbox = temp_draw.textbbox((0, 0), text, font=font)

        text_width_px = bbox[2] - bbox[0]
        text_height_px = bbox[3] - bbox[1]

        if text_width_px == 0 or text_height_px == 0:
            return (1, 0, 0)

        # Calculate text aspect ratio
        text_aspect = text_width_px / text_height_px

        # Text will be scaled to fit 70% of label height
        rendered_height_mm = height * 0.7

        # Estimate stroke width as ~1/7 of cap height for Arial Bold
        stroke_ratio = 1 / 7
        stroke_at_full_height = rendered_height_mm * stroke_ratio

        # Calculate required width for text at this height
        required_text_width_mm = rendered_height_mm * text_aspect

        # Text uses 85% of label width, so label width needed
        required_label_width_mm = required_text_width_mm / 0.85

        # Calculate CU needed
        required_cu = max(1, int(np.ceil(required_label_width_mm / cls.CU_WIDTH)))

        # Now calculate actual stroke at this CU
        actual_label_width = required_cu * cls.CU_WIDTH
        actual_text_width = actual_label_width * 0.85

        # Check if width or height constrained
        scale_by_width = actual_text_width / (text_width_px / font_size * rendered_height_mm / (text_height_px / font_size))
        scale_by_height = 1.0  # Height is our reference

        if scale_by_width < scale_by_height:
            # Width constrained - text shorter than 70% height
            actual_rendered_height = rendered_height_mm * scale_by_width
        else:
            actual_rendered_height = rendered_height_mm

        actual_stroke = actual_rendered_height * stroke_ratio

        # If stroke too thin, increase CU
        while actual_stroke < min_stroke and required_cu < 10:
            required_cu += 1
            actual_label_width = required_cu * cls.CU_WIDTH
            actual_text_width = actual_label_width * 0.85

            # Recalculate with new width
            width_scale = actual_text_width / required_text_width_mm
            if width_scale >= 1.0:
                actual_rendered_height = rendered_height_mm
            else:
                actual_rendered_height = rendered_height_mm * width_scale

            actual_stroke = actual_rendered_height * stroke_ratio

        return (required_cu, actual_stroke, required_text_width_mm)

    @staticmethod
    def _load_font_static(size: int):
        """Static version of font loading for class methods"""
        font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "C:\\Windows\\Fonts\\arial.ttf",
            "C:\\Windows\\Fonts\\ARIAL.TTF",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
        for font_path in font_paths:
            try:
                return ImageFont.truetype(font_path, size)
            except (OSError, IOError):
                continue
        return ImageFont.load_default()
    
    def create_base_mesh(self) -> trimesh.Trimesh:
        """Create the base layer of the label"""
        box = trimesh.creation.box(
            extents=[self.width, self.height, self.base_height]
        )
        # Move box up so bottom is at Z=0
        box.apply_translation([0, 0, self.base_height / 2])
        return box

    def create_border_mesh(self, border_width_ratio: float = 0.07) -> trimesh.Trimesh:
        """
        Create a border frame on the text layer.

        Args:
            border_width_ratio: Border width as ratio of label height (default 7%)

        Returns:
            Trimesh of the border frame
        """
        border_width = self.height * border_width_ratio

        # Create 4 boxes for each side of the border
        # All at text layer height (base_height to base_height + text_height)
        z_center = self.base_height + self.text_height / 2

        meshes = []

        # Top border (full width)
        top = trimesh.creation.box(extents=[self.width, border_width, self.text_height])
        top.apply_translation([0, self.height / 2 - border_width / 2, z_center])
        meshes.append(top)

        # Bottom border (full width)
        bottom = trimesh.creation.box(extents=[self.width, border_width, self.text_height])
        bottom.apply_translation([0, -self.height / 2 + border_width / 2, z_center])
        meshes.append(bottom)

        # Left border (between top and bottom)
        inner_height = self.height - 2 * border_width
        left = trimesh.creation.box(extents=[border_width, inner_height, self.text_height])
        left.apply_translation([-self.width / 2 + border_width / 2, 0, z_center])
        meshes.append(left)

        # Right border (between top and bottom)
        right = trimesh.creation.box(extents=[border_width, inner_height, self.text_height])
        right.apply_translation([self.width / 2 - border_width / 2, 0, z_center])
        meshes.append(right)

        # Combine all border pieces
        border = trimesh.util.concatenate(meshes)
        return border
    
    def text_to_binary_image(self, text: str, resolution: int = 80) -> np.ndarray:
        """
        Render text to a high-resolution binary image.
        Returns: binary numpy array (1 = text, 0 = background)
        """
        # Calculate image size based on label aspect ratio
        aspect = self.width / self.height
        img_height = resolution
        img_width = int(resolution * aspect)

        # Start with a large font and scale down to fit
        font_size = int(resolution * 0.8)
        font = self._load_font(font_size)

        # Measure text and adjust font size to fit
        temp_img = Image.new('L', (img_width * 2, img_height * 2), color=0)
        temp_draw = ImageDraw.Draw(temp_img)
        bbox = temp_draw.textbbox((0, 0), text, font=font)

        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]

        if text_width == 0 or text_height == 0:
            raise ValueError("Could not measure text - font may not be available")

        # Scale font to fit within 85% of label
        scale_x = (img_width * 0.85) / text_width
        scale_y = (img_height * 0.7) / text_height
        scale = min(scale_x, scale_y)

        font_size = max(8, int(font_size * scale))
        font = self._load_font(font_size)

        # Create final image and draw centered text
        img = Image.new('L', (img_width, img_height), color=0)
        draw = ImageDraw.Draw(img)
        draw.text(
            (img_width / 2, img_height / 2),
            text,
            fill=255,
            font=font,
            anchor="mm"
        )

        # Convert to binary array
        img_array = np.array(img, dtype=np.float32) / 255.0
        binary = (img_array > 0.5).astype(np.float32)

        return binary
    
    def _load_font(self, size: int) -> ImageFont.FreeTypeFont:
        """Load system font, with fallbacks"""
        font_paths = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "C:\\Windows\\Fonts\\arial.ttf",
            "C:\\Windows\\Fonts\\ARIAL.TTF",
            "/System/Library/Fonts/Helvetica.ttc",
        ]
        
        for font_path in font_paths:
            try:
                return ImageFont.truetype(font_path, size)
            except (OSError, IOError):
                continue
        
        # Fallback to default (low quality but works)
        print("Warning: Could not find system fonts, using basic font")
        return ImageFont.load_default()
    
    def binary_image_to_mesh(self, binary: np.ndarray) -> trimesh.Trimesh:
        """
        Convert binary image to solid extruded 3D mesh.
        Creates proper flat-topped text with vertical walls.
        """
        h, w = binary.shape

        # Scale factors to convert pixel coords to mm
        scale_x = self.width / w
        scale_y = self.height / h

        # Lists to collect all vertices and faces
        vertices = []
        faces = []

        # For each pixel that is "on", create a small extruded box
        # This voxel approach ensures solid, watertight geometry
        text_pixels = np.argwhere(binary > 0.5)

        if len(text_pixels) == 0:
            raise ValueError("No text pixels found in image")

        for py, px in text_pixels:
            # Calculate position in mm, centered on base
            x0 = px * scale_x - self.width / 2
            x1 = (px + 1) * scale_x - self.width / 2
            # Flip Y axis (image Y is top-down, mesh Y is bottom-up)
            y0 = (h - py - 1) * scale_y - self.height / 2
            y1 = (h - py) * scale_y - self.height / 2
            z0 = self.base_height
            z1 = self.base_height + self.text_height

            # Create 8 vertices for this voxel
            v_offset = len(vertices)
            vertices.extend([
                [x0, y0, z0],  # 0: bottom-front-left
                [x1, y0, z0],  # 1: bottom-front-right
                [x1, y1, z0],  # 2: bottom-back-right
                [x0, y1, z0],  # 3: bottom-back-left
                [x0, y0, z1],  # 4: top-front-left
                [x1, y0, z1],  # 5: top-front-right
                [x1, y1, z1],  # 6: top-back-right
                [x0, y1, z1],  # 7: top-back-left
            ])

            # Create 12 triangular faces (2 per side, 6 sides)
            # Top face
            faces.append([v_offset + 4, v_offset + 5, v_offset + 6])
            faces.append([v_offset + 4, v_offset + 6, v_offset + 7])
            # Bottom face
            faces.append([v_offset + 0, v_offset + 2, v_offset + 1])
            faces.append([v_offset + 0, v_offset + 3, v_offset + 2])
            # Front face
            faces.append([v_offset + 0, v_offset + 1, v_offset + 5])
            faces.append([v_offset + 0, v_offset + 5, v_offset + 4])
            # Back face
            faces.append([v_offset + 2, v_offset + 3, v_offset + 7])
            faces.append([v_offset + 2, v_offset + 7, v_offset + 6])
            # Left face
            faces.append([v_offset + 0, v_offset + 4, v_offset + 7])
            faces.append([v_offset + 0, v_offset + 7, v_offset + 3])
            # Right face
            faces.append([v_offset + 1, v_offset + 2, v_offset + 6])
            faces.append([v_offset + 1, v_offset + 6, v_offset + 5])

        vertices = np.array(vertices, dtype=np.float64)
        faces = np.array(faces, dtype=np.int64)

        mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)

        # Merge duplicate vertices at voxel boundaries for cleaner mesh
        mesh.merge_vertices()

        return mesh
    
    def generate(self, text: str, output_file: str = None, output_dir: Path = None,
                 border: bool = False) -> str:
        """
        Generate complete label STL

        Args:
            text: Text to render on label
            output_file: Output filename (default: <text>.stl)
            output_dir: Output directory (default: current directory)
            border: Add border frame around label (default: False)

        Returns:
            Path to generated file
        """
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")

        if output_file is None:
            safe_text = "".join(c for c in text if c.isalnum() or c in " -_")[:20]
            filename = f"{safe_text.strip().replace(' ', '_')}.stl"
            if output_dir:
                output_file = str(output_dir / filename)
            else:
                output_file = filename
        
        print(f"\\n{'='*60}")
        print(f"Multiboard Label Generator")
        print(f"{'='*60}")
        print(f"Text: {text}")
        print(f"Dimensions: {self.width}mm × {self.height}mm × {self.total_height}mm")
        print(f"  Base layer: {self.base_height}mm")
        print(f"  Text layer: {self.text_height}mm")
        print(f"Output: {output_file}")
        print(f"{'='*60}\\n")
        
        try:
            # Generate base
            print("Creating base layer...")
            base_mesh = self.create_base_mesh()
            
            # Generate text
            print("Rendering text...")
            binary_image = self.text_to_binary_image(text)

            print("Creating text extrusion...")
            text_mesh = self.binary_image_to_mesh(binary_image)

            # Create border if requested
            meshes_to_combine = [base_mesh, text_mesh]
            if border:
                print("Creating border...")
                border_mesh = self.create_border_mesh()
                meshes_to_combine.append(border_mesh)

            # Combine meshes
            print("Combining layers...")
            combined = trimesh.util.concatenate(meshes_to_combine)
            
            # Clean up mesh
            combined.merge_vertices()
            combined.update_faces(combined.nondegenerate_faces())
            
            # Export
            print(f"Exporting to STL...")
            combined.export(output_file, file_type='stl_ascii')
            
            file_size = Path(output_file).stat().st_size / 1024
            print(f"✓ Success!")
            print(f"  File: {output_file}")
            print(f"  Size: {file_size:.1f} KB")
            print(f"  Vertices: {len(combined.vertices)}")
            print(f"  Faces: {len(combined.faces)}\\n")
            
            return output_file
            
        except Exception as e:
            print(f"✗ Error generating label: {e}")
            raise


def main():
    parser = argparse.ArgumentParser(
        description='Generate 3D-printable Multiboard labels',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Jonathan's Label Specifications:
  Default size: 28mm × 12mm × 0.8mm (0.4mm base + 0.4mm text)
  1 CU (cell unit) = 28mm width
  Text is extrusion-based for strong first layer adhesion

Examples:
  %(prog)s "Part Name"
  %(prog)s "Electronics" -o my_label.stl
  %(prog)s "Storage" --width 35 --height 15
  %(prog)s "Tools" -d ./output
  %(prog)s "Tools" -c 2                     # 2 CU = 56mm wide label
  %(prog)s -f labels.txt                    # Batch from file (auto-sized)
  %(prog)s -f labels.txt -c 2               # Batch with fixed 2 CU width
  %(prog)s "Wide Text Here" --no-auto       # Disable auto-sizing
  %(prog)s "Tools" -b                       # Add border around label

Notes:
  - Output files are saved to generated/ by default
  - Auto-CU sizing ensures text is thick enough for filament changes
  - Use -c to set fixed CU (disables auto-sizing)
  - Use -f for batch generation from text file (one label per line)
  - Use -b for a border frame (same layer as text)
        '''
    )
    
    parser.add_argument('text', nargs='?', help='Text to display on label')
    parser.add_argument('--file', '-f', dest='input_file',
                        help='Text file with labels (one per line)')
    parser.add_argument('--cu', '-c', type=int, default=None,
                        help='Cell units for width (1 CU = 28mm, disables auto-sizing)')
    parser.add_argument('--no-auto', dest='no_auto', action='store_true',
                        help='Disable auto-CU sizing (use 1 CU)')
    parser.add_argument('--width', type=float, default=None,
                        help='Label width in mm (overrides -c and auto-sizing)')
    parser.add_argument('--height', type=float, default=12,
                        help='Label height in mm (default: 12)')
    parser.add_argument('--base-height', type=float, default=0.4,
                        help='Base layer thickness in mm (default: 0.4)')
    parser.add_argument('--text-height', type=float, default=0.4,
                        help='Text extrusion height in mm (default: 0.4)')
    parser.add_argument('--border', '-b', action='store_true',
                        help='Add border frame around label (7%% of height)')
    parser.add_argument('--output', '-o', dest='output_file',
                        help='Output STL filename (default: <text>.stl)')
    parser.add_argument('--output-dir', '-d', dest='output_dir', default='generated',
                        help='Output directory (default: generated)')

    args = parser.parse_args()

    # Validate input: need either text or file
    if not args.text and not args.input_file:
        parser.error("Either provide text argument or use -f/--file")

    # Determine sizing mode
    use_auto_cu = args.width is None and args.cu is None and not args.no_auto
    fixed_cu = args.cu if args.cu is not None else 1
    fixed_width = args.width

    # Ensure output directory exists
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Collect labels to generate
    labels = []
    if args.input_file:
        input_path = Path(args.input_file)
        if not input_path.exists():
            print(f"Error: File not found: {args.input_file}")
            sys.exit(1)
        with open(input_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:  # Skip empty lines
                    labels.append(line)
        if not labels:
            print(f"Error: No labels found in {args.input_file}")
            sys.exit(1)
        print(f"Found {len(labels)} labels in {args.input_file}")
        if use_auto_cu:
            print("Using auto-CU sizing for optimal stroke width\n")
        else:
            print()
    else:
        labels.append(args.text)

    # Generate all labels
    for label_text in labels:
        # Calculate width for this label
        if fixed_width is not None:
            width = fixed_width
            cu_used = width / 28
        elif use_auto_cu:
            required_cu, stroke_mm, _ = LabelGenerator.calculate_required_cu(
                label_text, args.height
            )
            width = required_cu * 28
            cu_used = required_cu
            if required_cu > 1:
                print(f"Auto-sized '{label_text}' to {required_cu} CU "
                      f"(stroke: {stroke_mm:.2f}mm)")
        else:
            width = fixed_cu * 28
            cu_used = fixed_cu

        # Create generator with calculated dimensions
        generator = LabelGenerator(
            width=width,
            height=args.height,
            base_height=args.base_height,
            text_height=args.text_height
        )

        # Generate the label
        if args.output_file and len(labels) == 1:
            output_path = output_dir / args.output_file
            generator.generate(label_text, str(output_path), output_dir, border=args.border)
        else:
            generator.generate(label_text, None, output_dir, border=args.border)

    if len(labels) > 1:
        print(f"\n{'='*60}")
        print(f"✓ Generated {len(labels)} labels in {output_dir}/")
        print(f"{'='*60}")


if __name__ == '__main__':
    main()