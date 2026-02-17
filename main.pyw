import sys
import logging
import tkinter as tk
from tkinter import messagebox

from src.core.utils import ConfigManager
from src.services import ProjectService
from src.ui.main_window import MainWindow

def main():
    # Configure logging
    log_file = ConfigManager().app_dir / "app.log"
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(str(log_file), encoding='utf-8'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    try:
        config = ConfigManager()
        service = ProjectService(config)
        app = MainWindow(service)
        app.mainloop()
    except Exception as e:
        logging.critical(f"Unhandled exception: {e}", exc_info=True)
        messagebox.showerror("Error", f"Failed to start application:\n{e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
