#!/usr/bin/env python3
"""
Multiboard Label Generator - Command Line Interface

Generates 3D-printable STL files for Multiboard labels matching Jonathan's specifications.

Label specs: 28mm x 12mm x 0.8mm (0.4mm base + 0.4mm text)

Usage: python label-generator.py "Your Text Here" [options]
"""

import argparse
import sys
from pathlib import Path

from label_service import LabelService, LabelGenerator


def main():
    parser = argparse.ArgumentParser(
        description='Generate 3D-printable Multiboard labels',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Jonathan's Label Specifications:
  Default size: 28mm x 12mm x 0.8mm (0.4mm base + 0.4mm text)
  Text is extrusion-based for strong first layer adhesion

Width Units:
  1 LU (Label Unit) = 28mm (standard small drawer label)
  1 CU (Cell Unit) = 50mm (official Multiboard cell)
  1 MU (Multiboard Unit) = 25mm (tile grid spacing)

Examples:
  %(prog)s "Part Name"                      # Generate 3MF (default)
  %(prog)s "Electronics" -o my_label.3mf
  %(prog)s "Storage" --width 35 --height 15
  %(prog)s "Tools" -d ./output
  %(prog)s "Tools" --lu 2                   # 2 LU = 56mm wide label
  %(prog)s "Tools" --cu 1                   # 1 CU = 50mm wide label
  %(prog)s "Tools" --mu 2                   # 2 MU = 50mm wide label
  %(prog)s -f labels.txt                    # Batch from file (auto-sized)
  %(prog)s -f labels.txt --lu 2             # Batch with fixed 2 LU width
  %(prog)s "Wide Text Here" --no-auto       # Disable auto-sizing
  %(prog)s "Tools" -b                       # Add border around label
  %(prog)s "Tools" --no-border              # Remove border
  %(prog)s "Tools" --format stl             # Output as STL (legacy)

Notes:
  - Default output format is 3MF (supports multiple objects for multi-color printing)
  - Use --format stl for legacy STL format (single combined mesh)
  - Output files are saved to generated/ by default
  - Auto-sizing ensures text is thick enough for filament changes
  - Use --lu, --cu, or --mu to set fixed width (disables auto-sizing)
  - Use -f for batch generation from text file (one label per line)
  - Border is enabled by default for multi-color printing

Web Interface:
  Run 'python app.py' to start the web interface on http://127.0.0.1:5000
        '''
    )

    parser.add_argument('text', nargs='?', help='Text to display on label')
    parser.add_argument('--file', '-f', dest='input_file',
                        help='Text file with labels (one per line)')
    parser.add_argument('--lu', '-l', type=int, default=None,
                        help='Label Units for width (1 LU = 28mm, disables auto-sizing)')
    parser.add_argument('--cu', '-c', type=int, default=None,
                        help='Cell Units for width (1 CU = 50mm, disables auto-sizing)')
    parser.add_argument('--mu', '-m', type=int, default=None,
                        help='Multiboard Units for width (1 MU = 25mm, disables auto-sizing)')
    parser.add_argument('--no-auto', dest='no_auto', action='store_true',
                        help='Disable auto-sizing (use 1 LU)')
    parser.add_argument('--width', type=float, default=None,
                        help='Label width in mm (overrides unit options and auto-sizing)')
    parser.add_argument('--height', type=float, default=12,
                        help='Label height in mm (default: 12)')
    parser.add_argument('--base-depth', type=float, default=0.4,
                        help='Base layer depth in mm (default: 0.4)')
    parser.add_argument('--text-depth', type=float, default=0.4,
                        help='Text extrusion depth in mm (default: 0.4)')
    parser.add_argument('--border', '-b', action='store_true', default=True,
                        help='Add border frame around label (default: on)')
    parser.add_argument('--no-border', dest='border', action='store_false',
                        help='Remove border frame from label')
    parser.add_argument('--output', '-o', dest='output_file',
                        help='Output filename (default: <text>.<format>)')
    parser.add_argument('--output-dir', '-d', dest='output_dir', default='generated',
                        help='Output directory (default: generated)')
    parser.add_argument('--format', choices=['3mf', 'stl'], default='3mf',
                        help='Output format: 3mf (multi-color) or stl (legacy). Default: 3mf')

    args = parser.parse_args()

    # Validate input: need either text or file
    if not args.text and not args.input_file:
        parser.error("Either provide text argument or use -f/--file")

    # Determine sizing mode
    has_unit = args.lu is not None or args.cu is not None or args.mu is not None
    use_auto = args.width is None and not has_unit and not args.no_auto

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
                if line:
                    labels.append(line)
        if not labels:
            print(f"Error: No labels found in {args.input_file}")
            sys.exit(1)
        print(f"Found {len(labels)} labels in {args.input_file}")
        if use_auto:
            print("Using auto-sizing for optimal stroke width\n")
        else:
            print()
    else:
        labels.append(args.text)

    # Generate all labels
    success_count = 0
    for label_text in labels:
        # Preview LU if auto-sizing
        if use_auto:
            calc = LabelService.preview_lu(label_text, args.height)
            if calc.required_lu > 1:
                print(f"Auto-sized '{label_text}' to {calc.required_lu} LU "
                      f"(stroke: {calc.estimated_stroke_mm:.2f}mm)")

        # Generate the label
        print(f"\n{'='*60}")
        print(f"Multiboard Label Generator")
        print(f"{'='*60}")
        print(f"Text: {label_text}")

        # Determine output filename
        output_file = None
        if args.output_file and len(labels) == 1:
            output_file = args.output_file

        result = LabelService.generate_label(
            text=label_text,
            lu=args.lu,
            cu=args.cu,
            mu=args.mu,
            auto_size=use_auto,
            width=args.width,
            height=args.height,
            base_depth=args.base_depth,
            text_depth=args.text_depth,
            border=args.border,
            output_dir=output_dir,
            output_file=output_file,
            return_bytes=False,
            format=args.format
        )

        if result.success:
            print(f"Dimensions: {result.lu_used * LabelGenerator.LU_WIDTH:.0f}mm x {args.height}mm x "
                  f"{args.base_depth + args.text_depth}mm")
            print(f"  Base depth: {args.base_depth}mm")
            print(f"  Text depth: {args.text_depth}mm")
            print(f"  Border: {'Yes' if args.border else 'No'}")
            print(f"Output: {result.file_path}")
            print(f"{'='*60}\n")
            print(f"Success!")
            print(f"  File: {result.file_path}")
            print(f"  Size: {result.file_size_kb:.1f} KB")
            print(f"  Vertices: {result.vertex_count}")
            print(f"  Faces: {result.face_count}\n")
            success_count += 1
        else:
            print(f"Error: {result.error_message}")

    if len(labels) > 1:
        print(f"\n{'='*60}")
        print(f"Generated {success_count}/{len(labels)} labels in {output_dir}/")
        print(f"{'='*60}")


if __name__ == '__main__':
    main()
