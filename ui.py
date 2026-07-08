"""Interface Tkinter de l'application BELIFE NIU Automate."""
import os
import threading
import time
import traceback
from datetime import datetime

import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from tkinter import ttk

import pandas as pd

from config import load_config
from scraper_engine import NIUScraperEngine, BrowserNotFoundError


class DGIScraperProApp:
    def __init__(self, root):
        self.root = root
        self.root.title("BELIFE NIU Automate - Version 1.2")

        # Configuration fenêtre
        window_width = 600
        window_height = 740

        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        x = int((screen_width/2) - (window_width/2))
        y = int((screen_height/2) - (window_height/2))

        self.root.geometry(f"{window_width}x{window_height}+{x}+{y}")
        self.root.resizable(True, True)

        # === CONFIGURATION DGI ===
        self.CONFIG = load_config()

        # Variables d'état
        self.file_path = tk.StringVar()
        self.mode_debug = tk.BooleanVar(value=False)
        self.mode_headless = tk.BooleanVar(value=False)
        self.auto_save_interval = tk.IntVar(value=1)
        self.is_running = False
        self.pause_requested = False
        self.stop_requested = False
        self.output_path = None

        # Statistiques
        self.stats = {'total': 0, 'traites': 0, 'ok': 0, 'ko': 0, 'erreurs': 0, 'debut': None}

        self.engine = NIUScraperEngine(
            self.CONFIG,
            log_callback=self.log,
            should_stop=lambda: self.stop_requested,
            should_pause=lambda: self.pause_requested,
        )

        self.setup_styles()
        self.create_widgets()

    def setup_styles(self):
        """Configuration du thème moderne"""
        style = ttk.Style()
        style.theme_use('clam')

        colors = {
            'primary': '#006837',
            'secondary': '#CE1126',
            'bg': '#f5f5f5',
            'text': '#2c3e50'
        }

        self.root.configure(bg=colors['bg'])

        style.configure("TLabelframe", background=colors['bg'], foreground=colors['text'])
        style.configure("TLabelframe.Label", font=("Segoe UI", 10, "bold"),
                        background=colors['bg'], foreground=colors['primary'])
        style.configure("TLabel", background=colors['bg'], foreground=colors['text'],
                        font=("Segoe UI", 9))
        style.configure("Primary.TButton", font=("Segoe UI", 10, "bold"), padding=12)
        style.configure("Stop.TButton", font=("Segoe UI", 10, "bold"), padding=12)
        style.configure("Secondary.TButton", font=("Segoe UI", 9), padding=6)
        style.configure("TCheckbutton", background=colors['bg'], foreground=colors['text'])

    def create_widgets(self):
        """Construction interface"""
        main_container = tk.Frame(self.root, bg="#f5f5f5")
        main_container.pack(fill="both", expand=True, padx=15, pady=15)

        # EN-TÊTE
        header = tk.Frame(main_container, bg="#f39c12", height=60)
        header.pack(fill="x", pady=(0, 15))
        header.pack_propagate(False)

        tk.Label(header, text="BELIFE NIU AUTOMATE",
                 font=("Segoe UI", 18, "bold"),
                 bg="#f39c12", fg="white").pack(pady=10)

        # FICHIER
        frame_file = ttk.LabelFrame(main_container, text="📂 Fichier Excel", padding=15)
        frame_file.pack(fill="x", pady=(0, 10))

        ttk.Entry(frame_file, textvariable=self.file_path, width=70).pack(
            side=tk.LEFT, padx=(0, 10), fill="x", expand=True)
        ttk.Button(frame_file, text="📁 Parcourir",
                  command=self.browse_file).pack(side=tk.LEFT)

        # OPTIONS
        frame_options = tk.Frame(main_container, bg="#f5f5f5")
        frame_options.pack(fill="x", pady=(0, 10))

        ttk.Checkbutton(frame_options, text="Navigateur en arrière-plan (headless)",
                        variable=self.mode_headless).pack(side=tk.LEFT, padx=(0, 15))
        ttk.Checkbutton(frame_options, text="Mode debug",
                        variable=self.mode_debug).pack(side=tk.LEFT)

        # CONTRÔLES
        frame_controls = tk.Frame(main_container, bg="#f5f5f5")
        frame_controls.pack(fill="x", pady=(0, 10))

        self.btn_start = ttk.Button(frame_controls, text="▶️ DÉMARRER",
                                    style="Primary.TButton",
                                    command=self.start_processing)
        self.btn_start.pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))

        self.btn_pause = ttk.Button(frame_controls, text="⏸️ PAUSE",
                                    command=self.toggle_pause, state=tk.DISABLED)
        self.btn_pause.pack(side=tk.LEFT, padx=5)

        self.btn_stop = ttk.Button(frame_controls, text="⏹️ ARRÊTER",
                                   style="Stop.TButton",
                                   command=self.stop_processing, state=tk.DISABLED)
        self.btn_stop.pack(side=tk.LEFT, padx=(5, 0))

        # STATS
        frame_stats = ttk.LabelFrame(main_container, text="📊 Statistiques", padding=10)
        frame_stats.pack(fill="x", pady=(0, 10))

        stats_grid = tk.Frame(frame_stats, bg="#f5f5f5")
        stats_grid.pack(fill="x")

        self.stat_labels = {}
        stat_configs = [
            ('total', 'Total', '#3498db'),
            ('traites', 'Traités', '#95a5a6'),
            ('ok', 'Trouvés', '#27ae60'),
            ('ko', 'Non trouvés', '#f39c12'),
            ('erreurs', 'Erreurs', '#e74c3c'),
        ]

        for i, (key, label, color) in enumerate(stat_configs):
            frame = tk.Frame(stats_grid, bg=color, relief="ridge", bd=2)
            frame.grid(row=0, column=i, padx=5, pady=5, sticky="ew")
            stats_grid.columnconfigure(i, weight=1)

            tk.Label(frame, text=label, font=("Segoe UI", 8),
                    bg=color, fg="white").pack()
            lbl = tk.Label(frame, text="0", font=("Segoe UI", 16, "bold"),
                           bg=color, fg="white")
            lbl.pack()
            self.stat_labels[key] = lbl

        self.lbl_time = ttk.Label(frame_stats, text="⏱️ Temps : 00:00",
                                  font=("Segoe UI", 9, "bold"))
        self.lbl_time.pack(pady=(5, 0))

        self.progress = ttk.Progressbar(frame_stats, mode='determinate')
        self.progress.pack(fill="x", pady=(5, 0))

        # JOURNAL
        frame_log = ttk.LabelFrame(main_container, text="📋 Journal", padding=10)
        frame_log.pack(fill="both", expand=True)

        self.log_area = scrolledtext.ScrolledText(
            frame_log, height=12, font=("Consolas", 8),
            bg="#ffffff", wrap=tk.WORD
        )
        self.log_area.pack(fill="both", expand=True)

        self.log_area.tag_config("INFO", foreground="#3498db")
        self.log_area.tag_config("SUCCESS", foreground="#27ae60", font=("Consolas", 8, "bold"))
        self.log_area.tag_config("WARNING", foreground="#f39c12", font=("Consolas", 8, "bold"))
        self.log_area.tag_config("ERROR", foreground="#e74c3c", font=("Consolas", 8, "bold"))
        self.log_area.tag_config("DEBUG", foreground="#95a5a6")

    def log(self, message, level="INFO"):
        """
        Logging avec horodatage. Thread-safe : peut être appelé depuis le thread
        de scraping, l'écriture réelle dans le widget est toujours exécutée sur
        le thread principal Tkinter via root.after.
        """
        self.root.after(0, self._log_on_main_thread, message, level)

    def _log_on_main_thread(self, message, level):
        if level == "DEBUG" and not self.mode_debug.get():
            return

        timestamp = datetime.now().strftime("%H:%M:%S")
        symbols = {"INFO": "ℹ️", "SUCCESS": "✅", "WARNING": "⚠️", "ERROR": "❌", "DEBUG": "🔍"}
        symbol = symbols.get(level, "•")

        self.log_area.insert(tk.END, f"[{timestamp}] {symbol} {message}\n", level)
        self.log_area.see(tk.END)

    def clear_logs(self):
        """Effacer logs"""
        self.log_area.delete('1.0', tk.END)

    def browse_file(self):
        """Sélection fichier"""
        filename = filedialog.askopenfilename(
            title="Sélectionner le fichier Excel",
            filetypes=[("Excel", "*.xlsx *.xls"), ("Tous", "*.*")]
        )
        if filename:
            self.file_path.set(filename)
            self.log(f"Fichier : {os.path.basename(filename)}", "SUCCESS")

    def update_stats(self):
        """
        MAJ statistiques. Thread-safe : peut être appelé depuis le thread de
        scraping, la mise à jour des widgets est exécutée sur le thread principal.
        """
        self.root.after(0, self._update_stats_on_main_thread)

    def _update_stats_on_main_thread(self):
        for key, label in self.stat_labels.items():
            label.config(text=str(self.stats[key]))

        if self.stats['total'] > 0:
            progress = (self.stats['traites'] / self.stats['total']) * 100
            self.progress['value'] = progress

        if self.stats['debut']:
            elapsed = time.time() - self.stats['debut']
            mins, secs = divmod(int(elapsed), 60)
            self.lbl_time.config(text=f"⏱️ Temps : {mins:02d}:{secs:02d}")

    def start_processing(self):
        """Démarrage"""
        if not self.file_path.get():
            messagebox.showwarning("Attention", "Veuillez sélectionner un fichier")
            return

        try:
            df = pd.read_excel(self.file_path.get(), dtype=object)
            if 'nom' not in df.columns:
                messagebox.showerror("Erreur", "Colonne 'nom' introuvable")
                return
        except Exception as e:
            messagebox.showerror("Erreur", f"Impossible de lire le fichier:\n{e}")
            return

        if not messagebox.askyesno("Confirmation",
            f"Lancer le traitement de {len(df)} lignes ?"):
            return

        self.clear_logs()
        self.stats = {
            'total': len(df), 'traites': 0, 'ok': 0,
            'ko': 0, 'erreurs': 0, 'debut': time.time()
        }
        self.update_stats()

        self.is_running = True
        self.stop_requested = False
        self.pause_requested = False
        self.btn_start.config(state=tk.DISABLED)
        self.btn_pause.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.NORMAL)

        threading.Thread(target=self.run_scraper, daemon=True).start()

    def toggle_pause(self):
        """Pause/Reprise"""
        self.pause_requested = not self.pause_requested
        if self.pause_requested:
            self.btn_pause.config(text="▶️ REPRENDRE")
            self.log("Pause", "WARNING")
        else:
            self.btn_pause.config(text="⏸️ PAUSE")
            self.log("Reprise", "INFO")

    def stop_processing(self):
        """Arrêt"""
        if messagebox.askyesno("Confirmation", "Arrêter le traitement ?"):
            self.stop_requested = True
            self.log("Arrêt demandé", "WARNING")

    def _on_row_done(self, idx, kind):
        """Callback exécuté par le moteur de scraping après chaque ligne traitée."""
        self.stats['traites'] += 1
        if kind == "ok":
            self.stats['ok'] += 1
        elif kind == "ko":
            self.stats['ko'] += 1
        else:
            self.stats['erreurs'] += 1
        self.update_stats()

    def generate_unique_output_path(self, input_path):
        """
        Génère un chemin de sortie unique pour éviter d'écraser les fichiers existants.
        Format: Nom_ENRICHI.xlsx, Nom_ENRICHI_R1.xlsx, Nom_ENRICHI_R2.xlsx...
        """
        directory = os.path.dirname(input_path)
        filename = os.path.basename(input_path)
        base, ext = os.path.splitext(filename)

        # On retire les suffixes précédents pour repartir d'un nom propre
        # Si on relance un fichier déjà enrichi (ex: Test_ENRICHI_R1.xlsx), on veut retrouver "Test"
        if "_ENRICHI" in base:
            base_clean = base.split("_ENRICHI")[0]
        else:
            base_clean = base

        # Tentative de base
        new_filename = f"{base_clean}_ENRICHI{ext}"
        full_path = os.path.join(directory, new_filename)

        counter = 1
        while os.path.exists(full_path):
            # Si le fichier existe déjà, on ajoute _R{counter}
            new_filename = f"{base_clean}_ENRICHI_R{counter}{ext}"
            full_path = os.path.join(directory, new_filename)
            counter += 1

        return full_path

    def run_scraper(self):
        """Moteur principal (tourne dans un thread de fond)"""
        input_path = self.file_path.get()
        output_path = self.generate_unique_output_path(input_path)
        self.output_path = output_path

        self.log("📂 Sortie :", "INFO")
        self.log(f"   1. {os.path.basename(output_path)}", "INFO")

        try:
            # Chargement
            self.log("📖 Chargement fichier...", "INFO")
            df = pd.read_excel(input_path, dtype=object)

            self.log(f"✅ {len(df)} lignes chargées", "SUCCESS")

            self.engine.process(
                df,
                auto_save_interval=self.auto_save_interval.get(),
                headless=self.mode_headless.get(),
                on_row_done=self._on_row_done,
                on_save=lambda current_df: self.save_excel_safe(current_df, output_path),
            )

            # === SAUVEGARDE FINALE ===
            self.log("💾 Finalisation des fichiers...", "INFO")
            self.save_excel_safe(df, output_path)

            self.log("=" * 60, "SUCCESS")
            self.root.after(0, lambda: messagebox.showinfo("Terminé", "Traitement terminé !\n\n"))

        except BrowserNotFoundError as e:
            error_message = str(e)
            self.log(f"❌ NAVIGATEUR INTROUVABLE : {error_message}", "ERROR")
            self.root.after(0, lambda: messagebox.showerror("Navigateur introuvable", error_message))

        except Exception as e:
            error_message = str(e)
            self.log(f"❌ ERREUR CRITIQUE : {error_message}", "ERROR")
            self.log(traceback.format_exc(), "DEBUG")
            self.root.after(0, lambda: messagebox.showerror("Erreur", f"Erreur critique :\n{error_message}"))

        finally:
            self.root.after(0, self.reset_ui)

    def save_excel_safe(self, df, path):

        try:
            # On crée une copie pour ne pas casser le DF en mémoire
            df_export = df.copy()

            if 'datenaissance' in df_export.columns:
                df_export['datenaissance'] = df_export['datenaissance'].apply(
                    lambda val: self.engine.to_french_date(val, best_effort=True) or ""
                )

            df_export.to_excel(path, index=False)
        except Exception as e:
            self.log(f"Erreur sauvegarde : {e}", "ERROR")

    def reset_ui(self):
        """Réinitialisation interface (toujours exécutée sur le thread principal)"""
        self.is_running = False
        self.btn_start.config(state=tk.NORMAL)
        self.btn_pause.config(state=tk.DISABLED, text="⏸️ PAUSE")
        self.btn_stop.config(state=tk.DISABLED)
