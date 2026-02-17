from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Tuple, Any
from pathlib import Path
from abc import ABC, abstractmethod
import json

@dataclass
class Track:
    """Represents a single audio track."""
    title: str = ""
    artist: str = ""
    file_path: str = ""
    duration: float = 0.0

    @property
    def filename(self) -> str:
        return Path(self.file_path).name

@dataclass
class ModInfo:
    """Holds metadata about the mod being created."""
    id: str
    name: str = ""
    author: str = ""
    description: str = ""
    version_min: str = "42.13"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class ModItem(ABC):
    """Abstract base class for all mod items."""
    title: str
    id: str
    type: str = field(init=False)

    @abstractmethod
    def get_media_assets(self, mod_id: str) -> List[Tuple[str, str]]:
        """Return list of (source_abs_path, target_rel_path)."""
        pass
        
    @abstractmethod
    def get_item_definition(self, mod_id: str) -> str:
        """Returns content for Items.txt"""
        pass
        
    @abstractmethod
    def get_model_definition(self, mod_id: str) -> str:
        """Returns content for Models.txt"""
        pass
        
    @abstractmethod
    def get_sound_definition(self, mod_id: str) -> str:
        """Returns content for Sounds.txt"""
        pass
        
    @abstractmethod
    def get_music_def(self, mod_id: str) -> str:
        """Returns content for MusicDefs.lua"""
        pass
        
    @abstractmethod
    def get_distribution_config(self) -> Dict[str, float]:
        """Returns dictionary of {location: chance} for Distributions.lua"""
        pass
        
    def to_dict(self) -> Dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if not k.startswith('_')}

@dataclass
class Cassette(ModItem):
    """Represents a Cassette tape item."""
    type: str = "cassette"
    track: Optional[Track] = None

    def get_media_assets(self, mod_id: str) -> List[Tuple[str, str]]:
        assets = []
        if self.track and Path(self.track.file_path).exists():
            assets.append((self.track.file_path, f"media/sound/{mod_id}/{self.track.filename}"))
        return assets

    def get_item_definition(self, mod_id: str) -> str:
        icon_idx = (hash(self.id) % 12) + 1
        return f"""\titem Cassette{self.id}
\t{{
\t\tItemType = base:normal,
\t\tDisplayCategory = Entertainment,
\t\tWeight = 0.05,
\t\tIcon = TCTape{icon_idx},
\t\tDisplayName = Cassette {self.title},
\t\tWorldStaticModel = {mod_id}.TCTape{icon_idx},
\t\tCanSpawn = true,
\t}}"""

    def get_model_definition(self, mod_id: str) -> str:
        return ""

    def get_sound_definition(self, mod_id: str) -> str:
        if not self.track: return ""
        return f"""\tsound Cassette{self.id}
\t{{
\t\tcategory = True Music,
\t\tmaster = Ambient,
\t\tclip
\t\t{{
\t\t\tfile = media/sound/{mod_id}/{self.track.filename},
\t\t\tdistanceMax = 75,
\t\t}}
\t}}"""

    def get_music_def(self, mod_id: str) -> str:
        return f'GlobalMusic["Cassette{self.id}"] = "tsarcraft_music_01_62"'

    def get_distribution_config(self) -> Dict[str, float]:
        return {
            "MusicStoreCDs": 3.0,
            "MusicStoreSpeaker": 1.0,
            "ElectronicStoreMusic": 1.0,
            "CrateCompactDiscs": 1.0,
            "LivingRoomShelf": 0.2,
            "BedroomDresser": 0.1,
            "SchoolLockers": 0.1
        }

