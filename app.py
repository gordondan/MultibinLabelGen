"""
Multiboard Label Generator - Web Application

A Flask web app for generating 3D-printable STL labels for Multiboard storage systems.
"""

from flask import Flask, render_template, request, jsonify, send_file, Response
from pathlib import Path
import io

from label_service import LabelService, LabelConfig, LabelGenerator

app = Flask(__name__)

# Configuration
GENERATED_DIR = Path("generated")
GENERATED_DIR.mkdir(exist_ok=True)


@app.route("/")
def index():
    """Main page with label generation form"""
    return render_template("index.html")


@app.route("/api/preview", methods=["POST"])
def preview():
    """
    Preview LU (Label Unit) calculation for given text.

    Request JSON:
        {
            "text": "Label Text",
            "height": 12.0  // optional
        }

    Response JSON:
        {
            "required_lu": 2,
            "estimated_stroke_mm": 1.2,
            "text_width_mm": 45.5,
            "label_width_mm": 56
        }
    """
    data = request.get_json() or {}
    text = data.get("text", "").strip()
    height = float(data.get("height", 12.0))

    if not text:
        return jsonify({"error": "Text is required"}), 400

    calc = LabelService.preview_lu(text, height)

    return jsonify({
        "required_lu": calc.required_lu,
        "estimated_stroke_mm": round(calc.estimated_stroke_mm, 2),
        "text_width_mm": round(calc.text_width_mm, 2),
        "label_width_mm": calc.required_lu * LabelGenerator.LU_WIDTH
    })


@app.route("/api/generate", methods=["POST"])
def generate():
    """
    Generate a label and return 3MF file (or STL if requested).

    3MF format is used by default because it properly supports multiple objects
    for multi-color printing. STL format combines everything into a single mesh.

    Request JSON:
        {
            "text": "Label Text",
            "width_mode": "lu",       // "lu", "cu", "mu", or "mm"
            "lu": 1,                  // Used when width_mode is "lu" (1 LU = 28mm)
            "cu": 1,                  // Used when width_mode is "cu" (1 CU = 50mm)
            "mu": 1,                  // Used when width_mode is "mu" (1 MU = 25mm)
            "width": null,            // Used when width_mode is "mm"
            "auto_size": true,        // Auto-size for optimal stroke
            "height": 12.0,
            "base_depth": 0.4,
            "text_depth": 0.4,
            "border": true,
            "format": "3mf"           // "3mf" (default) or "stl"
        }

    Response: 3MF/STL file download or JSON error
    """
    data = request.get_json() or {}
    text = data.get("text", "").strip()

    if not text:
        return jsonify({"error": "Text is required"}), 400

    # Parse width mode (lu, cu, mu, or mm)
    width_mode = data.get("width_mode", "lu")
    width = None
    lu = None
    cu = None
    mu = None

    if width_mode == "mm":
        width_val = data.get("width")
        if width_val is not None:
            width = float(width_val)
    elif width_mode == "cu":
        cu_val = data.get("cu")
        if cu_val is not None:
            cu = int(cu_val)
    elif width_mode == "mu":
        mu_val = data.get("mu")
        if mu_val is not None:
            mu = int(mu_val)
    else:  # Default to lu
        lu_val = data.get("lu")
        if lu_val is not None:
            lu = int(lu_val)

    auto_size = data.get("auto_size", True)
    height = float(data.get("height", 12.0))
    base_depth = float(data.get("base_depth", 0.4))
    text_depth = float(data.get("text_depth", 0.4))
    border = data.get("border", True)
    output_format = data.get("format", "3mf").lower()

    # Validate format
    if output_format not in ("3mf", "stl"):
        output_format = "3mf"

    # Generate label
    result = LabelService.generate_label(
        text=text,
        lu=lu,
        cu=cu,
        mu=mu,
        auto_size=auto_size,
        width=width,
        height=height,
        base_depth=base_depth,
        text_depth=text_depth,
        border=border,
        return_bytes=True,
        format=output_format
    )

    if not result.success:
        return jsonify({"error": result.error_message}), 400

    # Return file with appropriate MIME type
    if output_format == "3mf":
        mimetype = "model/3mf"
    else:
        mimetype = "application/sla"

    return Response(
        result.stl_data,
        mimetype=mimetype,
        headers={
            "Content-Disposition": f"attachment; filename={result.filename}",
            "Content-Length": len(result.stl_data)
        }
    )


