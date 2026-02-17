from typing import List
from .models import ModItem, ModInfo

class Generator:
    """
    Static generator class for creating mod configuration files and Lua scripts.
    Delegates item-specific generation to ModItem instances.
    """

    @staticmethod
    def generate_mod_info(info: ModInfo) -> str:
        return (
            f"name={info.name}\n"
            f"poster=poster.png\n"
            f"id={info.id}\n"
            f"versionMin={info.version_min}\n"
            f"icon=icon.png\n"
            f"require=\\TrueMoozic\n"
            f"description={info.description}\n"
            f"author={info.author}\n"
        )

    @staticmethod
    def generate_workshop_txt(info: ModInfo, items: List[ModItem]) -> str:
        track_entries = []
        for item in items:
            track_entries.append(f"[*] {item.title}")

        desc_tracks = ""
        if track_entries:
            desc_tracks = "[h1]🎵 Music List[/h1][list]" + "".join(track_entries) + "\\n[/list]"

        return (
            f"version=1\n"
            f"id=\n"
            f"title={info.name}\n"
            f"description={info.description} {desc_tracks}\n"
            f"tags=Build 42;Multiplayer;Music\n"
            f"visibility=public\n"
        )

    @staticmethod
    def generate_music_defs(items: List[ModItem], mod_id: str) -> str:
        lines = ['require "TCMusicDefenitions"', "", "if not GlobalMusic then return end", ""]
        
        cassette_ids = []
        vinyl_ids = []
        
        for item in items:
            if item.type == 'cassette':
                cassette_ids.append(f"Cassette{item.id}")
            elif item.type == 'vinyl':
                vinyl_ids.append(f"Vinyl{item.id}")
                vinyl_ids.append(f"VinylAlbum{item.id}")
                if item.side_b:
                    vinyl_ids.append(f"Vinyl{item.id}SideB")

        if cassette_ids:
            lines.append('local cassetteSound = "tsarcraft_music_01_62"')
            lines.append('local cassetteList = {')
            for cid in cassette_ids:
                lines.append(f'\t"{cid}",')
            lines.append('}')
            lines.append('for _, id in ipairs(cassetteList) do')
            lines.append('\tGlobalMusic[id] = cassetteSound')
            lines.append('end')
            lines.append("")

        if vinyl_ids:
            lines.append('local vinylSound = "tsarcraft_music_01_63"')
            lines.append('local vinylList = {')
            for vid in vinyl_ids:
                lines.append(f'\t"{vid}",')
            lines.append('}')
            lines.append('for _, id in ipairs(vinylList) do')
            lines.append('\tGlobalMusic[id] = vinylSound')
            lines.append('end')
            lines.append("")

        return "\n".join(lines)

    @staticmethod
    def generate_distributions(info: ModInfo, items: List[ModItem]) -> str:
        lines = [
            'require "Items/SuburbsDistributions"',
            'require "Items/ProceduralDistributions"',
            "",
            f'local _sandbox = SandboxVars and SandboxVars["{info.id}"] or {{}}',
            'local _multBuilding = (_sandbox.BuildingSpawnMultiplier or 1.0)',
            'local _multZombie = (_sandbox.ZombieSpawnMultiplier or 1.0)',
            "",
            "if not ProceduralDistributions or not ProceduralDistributions.list then return end",
            "",
            "local distList = ProceduralDistributions.list",
            "",
            "local function addItem(locationName, itemName, chance)",
            "\tif distList[locationName] then",
            "\t\ttable.insert(distList[locationName].items, itemName)",
            "\t\ttable.insert(distList[locationName].items, chance)",
            "\tend",
            "end",
            "",
            "-- Optimization: Find zombie locations once",
            "local zombieLocations = {}",
            "for locationName, _ in pairs(distList) do",
            '\tif locationName:lower():find("zombie") then',
            "\t\ttable.insert(zombieLocations, locationName)",
            "\tend",
            "end",
        ]

        # Separate items by type
        cassettes = [i for i in items if i.type == 'cassette']
        vinyls = [i for i in items if i.type == 'vinyl']

        # --- Cassettes ---
        if cassettes:
            lines.extend([
                "",
                "-- --- CASSETTES CONFIG ---",
                f'local cassPrefix = "{info.id}."',
                "local cassChances = {",
                '\t["MusicStoreCDs"] = 3.0,',
                '\t["MusicStoreSpeaker"] = 1.0,',
                '\t["ElectronicStoreMusic"] = 1.0,',
                '\t["CrateCompactDiscs"] = 1.0,',
                '\t["LivingRoomShelf"] = 0.2,',
                '\t["BedroomDresser"] = 0.1,',
                '\t["SchoolLockers"] = 0.1,',
                "}",
                "local cassZombieChance = 0.01",
                "",
                "local cassList = {"
            ])
            for item in cassettes:
                lines.append(f'\t"Cassette{item.id}",')
            lines.extend([
                "}",
                "",
                "for _, name in ipairs(cassList) do",
                "\tlocal fullItemName = cassPrefix .. name",
                "\t-- Containers",
                "\tfor location, chance in pairs(cassChances) do",
                "\t\taddItem(location, fullItemName, chance * _multBuilding)",
                "\tend",
                "\t-- Zombies",
                "\tfor _, zLoc in ipairs(zombieLocations) do",
                "\t\taddItem(zLoc, fullItemName, cassZombieChance * _multZombie)",
                "\tend",
                "end"
            ])

        # --- Vinyls ---
        if vinyls:
            lines.extend([
                "",
                "-- --- VINYLS CONFIG ---",
                f'local vinylPrefix = "{info.id}_Vinyl."',
                "local vinylChances = {",
                '\t["MusicStoreCDs"] = 1.5,',
                '\t["MusicStoreSpeaker"] = 0.5,',
                '\t["MusicStoreOthers"] = 0.5,',
                '\t["ElectronicStoreMusic"] = 0.5,',
                '\t["CrateCompactDiscs"] = 0.5,',
                '\t["LivingRoomShelf"] = 0.1,',
                "}",
                "local vinylZombieChance = 0.02",
                "",
                "local vinylList = {"
            ])
            for item in vinyls:
                lines.append(f'\t"VinylAlbum{item.id}",')
            lines.extend([
                "}",
                "",
                "for _, name in ipairs(vinylList) do",
                "\tlocal fullItemName = vinylPrefix .. name",
                "\t-- Containers",
                "\tfor location, chance in pairs(vinylChances) do",
                "\t\taddItem(location, fullItemName, chance * _multBuilding)",
                "\tend",
                "\t-- Zombies",
                "\tfor _, zLoc in ipairs(zombieLocations) do",
                "\t\taddItem(zLoc, fullItemName, vinylZombieChance * _multZombie)",
                "\tend",
                "end"
            ])

        return "\n".join(lines)
    
    @staticmethod
    def generate_vehicle_distributions(info: ModInfo, items: List[ModItem]) -> str:
        lines = [
            'require "Vehicles/VehicleDistributions"',
            "",
            f'local function init{info.id}VehicleDistribution()',
            f'\tlocal _sandbox = SandboxVars and SandboxVars["{info.id}"] or {{}}',
            f'\tlocal _multVehicle = (_sandbox.VehicleSpawnMultiplier or 1.0)',
            "",
            "\tif not VehicleDistributions then return end",
            "",
            "\tlocal lootTable = {"
        ]
        
        for item in items:
            if item.type == 'vinyl':
                prefix = f"{info.id}_Vinyl"
                # Record
                lines.append(f'\t\t["{prefix}.Vinyl{item.id}"] = 0.2,')
                # Album
                lines.append(f'\t\t["{prefix}.VinylAlbum{item.id}"] = 0.2,')
            elif item.type == 'cassette':
                 item_full = f"{info.id}.Cassette{item.id}"
                 lines.append(f'\t\t["{item_full}"] = 0.5,')

        lines.append("\t}")
        lines.append("")
        lines.append("\tif VehicleDistributions.Trunk then")
        lines.append("\t\tfor item, chance in pairs(lootTable) do")
        lines.append("\t\t\ttable.insert(VehicleDistributions.Trunk.items, item)")
        lines.append("\t\t\ttable.insert(VehicleDistributions.Trunk.items, chance * _multVehicle)")
        lines.append("\t\tend")
        lines.append("\tend")
        lines.append("end")
        lines.append("")
        lines.append(f"Events.OnInitGlobalModData.Add(init{info.id}VehicleDistribution)")
        
        return "\n".join(lines)

    @staticmethod
    def generate_sandbox_vars(info: ModInfo) -> str:
        return f"""return {{
    {info.id} = {{
        BuildingSpawnMultiplier = {{ type = "Double", min = 0.0, max = 100.0, default = 1.0, name = "Building Spawn Multiplier" }},
        ZombieSpawnMultiplier = {{ type = "Double", min = 0.0, max = 100.0, default = 1.0, name = "Zombie Spawn Multiplier" }},
        VehicleSpawnMultiplier = {{ type = "Double", min = 0.0, max = 100.0, default = 1.0, name = "Vehicle Spawn Multiplier" }},
    }}
}}
"""

    @staticmethod
    def generate_models_txt(info: ModInfo, items: List[ModItem]) -> str:
        lines = [f"module {info.id}", "{", "\timports", "\t{", "\t\tBase", "\t}", ""]
        
        # Standard TCTape models (Global)
        for i in range(1, 13):
            lines.append(f"\tmodel TCTape{i} {{ mesh = WorldItems/TCTape, texture = WorldItems/TCTape{i}, scale = 0.0005, }}")

        # Item specific models
        for item in items:
            lines.append(item.get_model_definition(info.id))
            
        lines.append("}")
        return "\n".join(lines)

    @staticmethod
    def generate_scripts_items(info: ModInfo, items: List[ModItem]) -> str:
        lines = [f"module {info.id}", "{", "\timports", "\t{", "\t\tBase", "\t}", ""]
        for item in items:
            lines.append(item.get_item_definition(info.id))
        lines.append("}")
        return "\n".join(lines)

    @staticmethod
    def generate_scripts_sounds(info: ModInfo, items: List[ModItem]) -> str:
        lines = [f"module {info.id}", "{"]
        for item in items:
            lines.append(item.get_sound_definition(info.id))
        lines.append("}")
        return "\n".join(lines)
