import os
import sys
import re
import json
import unicodedata
from pathlib import Path
from typing import List, Dict, Any, Optional


class ConfigManager:
    """
    Manages application configuration, including read/write to JSON and recent project tracking.
    """
    DEFAULT_CONFIG: Dict[str, Any] = {
        "workshop_path": str(Path.home() / "Zomboid" / "Workshop"),
        "output_path": "GeneratedMods",
        "last_project_path": "",
        "recent_projects": [],
        "build_workshop_copy": False,
        "build_local_mods_copy": False
    }

    def __init__(self):
        self.app_dir = self._get_app_dir()
        self.config_file = self.app_dir / "config.json"
        self.config = self._load_config()

    @staticmethod
    def _get_app_dir() -> Path:
        if getattr(sys, 'frozen', False):
            return Path(sys.executable).parent
        return Path(__file__).resolve().parent.parent.parent

    def _load_config(self) -> Dict[str, Any]:
        if not self.config_file.exists():
            return self.DEFAULT_CONFIG.copy()
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return self.DEFAULT_CONFIG.copy()

    def save_config(self) -> None:
        """Save the current configuration to the JSON file."""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=4)
        except OSError:
            pass

    def get(self, key: str, default: Any = None) -> Any:
        return self.config.get(key, default)

    def set(self, key: str, value: Any) -> None:
        self.config[key] = value
        self.save_config()

    def add_recent_project(self, path: str) -> None:
        try:
            path_obj = Path(path).resolve()
            norm_path = str(path_obj)
        except Exception:
            norm_path = os.path.abspath(path)

        recents: List[str] = self.config.get("recent_projects", [])
        
        seen = {str(Path(p).resolve()).lower() for p in recents if Path(p).exists() or True} # broad check
        
        cleaned = []
        target_lower = norm_path.lower()
        for p in recents:
            try:
                if str(Path(p).resolve()).lower() != target_lower:
                    cleaned.append(p)
            except Exception:
                pass
                
        cleaned.insert(0, norm_path)
        self.config["recent_projects"] = cleaned[:10]
        self.save_config()

    @property
    def workshop_path(self) -> Path:
        return Path(self.get("workshop_path", self.DEFAULT_CONFIG["workshop_path"]))

    @property
    def output_path(self) -> Path:
        path_str = self.get("output_path", self.DEFAULT_CONFIG["output_path"])
        path = Path(path_str)
        if not path.is_absolute():
            path = self._get_app_dir() / path
        return path

# --- Text Utilities ---

def sanitize_id(text: str) -> str:
    """
    Sanitizes string to be safe for IDs using a whitelist approach.
    Only allows lowercase alphanumeric characters.
    """
    if not text:
        return "unknown"

    search = re.sub(r'[^a-z0-9]', '', text.lower())
    
    if not search:
        import time
        return f"id_{int(time.time())}"
        
    return search[:32]

def generate_id(name: str) -> str:
    """Wrapper for sanitize_id."""
    return sanitize_id(name)
