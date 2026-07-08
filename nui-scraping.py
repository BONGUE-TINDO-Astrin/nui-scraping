import os
import sys

# --- Configuration du chemin des navigateurs (mode exécutable gelé) ---
# Doit impérativement être fait AVANT tout import touchant Playwright : la
# librairie lit cette variable d'environnement pour savoir où chercher les
# navigateurs, et l'import de 'ui'/'scraper_engine' plus bas déclenche
# `from playwright.sync_api import ...`.
if getattr(sys, 'frozen', False):
    base_path = os.path.dirname(sys.executable)
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = os.path.join(base_path, 'browsers')
# ------------------------------------------------------------------------

import tkinter as tk

from ui import DGIScraperProApp

if __name__ == "__main__":
    root = tk.Tk()
    app = DGIScraperProApp(root)
    root.mainloop()
