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
except ImportError as e:
    print(f"Error: Missing required package. Install with:")
    print("pip install trimesh numpy Pillow")
    sys.exit(1)


class LabelGenerator:
    """Generate Multiboard-compatible labels"""
    
    # Jonathan's label dimensions (in mm)
    DEFAULT_WIDTH = 28
    DEFAULT_HEIGHT = 12
    DEFAULT_BASE_HEIGHT = 0.4
    DEFAULT_TEXT_HEIGHT = 0.4
    
    def __init__(self, width=DEFAULT_WIDTH, height=DEFAULT_HEIGHT,
                 base_height=DEFAULT_BASE_HEIGHT, text_height=DEFAULT_TEXT_HEIGHT):
        self.width = width
        self.height = height
        self.base_height = base_height
        self.text_height = text_height
        self.total_height = base_height + text_height
    
    def create_base_mesh(self) -> trimesh.Trimesh:
        """Create the base layer of the label"""
        box = trimesh.creation.box(
            extents=[self.width, self.height, self.base_height]
        )
        # Move box up so bottom is at Z=0
        box.apply_translation([0, 0, self.base_height / 2])
        return box
    
    def text_to_heightmap(self, text: str) -> tuple:
        """
        Convert text to heightmap image
        Returns: (image_array, scale_x, scale_y)
        """
        # Estimate font size based on label height
        font_size = max(8, int(self.height * 1.2))
        
        # Try to find a good system font
        font = self._load_font(font_size)
        
        # Create temporary image to measure text
        temp_img = Image.new('L', (1000, 1000), color=0)
        temp_draw = ImageDraw.Draw(temp_img)
        bbox = temp_draw.textbbox((0, 0), text, font=font)
        
        text_width_px = bbox[2] - bbox[0]
        text_height_px = bbox[3] - bbox[1]
        
        if text_width_px == 0 or text_height_px == 0:
            raise ValueError("Could not measure text - font may not be available")
        
        # Calculate scaling to fit label
        scale_x = (self.width * 0.9) / text_width_px
        scale_y = (self.height * 0.8) / text_height_px
        scale = min(scale_x, scale_y)
        
        # Adjust font size if needed
        adjusted_font_size = max(6, int(font_size * scale))
        font = self._load_font(adjusted_font_size)
        
        # Create image sized to fit scaled text
        final_width = int(text_width_px * scale * 1.1)
        final_height = int(text_height_px * scale * 1.1)
        
        # Ensure minimum size
        final_width = max(final_width, int(self.width * 0.8))
        final_height = max(final_height, int(self.height * 0.6))
        
        img = Image.new('L', (final_width, final_height), color=0)
        draw = ImageDraw.Draw(img)
        
        # Draw text centered
        draw.text(
            (img.width / 2, img.height / 2),
            text,
            fill=255,
            font=font,
            anchor="mm"
        )
        
        # Convert to numpy array (0-1 range)
        img_array = np.array(img, dtype=np.float32) / 255.0
        
        return img_array, final_width, final_height
    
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
    
    def heightmap_to_mesh(self, heightmap: np.ndarray) -> trimesh.Trimesh:
        """Convert heightmap to 3D mesh for text extrusion"""
        # Scale heightmap to label dimensions and extrusion height
        h, w = heightmap.shape
        x = np.linspace(0, self.width, w)
        y = np.linspace(0, self.height, h)
        X, Y = np.meshgrid(x, y)
        
        # Scale heightmap to text height and position above base
        Z = heightmap * self.text_height + self.base_height
        
        # Flatten for vertex creation
        vertices = np.column_stack([X.ravel(), Y.ravel(), Z.ravel()])
        
        # Create triangular faces
        faces = []
        for i in range(h - 1):
            for j in range(w - 1):
                v0 = i * w + j
                v1 = i * w + (j + 1)
                v2 = (i + 1) * w + j
                v3 = (i + 1) * w + (j + 1)
                
                faces.append([v0, v1, v2])
                faces.append([v1, v3, v2])
        
        if not faces:
            raise ValueError("Could not create mesh faces from heightmap")
        
        faces = np.array(faces, dtype=np.uint32)
        
        # Merge close vertices to reduce mesh complexity
        mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
        return mesh
    
    def generate(self, text: str, output_file: str = None, output_dir: Path = None) -> str:
        """
        Generate complete label STL

        Args:
            text: Text to render on label
            output_file: Output filename (default: <text>.stl)
            output_dir: Output directory (default: current directory)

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
            print("Converting text to heightmap...")
            heightmap, img_w, img_h = self.text_to_heightmap(text)
            
            print("Creating text extrusion...")
            text_mesh = self.heightmap_to_mesh(heightmap)
            
            # Combine meshes
            print("Combining layers...")
            combined = trimesh.util.concatenate([base_mesh, text_mesh])
            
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
  Text is extrusion-based for strong first layer adhesion

Examples:
  %(prog)s "Part Name"
  %(prog)s "Electronics" -o my_label.stl
  %(prog)s "Storage" --width 35 --height 15
  %(prog)s "Tools" -d ./output
  %(prog)s "Tools" --base-height 0.5 --text-height 0.5

Notes:
  - Output files are saved to generated/ by default
  - Text is automatically scaled to fit the label
  - Use larger labels for longer text
  - Adjust base/text heights for different layer heights
        '''
    )
    
    parser.add_argument('text', help='Text to display on label')
    parser.add_argument('--width', type=float, default=28,
                        help='Label width in mm (default: 28)')
    parser.add_argument('--height', type=float, default=12,
                        help='Label height in mm (default: 12)')
    parser.add_argument('--base-height', type=float, default=0.4,
                        help='Base layer thickness in mm (default: 0.4)')
    parser.add_argument('--text-height', type=float, default=0.4,
                        help='Text extrusion height in mm (default: 0.4)')
    parser.add_argument('--output', '-o', dest='output_file',
                        help='Output STL filename (default: <text>.stl)')
    parser.add_argument('--output-dir', '-d', dest='output_dir', default='generated',
                        help='Output directory (default: generated)')

    args = parser.parse_args()

    # Ensure output directory exists
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Construct full output path
    if args.output_file:
        output_path = output_dir / args.output_file
    else:
        output_path = output_dir  # Let generate() create the filename

    generator = LabelGenerator(
        width=args.width,
        height=args.height,
        base_height=args.base_height,
        text_height=args.text_height
    )
    
    generator.generate(args.text, str(output_path) if args.output_file else None, output_dir)


if __name__ == '__main__':
    main()