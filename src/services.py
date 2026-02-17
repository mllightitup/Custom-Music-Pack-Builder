import json
from pathlib import Path
from typing import Optional
from .domain.models import Project
from .core.utils import ConfigManager

class ProjectService:
    """
    Service layer for managing Project lifecycle (Main Logic).
    Decouples UI from Data persistence.
    """
    def __init__(self, config: ConfigManager):
        self.config = config
        self.current_project = Project()

    def new_project(self) -> Project:
        self.current_project = Project()
        return self.current_project

    def load_project(self, path: str) -> Optional[Project]:
        try:
            with open(path, 'r', encoding='utf-8') as f:
                self.current_project = Project.from_json(f.read())
            self.config.add_recent_project(path)
            return self.current_project
        except Exception as e:
            raise e

    def save_project(self, path: str) -> None:
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(self.current_project.to_json())
            self.config.add_recent_project(path)
        except Exception as e:
            raise e
