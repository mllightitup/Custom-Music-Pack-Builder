import logging
from pathlib import Path
from PIL import Image, ImageOps

class ImageProcessor:
    """
    Handles image processing tasks like resizing and compositing vinyl covers.
    """
    TEMPLATE_DIR = Path(__file__).parent.parent / "assets" / "templates"
    
    @staticmethod
    def process_vinyl_cover(source_path: str, output_dir: Path, item_id: str):
        """
        Generate 4 textures for vinyl from source cover:
        1. item_TMVinylalbum_<id>.png (32x32)
        2. item_TMVinylrecord_<id>.png (32x32)
        3. TMVinylalbum_<id>.png (World texture)
        4. TMVinylrecord_<id>.png (World texture)
        """
        try:
            src_img = Image.open(source_path).convert("RGBA")
        except Exception as e:
             logging.error(f"Failed to open image {source_path}: {e}")
             return

        # Templates
        templates = {
            "item_album": ImageProcessor.TEMPLATE_DIR / "item_TMVinylalbum_uv.png",
            "item_record": ImageProcessor.TEMPLATE_DIR / "item_TMVinylrecord_uv.png",
            "world_album": ImageProcessor.TEMPLATE_DIR / "TMVinylalbum_uv.png",
            "world_record": ImageProcessor.TEMPLATE_DIR / "TMVinylrecord_uv.png"
        }

        output_files = {
            "item_album": output_dir / f"item_TMVinylalbum_{item_id}.png",
            "item_record": output_dir / f"item_TMVinylrecord_{item_id}.png",
            "world_album": output_dir / f"TMVinylalbum_{item_id}.png",
            "world_record": output_dir / f"TMVinylrecord_{item_id}.png"
        }

        for key, tpl_path in templates.items():
            if not tpl_path.exists():
                logging.warning(f"Template not found: {tpl_path}")
                continue
            
            try:
                tpl_img = Image.open(tpl_path).convert("RGBA")
                
                mask, bbox = ImageProcessor._get_mask_and_bbox(tpl_img)
                target_w = bbox[2] - bbox[0]
                target_h = bbox[3] - bbox[1]
                
                src_w, src_h = src_img.size
                min_dim = min(src_w, src_h)
                left = (src_w - min_dim) // 2
                top = (src_h - min_dim) // 2
                cropped_src = src_img.crop((left, top, left + min_dim, top + min_dim))
                resized_src = cropped_src.resize((target_w, target_h), Image.LANCZOS)
                
                final_img = Image.new("RGBA", tpl_img.size, (0,0,0,0))
                
                final_img.paste(resized_src, (bbox[0], bbox[1]))
                
                final_img = Image.alpha_composite(final_img, tpl_img)
                
                final_img.save(output_files[key])
            except Exception as e:
                 logging.error(f"Error processing {key}: {e}")

    @staticmethod
    def _get_mask_and_bbox(tpl):
        return None, (0, 0, tpl.width, tpl.height)

    @staticmethod
    def generate_placeholder_preview(output_path: Path, text: str):
        try:
            img = Image.new('RGB', (256, 256), color=(73, 109, 137))
            img.save(output_path)
        except Exception:
            pass
