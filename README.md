# Multiboard Label Generator

Generate 3D-printable labels for Multiboard storage systems.

**Default format: 3MF** - Supports multiple objects for multi-color printing in Bambu Studio and other slicers.

## Installation

```bash
pip install -r requirements.txt
```

Or install dependencies manually:
```bash
pip install trimesh numpy Pillow scipy networkx flask
```

## Width Units

The generator supports three unit types for specifying label width:

| Unit | Abbreviation | Width | Description |
|------|--------------|-------|-------------|
| Label Unit | LU | 28mm | Standard small drawer label width |
| Cell Unit | CU | 50mm | Official Multiboard cell size |
| Multiboard Unit | MU | 25mm | Tile grid spacing |

## Usage

### Web Interface

Start the web server:
```bash
python app.py
```

Then open http://127.0.0.1:5000 in your browser. The web interface provides:
- Single label generation with live preview
- Batch generation from multiple labels
- All customization options (LU/CU/MU/mm, height, border, etc.)
- Direct 3MF download (multi-object format for multi-color printing)

### Command Line - Basic Usage

```bash
# Generate a single label (auto-sized for optimal stroke width)
py label-generator.py "Tools"

# Output: generated/Tools.3mf (default 3MF format)
```

### Auto-Sizing

By default, labels are automatically sized to ensure text strokes are thick enough for multi-color printing with filament changes. The generator calculates the minimum LU (Label Units) needed for reliable printing with a 0.4mm nozzle.

```bash
# Auto-sized based on text length
py label-generator.py "E Screwdriver"
# Output: Auto-sized 'E Screwdriver' to 3 LU (stroke: 1.20mm)

# Disable auto-sizing (force 1 LU)
py label-generator.py "E Screwdriver" --no-auto

# Fixed LU width (disables auto-sizing)
py label-generator.py "E Screwdriver" --lu 2
```

### Options

| Option | Short | Description | Default |
|--------|-------|-------------|---------|
| `--lu` | `-l` | Label Units for width (1 LU = 28mm) | auto |
| `--cu` | `-c` | Cell Units for width (1 CU = 50mm) | - |
| `--mu` | `-m` | Multiboard Units for width (1 MU = 25mm) | - |
| `--no-auto` | - | Disable auto-sizing, use 1 LU | - |
| `--file` | `-f` | Text file with labels (one per line) | - |
| `--width` | - | Label width in mm (overrides unit options) | - |
| `--height` | - | Label height in mm | 12 |
| `--base-depth` | - | Base layer thickness in mm | 0.4 |
| `--text-depth` | - | Text extrusion depth in mm | 0.4 |
| `--border` | `-b` | Add border frame (default: on) | on |
| `--no-border` | - | Remove border frame | - |
| `--format` | - | Output format: `3mf` or `stl` | `3mf` |
| `--output` | `-o` | Output filename | `<text>.<format>` |
| `--output-dir` | `-d` | Output directory | `generated` |

### Examples

```bash
# Auto-sized label (recommended) - outputs 3MF by default
py label-generator.py "Screws"

# Force 2 LU wide label (56mm x 12mm)
py label-generator.py "Wood Screws" --lu 2

# Force 1 CU wide label (50mm x 12mm)
py label-generator.py "Electronics" --cu 1

# Force 2 MU wide label (50mm x 12mm)
py label-generator.py "Bolts" --mu 2

# Custom dimensions in mm (overrides all sizing)
py label-generator.py "Custom" --width 40 --height 15

# Custom output filename
py label-generator.py "Bolts" -o my_bolts_label.3mf

# Different output directory
py label-generator.py "Nuts" -d ./my_labels

# Batch generation from file (each label auto-sized)
py label-generator.py -f labels.txt

# Batch with fixed 2 LU width
py label-generator.py -f labels.txt --lu 2

# Adjust layer depths for different print settings
py label-generator.py "Tools" --base-depth 0.6 --text-depth 0.6

# Without border
py label-generator.py "Tools" --no-border

# Use legacy STL format (single combined mesh)
py label-generator.py "Tools" --format stl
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
- **Label Unit (LU):** 28mm (standard small drawer label)
- **Cell Unit (CU):** 50mm (official Multiboard cell)
- **Multiboard Unit (MU):** 25mm (tile grid spacing)
- **Minimum stroke:** 0.45mm (for reliable filament change printing)

### Output Formats

| Format | Description |
|--------|-------------|
| **3MF** (default) | Two separate objects (base + text/border) for multi-color printing. Properly supported by Bambu Studio and modern slicers. |
| **STL** (legacy) | Single combined mesh. Use only if your slicer doesn't support 3MF. |

## Print Settings

Recommended settings for Bambu P1S or similar FDM printers:

- **Layer height:** 0.2mm
- **Nozzle:** 0.4mm
- **Infill:** 100% (for small labels)
- **Material:** PLA or PETG
- **Supports:** Not required

### Multi-Color Printing

For multi-color labels (different color text):
1. Use auto-sizing (default) to ensure text is thick enough
2. Import the 3MF file into Bambu Studio - base and text will be separate objects
3. Assign different colors to each object
4. Text strokes >= 0.45mm will print reliably

**Why 3MF?** The 3MF format properly supports multiple objects, allowing slicers to recognize the base and text as separate parts. STL format combines everything into a single mesh, making color separation difficult.

## Project Architecture

```
MultibinLabelGen/
├── label_service.py      # Business logic module (shared by CLI and web)
├── label-generator.py    # Command-line interface
├── app.py                # Flask web application
├── templates/
│   └── index.html        # Web UI template
├── generated/            # Output directory for 3MF/STL files
├── requirements.txt      # Python dependencies
└── README.md
```

### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Web interface |
| `/api/preview` | POST | Preview LU calculation for text |
| `/api/generate` | POST | Generate and download single label (3MF or STL) |
| `/api/generate-batch` | POST | Generate multiple labels to /generated |
| `/api/info` | GET | Get generator configuration info (includes unit widths, formats) |

### Using the Business Module

The `label_service.py` module can be imported directly for custom integrations:

```python
from label_service import LabelService, LabelGenerator

# Generate a label with auto-sizing (default 3MF format)
result = LabelService.generate_label(
    text="My Label",
    auto_size=True,
    border=True,
    return_bytes=True,
    format='3mf'  # default, multi-object for multi-color printing
)

if result.success:
    with open("output.3mf", "wb") as f:
        f.write(result.stl_data)

# Generate with specific unit size (STL format)
result = LabelService.generate_label(
    text="Tools",
    lu=2,        # 2 Label Units = 56mm
    # cu=1,      # or 1 Cell Unit = 50mm
    # mu=2,      # or 2 Multiboard Units = 50mm
    return_bytes=True,
    format='stl'  # legacy single-mesh format
)

# Preview LU requirements
calc = LabelService.preview_lu("Long Text Here")
print(f"Requires {calc.required_lu} LU, stroke: {calc.estimated_stroke_mm}mm")

# Access unit constants
print(f"LU width: {LabelGenerator.LU_WIDTH}mm")  # 28mm
print(f"CU width: {LabelGenerator.CU_WIDTH}mm")  # 50mm
print(f"MU width: {LabelGenerator.MU_WIDTH}mm")  # 25mm
```
