# Multiboard Label Generator

Generate 3D-printable STL labels for Multiboard storage systems.

## Installation

```bash
pip install trimesh numpy Pillow scipy
```

## Usage

### Basic Usage

```bash
# Generate a single label
py label-generator.py "Tools"

# Output: generated/Tools.stl
```

### Options

| Option | Short | Description | Default |
|--------|-------|-------------|---------|
| `--cu` | `-c` | Cell units for width (1 CU = 28mm) | 1 |
| `--file` | `-f` | Text file with labels (one per line) | - |
| `--width` | - | Label width in mm (overrides -c) | 28 |
| `--height` | - | Label height in mm | 12 |
| `--base-height` | - | Base layer thickness in mm | 0.4 |
| `--text-height` | - | Text extrusion height in mm | 0.4 |
| `--output` | `-o` | Output filename | `<text>.stl` |
| `--output-dir` | `-d` | Output directory | `generated` |

### Examples

```bash
# Standard 1 CU label (28mm x 12mm)
py label-generator.py "Screws"

# Wide 2 CU label (56mm x 12mm)
py label-generator.py "Wood Screws" -c 2

# Extra wide 3 CU label (84mm x 12mm)
py label-generator.py "Electrical Components" -c 3

# Custom dimensions
py label-generator.py "Custom" --width 40 --height 15

# Custom output filename
py label-generator.py "Bolts" -o my_bolts_label.stl

# Different output directory
py label-generator.py "Nuts" -d ./my_labels

# Batch generation from file
py label-generator.py -f labels.txt

# Batch generation with 2 CU width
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

## Print Settings

Recommended settings for Bambu P1S or similar FDM printers:

- **Layer height:** 0.2mm
- **Nozzle:** 0.4mm
- **Infill:** 100% (for small labels)
- **Material:** PLA or PETG
- **Supports:** Not required
