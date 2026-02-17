import shutil
import os
import traceback
from pathlib import Path
from typing import List

from .models import Project, ModItem
from .generators import Generator
from .processors import ImageProcessor
from ..core.utils import ConfigManager
from ..core.events import EventBus

class ModBuilder:
    """
    Orchestrates the build process using EventBus for logging and ModItem polymorphism.
    """
    def __init__(self, config: ConfigManager):
        self.config = config
        self.assets_dir = self.config.app_dir / "src" / "assets"

    def build(self, project: Project) -> bool:
        mod_id = project.info.id
        output_root = self.config.output_path / mod_id
        
        EventBus.emit(f"🚀 Building mod '{mod_id}' to '{output_root}'...", "INFO")
        
        try:
            # 1. Prepare Directory Structure
            mod_root, dirs = self._prepare_directories(output_root, mod_id)
            
            # 2. Generate Metadata (Global files)
            self._write_metadata(mod_root, output_root, project)
            
            # 3. Copy Base Assets
            self._copy_base_assets(dirs)
            
            # 4. Process Items (Polymorphic)
            self._process_items(project.items, dirs, mod_id)
            
            # 5. Generate Scripts (Delegating to Generators which delegate to Items)
            self._generate_scripts(project, dirs, mod_id)
            
            # 6. Export Copies
            self._export_copies(output_root, mod_id, project)
            
            EventBus.emit("✅ Build Complete!", "INFO")
            return True
            
        except Exception as e:
            EventBus.emit(f"❌ Error during build: {e}", "ERROR")
            traceback.print_exc()
            return False

    def _prepare_directories(self, output_root: Path, mod_id: str):
        if output_root.exists():
            shutil.rmtree(output_root)
            
        mod_root = output_root / "Contents" / "mods" / mod_id
        path_42_media = mod_root / "42" / "media"
        
        dirs = {
            "sound": mod_root / "common" / "media" / "sound" / mod_id,
            "lua_server_items": path_42_media / "lua" / "server" / "Items",
            "lua_server_vehicles": path_42_media / "lua" / "server" / "Vehicles",
            "lua_shared": path_42_media / "lua" / "shared",
            "scripts": path_42_media / "scripts",
            "models": path_42_media / "models_X" / "WorldItems",
            "textures": path_42_media / "textures" / "WorldItems"
        }
        
        for d in dirs.values():
            d.mkdir(parents=True, exist_ok=True)
            
        return mod_root, dirs

    def _write_metadata(self, mod_root: Path, output_root: Path, project: Project):
        EventBus.emit("📝 Generating metadata...", "INFO")
        info_content = Generator.generate_mod_info(project.info)
        
        (mod_root / "mod.info").write_text(info_content, encoding='utf-8')
        (mod_root / "42" / "mod.info").write_text(info_content, encoding='utf-8')
        
        ws_txt = Generator.generate_workshop_txt(project.info, project.items)
        (output_root / "workshop.txt").write_text(ws_txt, encoding='utf-8')
        
        # Images
        for img in ["icon.png", "poster.png"]:
            src = self.assets_dir / "info" / img
            if src.exists():
                shutil.copy(src, mod_root / img)
                shutil.copy(src, mod_root / "42" / img)
        
        preview_src = self.assets_dir / "info" / "preview.png"
        if preview_src.exists():
            shutil.copy(preview_src, output_root / "preview.png")
        else:
            ImageProcessor.generate_placeholder_preview(output_root / "preview.png", project.info.id)

    def _copy_base_assets(self, dirs):
        EventBus.emit("📦 Copying base assets...", "INFO")
        
        # Models
        src_models = self.assets_dir / "models" / "WorldItems"
        if src_models.exists():
            for f in src_models.glob("*"):
                shutil.copy(f, dirs["models"] / f.name)
        
        # Textures
        src_tex = self.assets_dir / "textures" / "WorldItems"
        if src_tex.exists():
            for item in src_tex.glob("*"):
                dest = dirs["textures"] / item.name
                if item.is_dir():
                    shutil.copytree(item, dest, dirs_exist_ok=True)
                else:
                    shutil.copy(item, dest)

    def _process_items(self, items: List[ModItem], dirs, mod_id):
        EventBus.emit(f"🔄 Processing {len(items)} items...", "INFO")
        
        for item in items:
            assets = item.get_media_assets(mod_id)
            for src, rel_dest in assets:
                dest_filename = Path(rel_dest).name
                self._safe_copy(src, dirs["sound"] / dest_filename)

            if hasattr(item, 'cover_image') and item.cover_image:
                 if Path(item.cover_image).exists():
                     ImageProcessor.process_vinyl_cover(item.cover_image, dirs["textures"], item.id)
                     
                     for f in dirs["textures"].glob(f"item_*{item.id}.png"):
                         new_name = f.name.replace("item_", "Item_")
                         try:
                             f.rename(dirs["textures"] / new_name)
                         except OSError:
                             pass
    
    def _generate_scripts(self, project: Project, dirs, mod_id):
        EventBus.emit("📜 Generating scripts...", "INFO")
        
        (dirs["lua_shared"] / f"{mod_id}_MusicDefs.lua").write_text(
            Generator.generate_music_defs(project.items, mod_id), encoding='utf-8')
            
        (dirs["lua_server_items"] / f"{mod_id}_Distributions.lua").write_text(
            Generator.generate_distributions(project.info, project.items), encoding='utf-8')
            
        (dirs["lua_shared"] / f"{mod_id}_SandboxVars.lua").write_text(
            Generator.generate_sandbox_vars(project.info), encoding='utf-8')
            
        (dirs["lua_server_vehicles"] / f"{mod_id}_VehicleDistributions.lua").write_text(
            Generator.generate_vehicle_distributions(project.info, project.items), encoding='utf-8')

        (dirs["scripts"] / f"{mod_id}_Items.txt").write_text(
            Generator.generate_scripts_items(project.info, project.items), encoding='utf-8')
            
        (dirs["scripts"] / f"{mod_id}_Sounds.txt").write_text(
            Generator.generate_scripts_sounds(project.info, project.items), encoding='utf-8')
            
        (dirs["scripts"] / f"{mod_id}_Models.txt").write_text(
            Generator.generate_models_txt(project.info, project.items), encoding='utf-8')

    def _export_copies(self, output_root, mod_id, project):
        if project.workshop_copy:
            dest = self.config.workshop_path / mod_id
            self._copy_tree_safe(output_root, dest, "Workshop")

        if project.local_mods_copy:
            local_dest = Path.home() / "Zomboid" / "mods" / mod_id
            inner_mod_src = output_root / "Contents" / "mods" / mod_id
            if inner_mod_src.exists():
                 self._copy_tree_safe(inner_mod_src, local_dest, "Local Mods")
            else:
                 EventBus.emit("⚠️ Could not find inner mod root for local copy.", "WARN")

    def _safe_copy(self, src, dest):
        try:
            if src and Path(src).exists():
                shutil.copy(src, dest)
        except Exception as e:
            EventBus.emit(f"Failed to copy {src}: {e}", "ERROR")

    def _copy_tree_safe(self, src, dest, name):
        try:
            if dest.exists(): shutil.rmtree(dest)
            shutil.copytree(src, dest)
            EventBus.emit(f"✅ Copied to {name}", "INFO")
        except Exception as e:
            EventBus.emit(f"⚠️ Failed copy to {name}: {e}", "ERROR")