@dataclass
class Vinyl(ModItem):
    """Represents a Vinyl record item."""
    type: str = "vinyl"
    side_a: Optional[Track] = None
    side_b: Optional[Track] = None
    cover_image: str = ""

    def get_media_assets(self, mod_id: str) -> List[Tuple[str, str]]:
        assets = []
        if self.side_a and Path(self.side_a.file_path).exists():
            assets.append((self.side_a.file_path, f"media/sound/{mod_id}/{self.side_a.filename}"))
        if self.side_b and Path(self.side_b.file_path).exists():
            assets.append((self.side_b.file_path, f"media/sound/{mod_id}/{self.side_b.filename}"))
        return assets

    def get_item_definition(self, mod_id: str) -> str:
        lines = []
        # Album
        lines.append(f"""\titem VinylAlbum{self.id}
\t{{
\t\tItemType = base:normal,
\t\tDisplayCategory = Entertainment,
\t\tWeight = 0.05,
\t\tIcon = TMVinylalbum_{self.id},
\t\tDisplayName = Vinyl {self.title},
\t\tWorldStaticModel = {mod_id}.VinylAlbumModel{self.id},
\t\tCanSpawn = true,
\t}}""")
        
        # Side A
        lines.append(f"""\titem Vinyl{self.id}
\t{{
\t\tItemType = base:normal,
\t\tDisplayCategory = Entertainment,
\t\tWeight = 0.05,
\t\tIcon = TMVinylrecord_{self.id},
\t\tDisplayName = Record {self.title} (Side A),
\t\tWorldStaticModel = {mod_id}.VinylRecordModel{self.id},
\t\tCanSpawn = true,
\t}}""")

        # Side B
        if self.side_b:
            lines.append(f"""\titem Vinyl{self.id}SideB
\t{{
\t\tItemType = base:normal,
\t\tDisplayCategory = Entertainment,
\t\tWeight = 0.05,
\t\tIcon = TMVinylrecord_{self.id},
\t\tDisplayName = Record {self.title} (Side B),
\t\tWorldStaticModel = {mod_id}.VinylRecordModel{self.id},
\t\tCanSpawn = true,
\t}}""")
            # Recipes
            lines.append(f"""\trecipe Flip Record {self.title} (To B)
\t{{
\t\tVinyl{self.id},
\t\tResult:Vinyl{self.id}SideB,
\t\tTime:10.0,
\t}}""")
            lines.append(f"""\trecipe Flip Record {self.title} (To A)
\t{{
\t\tVinyl{self.id}SideB,
\t\tResult:Vinyl{self.id},
\t\tTime:10.0,
\t}}""")

        return "\n\n".join(lines)

    def get_model_definition(self, mod_id: str) -> str:
        return f"""\tmodel VinylAlbumModel{self.id}
\t{{
\t\tmesh = WorldItems/TMVinylalbum,
\t\ttexture = WorldItems/TMVinylalbum_{self.id},
\t\tscale = 0.0005,
\t}}

\tmodel VinylRecordModel{self.id}
\t{{
\t\tmesh = WorldItems/TMVinylrecord,
\t\ttexture = WorldItems/TMVinylrecord_{self.id},
\t\tscale = 0.012,
\t}}"""

    def get_sound_definition(self, mod_id: str) -> str:
        lines = []
        track = self.side_a or self.side_b
        if track:
             # Vinyl item sound
             lines.append(f"""\tsound Vinyl{self.id}
\t{{
\t\tcategory = True Music,
\t\tmaster = Ambient,
\t\tclip
\t\t{{
\t\t\tfile = media/sound/{mod_id}/{track.filename},
\t\t\tdistanceMax = 75,
\t\t}}
\t}}""")
             # Album item sound
             lines.append(f"""\tsound VinylAlbum{self.id}
\t{{
\t\tcategory = True Music,
\t\tmaster = Ambient,
\t\tclip
\t\t{{
\t\t\tfile = media/sound/{mod_id}/{track.filename},
\t\t\tdistanceMax = 75,
\t\t}}
\t}}""")
        
        if self.side_b:
             lines.append(f"""\tsound Vinyl{self.id}SideB
\t{{
\t\tcategory = True Music,
\t\tmaster = Ambient,
\t\tclip
\t\t{{
\t\t\tfile = media/sound/{mod_id}/{self.side_b.filename},
\t\t\tdistanceMax = 75,
\t\t}}
\t}}""")
        return "\n".join(lines)

    def get_music_def(self, mod_id: str) -> str:
        lines = [
            f'GlobalMusic["Vinyl{self.id}"] = "tsarcraft_music_01_63"',
            f'GlobalMusic["VinylAlbum{self.id}"] = "tsarcraft_music_01_63"'
        ]
        if self.side_b:
            lines.append(f'GlobalMusic["Vinyl{self.id}SideB"] = "tsarcraft_music_01_63"')
        return "\n".join(lines)

    def get_distribution_config(self) -> Dict[str, float]:
        return {
            "MusicStoreCDs": 1.5,
            "MusicStoreSpeaker": 0.5,
            "MusicStoreOthers": 0.5,
            "ElectronicStoreMusic": 0.5,
            "CrateCompactDiscs": 0.5,
            "LivingRoomShelf": 0.1
        }

class Project:
    """
    Main project class managing configuration and items.
    """
    def __init__(self):
        self.info = ModInfo(id="NewMod")
        self.items: List[ModItem] = []
        self.workshop_copy: bool = False
        self.local_mods_copy: bool = False

    def add_item(self, item: ModItem):
        self.items.append(item)

    def remove_item(self, item_id: str):
        self.items = [i for i in self.items if i.id != item_id]

    def to_json(self) -> str:
        data = {
            "info": self.info.to_dict(),
            "items": [item.to_dict() for item in self.items],
            "workshop_copy": self.workshop_copy,
            "local_mods_copy": self.local_mods_copy
        }
        return json.dumps(data, indent=4)

    @classmethod
    def from_json(cls, json_str: str) -> 'Project':
        data = json.loads(json_str)
        proj = cls()
        proj.info = ModInfo(**data.get("info", {"id": "NewMod"}))
        proj.workshop_copy = data.get("workshop_copy", False)
        proj.local_mods_copy = data.get("local_mods_copy", False)
        
        for i_data in data.get("items", []):
            try:
                item_type = i_data.get("type")
                if item_type == "vinyl":
                    side_a = Track(**i_data["side_a"]) if i_data.get("side_a") else None
                    side_b = Track(**i_data["side_b"]) if i_data.get("side_b") else None
                    proj.items.append(Vinyl(
                        title=i_data["title"], id=i_data["id"],
                        side_a=side_a, side_b=side_b,
                        cover_image=i_data.get("cover_image", "")
                    ))
                elif item_type == "cassette":
                    track = Track(**i_data["track"]) if i_data.get("track") else None
                    proj.items.append(Cassette(
                        title=i_data["title"], id=i_data["id"], track=track
                    ))
            except Exception:
                continue 
        return proj
