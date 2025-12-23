# Multiboard Label Generator

Generate 3D-printable STL labels for Multiboard storage systems.

## Installation

```bash
pip install trimesh numpy Pillow scipy
```

## Usage

### Basic Usage

```bash
# Generate a single label (auto-sized for optimal stroke width)
py label-generator.py "Tools"

# Output: generated/Tools.stl
```

### Auto-Sizing

By default, labels are automatically sized to ensure text strokes are thick enough for multi-color printing with filament changes. The generator calculates the minimum CU (cell units) needed for reliable printing with a 0.4mm nozzle.

```bash
# Auto-sized based on text length
py label-generator.py "E Screwdriver"
# Output: Auto-sized 'E Screwdriver' to 3 CU (stroke: 1.20mm)

# Disable auto-sizing (force 1 CU)
py label-generator.py "E Screwdriver" --no-auto

# Fixed CU width (disables auto-sizing)
py label-generator.py "E Screwdriver" -c 2
```

### Options

| Option | Short | Description | Default |
|--------|-------|-------------|---------|
| `--cu` | `-c` | Fixed cell units for width (disables auto-sizing) | auto |
| `--no-auto` | - | Disable auto-sizing, use 1 CU | - |
| `--file` | `-f` | Text file with labels (one per line) | - |
| `--width` | - | Label width in mm (overrides -c and auto) | - |
| `--height` | - | Label height in mm | 12 |
| `--base-height` | - | Base layer thickness in mm | 0.4 |
| `--text-height` | - | Text extrusion height in mm | 0.4 |
| `--output` | `-o` | Output filename | `<text>.stl` |
| `--output-dir` | `-d` | Output directory | `generated` |

### Examples

```bash
# Auto-sized label (recommended)
py label-generator.py "Screws"

# Force 2 CU wide label (56mm x 12mm)
py label-generator.py "Wood Screws" -c 2

# Force 3 CU wide label (84mm x 12mm)
py label-generator.py "Electrical Components" -c 3

# Custom dimensions (overrides all sizing)
py label-generator.py "Custom" --width 40 --height 15

# Custom output filename
py label-generator.py "Bolts" -o my_bolts_label.stl

# Different output directory
py label-generator.py "Nuts" -d ./my_labels

# Batch generation from file (each label auto-sized)
py label-generator.py -f labels.txt

# Batch with fixed 2 CU width
py label-generator.py -f labels.txt -c 2

# Adjust layer heights for different print settings
py label-generator.py "Tools" --base-height 0.6 --text-height 0.6
```

### Batch File Format

Create a text file with one label per line:

```
Screws
Bolts
Washers
Nuts
Wood Screws
Machine Screws
```

Then generate all labels:

```bash
py label-generator.py -f labels.txt
```

## Label Specifications

- **Default size:** 28mm x 12mm x 0.8mm
- **Base layer:** 0.4mm (flat base for bed adhesion)
- **Text layer:** 0.4mm (raised text)
- **Cell unit (CU):** 28mm width increments
- **Minimum stroke:** 0.45mm (for reliable filament change printing)

## Print Settings

Recommended settings for Bambu P1S or similar FDM printers:

- **Layer height:** 0.2mm
- **Nozzle:** 0.4mm
- **Infill:** 100% (for small labels)
- **Material:** PLA or PETG
- **Supports:** Not required

### Multi-Color Printing

For filament change labels (different color text):
1. Use auto-sizing (default) to ensure text is thick enough
2. Slice the STL and add a filament change at the text layer (0.4mm)
3. Text strokes >= 0.45mm will print reliably with color changes
