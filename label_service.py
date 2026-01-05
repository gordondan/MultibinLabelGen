"""
Label Service - Business logic module for Multiboard Label Generator

This module provides the core functionality for generating 3D-printable STL labels,
shared between the command-line interface and web application.
"""

import io
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, Tuple, List

try:
    import numpy as np
    import trimesh
    from PIL import Image, ImageDraw, ImageFont
except ImportError as e:
    raise ImportError(
        f"Missing required package: {e}. Install with: pip install trimesh numpy Pillow scipy"
    )


@dataclass
class LabelConfig:
    """Configuration for label generation"""
    width: float = 28.0  # Width in mm (1 LU = 28mm)
    height: float = 12.0  # Height in mm
    base_depth: float = 0.4  # Base layer thickness in mm
    text_depth: float = 0.4  # Text extrusion depth in mm
    border: bool = True  # Add border frame (default on)
    border_width_ratio: float = 0.07  # Border width as ratio of height

    @property
    def total_depth(self) -> float:
        return self.base_depth + self.text_depth

    @property
    def lu_count(self) -> float:
        """Label Units used (1 LU = 28mm)"""
        return self.width / 28.0


@dataclass
class LabelResult:
    """Result of label generation"""
    success: bool
    filename: str
    file_path: Optional[str] = None
    stl_data: Optional[bytes] = None
    file_size_kb: float = 0.0
    vertex_count: int = 0
    face_count: int = 0
    error_message: Optional[str] = None
    lu_used: float = 1.0  # Label Units used (1 LU = 28mm)
    stroke_width_mm: float = 0.0


@dataclass
class LuCalculation:
    """Result of LU (Label Unit) calculation for text"""
    required_lu: int
    estimated_stroke_mm: float
    text_width_mm: float