@app.route("/api/generate-combined", methods=["POST"])
def generate_combined():
    """
    Generate all labels in a single 3MF file with one base and one text layer.
    
    The file is named with a human-readable date (e.g., labels_2025-01-05_1430.3mf).
    All base layers are combined into a single mesh, and all text/border layers
    are combined into another mesh for easy multi-color printing.

    Request JSON:
        {
            "texts": ["Label 1", "Label 2", ...],
            "width_mode": "lu",
            "lu": null,
            "auto_size": true,
            ...
        }

    Response: 3MF file download or JSON error
    """
    data = request.get_json() or {}
    texts = data.get("texts", [])

    if not texts:
        return jsonify({"error": "texts array is required"}), 400

    # Parse width mode (lu, cu, mu, or mm)
    width_mode = data.get("width_mode", "lu")
    width = None
    lu = None
    cu = None
    mu = None

    if width_mode == "mm":
        width_val = data.get("width")
        if width_val is not None:
            width = float(width_val)
    elif width_mode == "cu":
        cu_val = data.get("cu")
        if cu_val is not None:
            cu = int(cu_val)
    elif width_mode == "mu":
        mu_val = data.get("mu")
        if mu_val is not None:
            mu = int(mu_val)
    else:  # Default to lu
        lu_val = data.get("lu")
        if lu_val is not None:
            lu = int(lu_val)

    auto_size = data.get("auto_size", True)
    height = float(data.get("height", 12.0))
    base_depth = float(data.get("base_depth", 0.4))
    text_depth = float(data.get("text_depth", 0.4))
    border = data.get("border", True)

    # Generate combined 3MF
    result = LabelService.generate_combined_3mf(
        texts=texts,
        lu=lu,
        cu=cu,
        mu=mu,
        auto_size=auto_size,
        width=width,
        height=height,
        base_depth=base_depth,
        text_depth=text_depth,
        border=border
    )

    if not result.success:
        return jsonify({"error": result.error_message}), 400

    return Response(
        result.stl_data,
        mimetype="model/3mf",
        headers={
            "Content-Disposition": f"attachment; filename={result.filename}",
            "Content-Length": len(result.stl_data)
        }
    )


@app.route("/api/generate-batch", methods=["POST"])
def generate_batch():
    """
    Generate multiple labels and save to generated directory.

    Request JSON:
        {
            "texts": ["Label 1", "Label 2", ...],
            "width_mode": "lu",       // "lu", "cu", "mu", or "mm"
            "lu": null,
            "auto_size": true,
            "format": "3mf",          // "3mf" (default) or "stl"
            ...
        }

    Response JSON:
        {
            "success": true,
            "count": 5,
            "results": [
                {"text": "Label 1", "filename": "Label_1.3mf", "success": true},
                ...
            ]
        }
    """
    data = request.get_json() or {}
    texts = data.get("texts", [])

    if not texts:
        return jsonify({"error": "texts array is required"}), 400

    # Parse width mode (lu, cu, mu, or mm)
    width_mode = data.get("width_mode", "lu")
    width = None
    lu = None
    cu = None
    mu = None

    if width_mode == "mm":
        width_val = data.get("width")
        if width_val is not None:
            width = float(width_val)
    elif width_mode == "cu":
        cu_val = data.get("cu")
        if cu_val is not None:
            cu = int(cu_val)
    elif width_mode == "mu":
        mu_val = data.get("mu")
        if mu_val is not None:
            mu = int(mu_val)
    else:  # Default to lu
        lu_val = data.get("lu")
        if lu_val is not None:
            lu = int(lu_val)

    auto_size = data.get("auto_size", True)
    height = float(data.get("height", 12.0))
    base_depth = float(data.get("base_depth", 0.4))
    text_depth = float(data.get("text_depth", 0.4))
    border = data.get("border", True)
    output_format = data.get("format", "3mf").lower()

    # Validate format
    if output_format not in ("3mf", "stl"):
        output_format = "3mf"

    results = []
    success_count = 0

    for text in texts:
        text = text.strip()
        if not text:
            continue

        result = LabelService.generate_label(
            text=text,
            lu=lu,
            cu=cu,
            mu=mu,
            auto_size=auto_size,
            width=width,
            height=height,
            base_depth=base_depth,
            text_depth=text_depth,
            border=border,
            output_dir=GENERATED_DIR,
            return_bytes=False,
            format=output_format
        )

        results.append({
            "text": text,
            "filename": result.filename,
            "success": result.success,
            "error": result.error_message,
            "lu_used": result.lu_used if result.success else None
        })

        if result.success:
            success_count += 1

    return jsonify({
        "success": success_count == len(results),
        "count": success_count,
        "total": len(results),
        "results": results
    })


@app.route("/api/info")
def info():
    """Return generator configuration info"""
    return jsonify({
        "default_dimensions": {
            "width_mm": LabelGenerator.LU_WIDTH,
            "height_mm": 12,
            "base_depth_mm": 0.4,
            "text_depth_mm": 0.4,
            "total_depth_mm": 0.8
        },
        "units": {
            "lu_width_mm": LabelGenerator.LU_WIDTH,  # Label Unit = 28mm
            "cu_width_mm": LabelGenerator.CU_WIDTH,  # Cell Unit = 50mm
            "mu_width_mm": LabelGenerator.MU_WIDTH   # Multiboard Unit = 25mm
        },
        "formats": {
            "default": "3mf",
            "supported": ["3mf", "stl"],
            "notes": {
                "3mf": "Multi-object support for multi-color printing (recommended)",
                "stl": "Single combined mesh (legacy format)"
            }
        },
        "min_stroke_mm": LabelGenerator.MIN_STROKE_WIDTH,
        "version": "2.0.0"
    })


if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