class LabelGenerator:
    """Generate Multiboard-compatible labels"""

    # Unit width constants in mm
    LU_WIDTH = 28   # 1 Label Unit = 28mm (small drawer label width)
    CU_WIDTH = 50   # 1 Cell Unit = 50mm (official Multiboard cell)
    MU_WIDTH = 25   # 1 Multiboard Unit = 25mm (tile grid spacing)

    MIN_STROKE_WIDTH = 0.45  # Minimum stroke width in mm for reliable printing

    def __init__(self, config: Optional[LabelConfig] = None):
        self.config = config or LabelConfig()

    @classmethod
    def calculate_required_lu(cls, text: str, height: float = 12.0,
                               min_stroke: float = None) -> LuCalculation:
        """
        Calculate required LU (Label Units) for text to have printable stroke width.

        Args:
            text: The text to measure
            height: Label height in mm
            min_stroke: Minimum stroke width in mm (default: MIN_STROKE_WIDTH)

        Returns:
            LuCalculation with required_lu, estimated_stroke_mm, text_width_mm
        """
        if min_stroke is None:
            min_stroke = cls.MIN_STROKE_WIDTH

        # Load font at reference size to measure text proportions
        font_size = 100
        font = cls._load_font_static(font_size)

        # Measure text
        temp_img = Image.new('L', (2000, 500), color=0)
        temp_draw = ImageDraw.Draw(temp_img)
        bbox = temp_draw.textbbox((0, 0), text, font=font)

        text_width_px = bbox[2] - bbox[0]
        text_height_px = bbox[3] - bbox[1]

        if text_width_px == 0 or text_height_px == 0:
            return LuCalculation(required_lu=1, estimated_stroke_mm=0, text_width_mm=0)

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

        # Calculate LU (Label Units) needed
        required_lu = max(1, int(np.ceil(required_label_width_mm / cls.LU_WIDTH)))

        # Now calculate actual stroke at this LU
        actual_label_width = required_lu * cls.LU_WIDTH
        actual_text_width = actual_label_width * 0.85

        # Check if width or height constrained
        scale_by_width = actual_text_width / (text_width_px / font_size * rendered_height_mm / (text_height_px / font_size))
        scale_by_height = 1.0

        if scale_by_width < scale_by_height:
            actual_rendered_height = rendered_height_mm * scale_by_width
        else:
            actual_rendered_height = rendered_height_mm

        actual_stroke = actual_rendered_height * stroke_ratio

        # If stroke too thin, increase LU
        while actual_stroke < min_stroke and required_lu < 10:
            required_lu += 1
            actual_label_width = required_lu * cls.LU_WIDTH
            actual_text_width = actual_label_width * 0.85

            width_scale = actual_text_width / required_text_width_mm
            if width_scale >= 1.0:
                actual_rendered_height = rendered_height_mm
            else:
                actual_rendered_height = rendered_height_mm * width_scale

            actual_stroke = actual_rendered_height * stroke_ratio

        return LuCalculation(
            required_lu=required_lu,
            estimated_stroke_mm=actual_stroke,
            text_width_mm=required_text_width_mm
        )

    @staticmethod
    def _load_font_static(size: int):
        """Static version of font loading"""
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

    def _load_font(self, size: int):
        """Load system font, with fallbacks"""
        return self._load_font_static(size)

    def _create_base_mesh(self) -> trimesh.Trimesh:
        """Create the base layer of the label"""
        box = trimesh.creation.box(
            extents=[self.config.width, self.config.height, self.config.base_depth]
        )
        box.apply_translation([0, 0, self.config.base_depth / 2])
        return box

    def _create_border_mesh(self) -> trimesh.Trimesh:
        """Create a border frame on the text layer"""
        border_width = self.config.height * self.config.border_width_ratio
        z_center = self.config.base_depth + self.config.text_depth / 2

        meshes = []

        # Top border
        top = trimesh.creation.box(extents=[self.config.width, border_width, self.config.text_depth])
        top.apply_translation([0, self.config.height / 2 - border_width / 2, z_center])
        meshes.append(top)

        # Bottom border
        bottom = trimesh.creation.box(extents=[self.config.width, border_width, self.config.text_depth])
        bottom.apply_translation([0, -self.config.height / 2 + border_width / 2, z_center])
        meshes.append(bottom)

        # Left border
        inner_height = self.config.height - 2 * border_width
        left = trimesh.creation.box(extents=[border_width, inner_height, self.config.text_depth])
        left.apply_translation([-self.config.width / 2 + border_width / 2, 0, z_center])
        meshes.append(left)

        # Right border
        right = trimesh.creation.box(extents=[border_width, inner_height, self.config.text_depth])
        right.apply_translation([self.config.width / 2 - border_width / 2, 0, z_center])
        meshes.append(right)

        return trimesh.util.concatenate(meshes)

    def _text_to_binary_image(self, text: str, resolution: int = 80) -> np.ndarray:
        """Render text to a high-resolution binary image"""
        aspect = self.config.width / self.config.height
        img_height = resolution
        img_width = int(resolution * aspect)

        font_size = int(resolution * 0.8)
        font = self._load_font(font_size)

        # Measure text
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

        # Create final image
        img = Image.new('L', (img_width, img_height), color=0)
        draw = ImageDraw.Draw(img)
        draw.text(
            (img_width / 2, img_height / 2),
            text,
            fill=255,
            font=font,
            anchor="mm"
        )

        img_array = np.array(img, dtype=np.float32) / 255.0
        return (img_array > 0.5).astype(np.float32)

    def _binary_image_to_mesh(self, binary: np.ndarray) -> trimesh.Trimesh:
        """Convert binary image to solid extruded 3D mesh"""
        h, w = binary.shape
        scale_x = self.config.width / w
        scale_y = self.config.height / h

        vertices = []
        faces = []

        text_pixels = np.argwhere(binary > 0.5)

        if len(text_pixels) == 0:
            raise ValueError("No text pixels found in image")

        for py, px in text_pixels:
            x0 = px * scale_x - self.config.width / 2
            x1 = (px + 1) * scale_x - self.config.width / 2
            y0 = (h - py - 1) * scale_y - self.config.height / 2
            y1 = (h - py) * scale_y - self.config.height / 2
            z0 = self.config.base_depth
            z1 = self.config.base_depth + self.config.text_depth

            v_offset = len(vertices)
            vertices.extend([
                [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
                [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
            ])

            # 12 triangular faces
            faces.extend([
                [v_offset + 4, v_offset + 5, v_offset + 6],
                [v_offset + 4, v_offset + 6, v_offset + 7],
                [v_offset + 0, v_offset + 2, v_offset + 1],
                [v_offset + 0, v_offset + 3, v_offset + 2],
                [v_offset + 0, v_offset + 1, v_offset + 5],
                [v_offset + 0, v_offset + 5, v_offset + 4],
                [v_offset + 2, v_offset + 3, v_offset + 7],
                [v_offset + 2, v_offset + 7, v_offset + 6],
                [v_offset + 0, v_offset + 4, v_offset + 7],
                [v_offset + 0, v_offset + 7, v_offset + 3],
                [v_offset + 1, v_offset + 2, v_offset + 6],
                [v_offset + 1, v_offset + 6, v_offset + 5],
            ])

        vertices = np.array(vertices, dtype=np.float64)
        faces = np.array(faces, dtype=np.int64)

        mesh = trimesh.Trimesh(vertices=vertices, faces=faces, process=True)
        mesh.merge_vertices()

        return mesh

    def generate_3mf_bytes(self, text: str) -> LabelResult:
        """
        Generate 3MF data as bytes (for web streaming).

        Creates two separate objects in the 3MF:
        1. Base layer (for one color)
        2. Text + border layer (for second color)

        3MF format properly supports multiple objects, unlike STL.

        Args:
            text: Text to render on label

        Returns:
            LabelResult with stl_data bytes (actually 3MF data)
        """
        if not text or not text.strip():
            return LabelResult(
                success=False,
                filename="",
                error_message="Text cannot be empty"
            )

        safe_text = "".join(c for c in text if c.isalnum() or c in " -_")[:20]
        filename = f"{safe_text.strip().replace(' ', '_')}.3mf"

        try:
            # Generate base mesh (object 1)
            base_mesh = self._create_base_mesh()
            base_mesh.merge_vertices()
            base_mesh.update_faces(base_mesh.nondegenerate_faces())

            # Generate text mesh
            binary_image = self._text_to_binary_image(text)
            text_mesh = self._binary_image_to_mesh(binary_image)

            # Combine text and border into single mesh (object 2)
            if self.config.border:
                border_mesh = self._create_border_mesh()
                text_layer_mesh = trimesh.util.concatenate([text_mesh, border_mesh])
            else:
                text_layer_mesh = text_mesh

            text_layer_mesh.merge_vertices()
            text_layer_mesh.update_faces(text_layer_mesh.nondegenerate_faces())

            # Create a Scene with named objects for 3MF export
            scene = trimesh.Scene()
            scene.add_geometry(base_mesh, geom_name="base")
            scene.add_geometry(text_layer_mesh, geom_name="text")

            # Export to 3MF bytes
            buffer = io.BytesIO()
            scene.export(buffer, file_type='3mf')
            data = buffer.getvalue()

            total_vertices = len(base_mesh.vertices) + len(text_layer_mesh.vertices)
            total_faces = len(base_mesh.faces) + len(text_layer_mesh.faces)

            return LabelResult(
                success=True,
                filename=filename,
                stl_data=data,
                file_size_kb=len(data) / 1024,
                vertex_count=total_vertices,
                face_count=total_faces,
                lu_used=self.config.lu_count,
                stroke_width_mm=0
            )

        except Exception as e:
            return LabelResult(
                success=False,
                filename=filename,
                error_message=str(e)
            )

    def generate_stl_bytes(self, text: str) -> LabelResult:
        """
        Generate STL data as bytes (single combined mesh).

        Note: STL format doesn't support multiple objects. For multi-color
        printing, use generate_3mf_bytes() instead.

        Args:
            text: Text to render on label

        Returns:
            LabelResult with stl_data bytes
        """
        if not text or not text.strip():
            return LabelResult(
                success=False,
                filename="",
                error_message="Text cannot be empty"
            )

        safe_text = "".join(c for c in text if c.isalnum() or c in " -_")[:20]
        filename = f"{safe_text.strip().replace(' ', '_')}.stl"

        try:
            # Generate base mesh
            base_mesh = self._create_base_mesh()
            base_mesh.merge_vertices()
            base_mesh.update_faces(base_mesh.nondegenerate_faces())

            # Generate text mesh
            binary_image = self._text_to_binary_image(text)
            text_mesh = self._binary_image_to_mesh(binary_image)

            # Combine text and border
            if self.config.border:
                border_mesh = self._create_border_mesh()
                text_layer_mesh = trimesh.util.concatenate([text_mesh, border_mesh])
            else:
                text_layer_mesh = text_mesh

            text_layer_mesh.merge_vertices()
            text_layer_mesh.update_faces(text_layer_mesh.nondegenerate_faces())

            # Combine into single mesh
            combined = trimesh.util.concatenate([base_mesh, text_layer_mesh])

            # Export to bytes
            stl_buffer = io.BytesIO()
            combined.export(stl_buffer, file_type='stl_ascii')
            stl_data = stl_buffer.getvalue()

            return LabelResult(
                success=True,
                filename=filename,
                stl_data=stl_data,
                file_size_kb=len(stl_data) / 1024,
                vertex_count=len(combined.vertices),
                face_count=len(combined.faces),
                lu_used=self.config.lu_count,
                stroke_width_mm=0
            )

        except Exception as e:
            return LabelResult(
                success=False,
                filename=filename,
                error_message=str(e)
            )

    def generate_file(self, text: str, output_file: str = None,
                      output_dir: Path = None, format: str = '3mf') -> LabelResult:
        """
        Generate label file and save to disk.

        Args:
            text: Text to render on label
            output_file: Output filename (default: <text>.<format>)
            output_dir: Output directory
            format: Output format ('3mf' or 'stl'). Default '3mf' for multi-color support.

        Returns:
            LabelResult with file_path
        """
        if format == '3mf':
            result = self.generate_3mf_bytes(text)
        else:
            result = self.generate_stl_bytes(text)

        if not result.success:
            return result

        # Determine output path
        if output_file is None:
            output_file = result.filename

        if output_dir:
            output_path = output_dir / output_file
        else:
            output_path = Path(output_file)

        # Write file
        try:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'wb') as f:
                f.write(result.stl_data)

            result.file_path = str(output_path)
            return result

        except Exception as e:
            result.success = False
            result.error_message = f"Failed to write file: {e}"
            return result


class LabelService:
    """
    High-level service for label generation operations.
    Provides a simplified API for common use cases.
    """

    @staticmethod
    def generate_label(
        text: str,
        lu: Optional[int] = None,
        cu: Optional[int] = None,
        mu: Optional[int] = None,
        auto_size: bool = True,
        width: Optional[float] = None,
        height: float = 12.0,
        base_depth: float = 0.4,
        text_depth: float = 0.4,
        border: bool = True,
        output_dir: Optional[Path] = None,
        output_file: Optional[str] = None,
        return_bytes: bool = False,
        format: str = '3mf'
    ) -> LabelResult:
        """
        Generate a label with the specified parameters.

        Args:
            text: Label text
            lu: Label Units (1 LU = 28mm, standard label width)
            cu: Cell Units (1 CU = 50mm, official Multiboard cell)
            mu: Multiboard Units (1 MU = 25mm, tile grid)
            auto_size: Auto-calculate LU for optimal stroke width
            width: Override width in mm (overrides lu/cu/mu and auto_size)
            height: Label height in mm
            base_depth: Base layer thickness in mm
            text_depth: Text extrusion depth in mm
            border: Add border frame (default True)
            output_dir: Output directory (for file output)
            output_file: Output filename (for file output)
            return_bytes: If True, return bytes; if False, save to file
            format: Output format ('3mf' or 'stl'). Default '3mf' for multi-color.

        Returns:
            LabelResult
        """
        # Calculate width - priority: width > lu > cu > mu > auto_size > default
        if width is not None:
            label_width = width
        elif lu is not None:
            label_width = lu * LabelGenerator.LU_WIDTH
        elif cu is not None:
            label_width = cu * LabelGenerator.CU_WIDTH
        elif mu is not None:
            label_width = mu * LabelGenerator.MU_WIDTH
        elif auto_size:
            calc = LabelGenerator.calculate_required_lu(text, height)
            label_width = calc.required_lu * LabelGenerator.LU_WIDTH
        else:
            label_width = LabelGenerator.LU_WIDTH  # Default 1 LU

        config = LabelConfig(
            width=label_width,
            height=height,
            base_depth=base_depth,
            text_depth=text_depth,
            border=border
        )

        generator = LabelGenerator(config)

        if return_bytes:
            if format == '3mf':
                return generator.generate_3mf_bytes(text)
            else:
                return generator.generate_stl_bytes(text)
        else:
            return generator.generate_file(text, output_file, output_dir, format)

    @staticmethod
    def generate_batch(
        texts: List[str],
        output_dir: Path,
        **kwargs
    ) -> List[LabelResult]:
        """
        Generate multiple labels.

        Args:
            texts: List of label texts
            output_dir: Output directory
            **kwargs: Additional arguments for generate_label

        Returns:
            List of LabelResult
        """
        results = []
        for text in texts:
            result = LabelService.generate_label(
                text=text,
                output_dir=output_dir,
                return_bytes=False,
                **kwargs
            )
            results.append(result)
        return results

    @staticmethod
    def preview_lu(text: str, height: float = 12.0) -> LuCalculation:
        """
        Preview the LU (Label Unit) calculation for given text.

        Args:
            text: Label text
            height: Label height in mm

        Returns:
            LuCalculation with required_lu, estimated_stroke_mm, text_width_mm
        """
        return LabelGenerator.calculate_required_lu(text, height)

    @staticmethod
    def generate_combined_3mf(
        texts: List[str],
        lu: Optional[int] = None,
        cu: Optional[int] = None,
        mu: Optional[int] = None,
        auto_size: bool = True,
        width: Optional[float] = None,
        height: float = 12.0,
        base_depth: float = 0.4,
        text_depth: float = 0.4,
        border: bool = True,
    ) -> LabelResult:
        """
        Generate a single 3MF file containing all labels.
        
        All base layers are combined into one mesh object, and all text/border
        layers are combined into another mesh object. This allows easy multi-color
        printing with a single color change.

        Args:
            texts: List of label texts
            lu: Label Units (1 LU = 28mm)
            cu: Cell Units (1 CU = 50mm)
            mu: Multiboard Units (1 MU = 25mm)
            auto_size: Auto-calculate width for each label
            width: Override width in mm
            height: Label height in mm
            base_depth: Base layer thickness in mm
            text_depth: Text extrusion depth in mm
            border: Add border frame

        Returns:
            LabelResult with combined 3MF data
        """
        import datetime
        
        if not texts:
            return LabelResult(
                success=False,
                filename="",
                error_message="No texts provided"
            )

        # Filter empty texts
        texts = [t.strip() for t in texts if t.strip()]
        if not texts:
            return LabelResult(
                success=False,
                filename="",
                error_message="No valid texts provided"
            )

        # Generate filename with human-readable date
        now = datetime.datetime.now()
        date_str = now.strftime("%Y-%m-%d_%H%M")
        filename = f"labels_{date_str}.3mf"

        all_base_meshes = []
        all_text_meshes = []
        
        # Track position for laying out labels
        x_offset = 0.0
        spacing = 2.0  # mm between labels

        try:
            for text in texts:
                # Calculate width for this label
                if width is not None:
                    label_width = width
                elif lu is not None:
                    label_width = lu * LabelGenerator.LU_WIDTH
                elif cu is not None:
                    label_width = cu * LabelGenerator.CU_WIDTH
                elif mu is not None:
                    label_width = mu * LabelGenerator.MU_WIDTH
                elif auto_size:
                    calc = LabelGenerator.calculate_required_lu(text, height)
                    label_width = calc.required_lu * LabelGenerator.LU_WIDTH
                else:
                    label_width = LabelGenerator.LU_WIDTH

                config = LabelConfig(
                    width=label_width,
                    height=height,
                    base_depth=base_depth,
                    text_depth=text_depth,
                    border=border
                )

                generator = LabelGenerator(config)

                # Generate base mesh
                base_mesh = generator._create_base_mesh()
                base_mesh.merge_vertices()
                base_mesh.update_faces(base_mesh.nondegenerate_faces())

                # Generate text mesh
                binary_image = generator._text_to_binary_image(text)
                text_mesh = generator._binary_image_to_mesh(binary_image)

                # Add border if requested
                if border:
                    border_mesh = generator._create_border_mesh()
                    text_layer_mesh = trimesh.util.concatenate([text_mesh, border_mesh])
                else:
                    text_layer_mesh = text_mesh

                text_layer_mesh.merge_vertices()
                text_layer_mesh.update_faces(text_layer_mesh.nondegenerate_faces())

                # Translate to position (offset from center)
                translation = [x_offset + label_width / 2, 0, 0]
                base_mesh.apply_translation(translation)
                text_layer_mesh.apply_translation(translation)

                all_base_meshes.append(base_mesh)
                all_text_meshes.append(text_layer_mesh)

                # Move x_offset for next label
                x_offset += label_width + spacing

            # Combine all base meshes into one
            combined_base = trimesh.util.concatenate(all_base_meshes)
            combined_base.merge_vertices()

            # Combine all text meshes into one
            combined_text = trimesh.util.concatenate(all_text_meshes)
            combined_text.merge_vertices()

            # Create scene with two objects
            scene = trimesh.Scene()
            scene.add_geometry(combined_base, geom_name="base")
            scene.add_geometry(combined_text, geom_name="text")

            # Export to 3MF
            buffer = io.BytesIO()
            scene.export(buffer, file_type='3mf')
            data = buffer.getvalue()

            total_vertices = len(combined_base.vertices) + len(combined_text.vertices)
            total_faces = len(combined_base.faces) + len(combined_text.faces)

            return LabelResult(
                success=True,
                filename=filename,
                stl_data=data,
                file_size_kb=len(data) / 1024,
                vertex_count=total_vertices,
                face_count=total_faces,
                lu_used=0,  # Combined labels
                stroke_width_mm=0
            )

        except Exception as e:
            return LabelResult(
                success=False,
                filename=filename,
                error_message=str(e)
            )
