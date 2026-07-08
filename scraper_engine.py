"""
Moteur de scraping Playwright pour la recherche de NIU sur le portail DGI.
Ne dépend pas de Tkinter : toute communication vers l'UI passe par les
callbacks fournis (log, should_stop, should_pause), ce qui le rend
testable indépendamment de l'interface graphique.
"""
import os
import re
import time
from datetime import datetime

import pandas as pd
from playwright.sync_api import sync_playwright, Page, TimeoutError as PlaywrightTimeout

from config import STATUTS_DEJA_TRAITES_EXCLUS


class BrowserNotFoundError(Exception):
    """Levée quand le Chromium embarqué par Playwright est introuvable ou incomplet."""


class NIUScraperEngine:

    def __init__(self, config, log_callback, should_stop, should_pause):
        self.config = config
        self.log = log_callback
        self.should_stop = should_stop
        self.should_pause = should_pause

    def to_french_date(self, val, best_effort=False):
        """
        Normalise une valeur de date (Timestamp pandas, ISO, déjà au format FR...)
        en chaîne JJ/MM/AAAA. Retourne None si la valeur est vide/absente.

        best_effort=True active une dernière tentative via pd.to_datetime pour
        les formats non reconnus (utilisé uniquement à l'export Excel, pour ne
        pas laisser passer une valeur brute mal formatée dans le fichier final).
        """
        if pd.isna(val) or str(val).strip() == "":
            return None

        # 1. Si c'est un objet DATE/TIMESTAMP (cas fréquent Excel)
        # Pandas lit souvent "29/10/1996" comme un Timestamp(1996-10-29 00:00:00)
        if isinstance(val, (pd.Timestamp, datetime)):
            return val.strftime('%d/%m/%Y')

        val_str = str(val).strip()

        # 2. Si c'est du TEXTE avec format ISO (ex: "1996-10-29 00:00:00")
        if " 00:00:00" in val_str:
            val_str = val_str.replace(" 00:00:00", "")

        # 3. Si c'est du format ISO simple "YYYY-MM-DD"
        if re.match(r'^\d{4}-\d{2}-\d{2}$', val_str):
            try:
                return datetime.strptime(val_str, '%Y-%m-%d').strftime('%d/%m/%Y')
            except ValueError:
                pass

        # 4. Si c'est déjà du format français "JJ/MM/AAAA"
        if re.match(r'^\d{2}/\d{2}/\d{4}$', val_str):
            return val_str  # On ne touche à rien, c'est parfait.

        if best_effort:
            try:
                dt = pd.to_datetime(val_str, dayfirst=True, errors='coerce')
                if not pd.isna(dt):
                    return dt.strftime('%d/%m/%Y')
            except Exception:
                pass

        return val_str  # Retourne tel quel en dernier recours

    def normalize_date(self, val):
        return self.to_french_date(val)

    def _check_browser_available(self, playwright):
        """
        Vérifie, avant de tenter un lancement, que l'exécutable Chromium attendu
        par Playwright existe bien sur disque. Évite un plantage tardif et peu
        clair (trace Playwright brute) si le dossier 'browsers' livré à côté de
        l'exe est absent, incomplet, ou d'une révision différente de celle
        attendue par la version de Playwright embarquée — le cas le plus
        fréquent étant un dossier 'browsers' supprimé/modifié par un antivirus,
        ou un build où le dossier 'browsers' n'a pas été régénéré avec la même
        version de Playwright que celle empaquetée dans l'exe.
        """
        chemin = playwright.chromium.executable_path
        if not chemin or not os.path.exists(chemin):
            raise BrowserNotFoundError(
                "Navigateur Chromium introuvable "
                f"(chemin attendu : {chemin or 'inconnu'}).\n\n"
                "Cause probable : le dossier 'browsers' livré avec l'application est "
                "absent, incomplet, ou a été modifié après l'installation "
                "(par exemple par un antivirus).\n\n"
                "Solution : réinstallez l'application."
            )

    def search_niu(self, page: Page, nom, date_str):
        """Recherche NIU pour une personne"""
        try:
            # Remplissage champ nom
            self.log(f"  🔍 Remplissage : {nom}", "DEBUG")
            page.fill(self.config['SEL_CHAMP_NOM'], "")
            page.type(self.config['SEL_CHAMP_NOM'], nom, delay=self.config['DELAY_TYPING'])
            page.keyboard.press("Tab")

            # Date si disponible
            if date_str:
                self.log(f"  📅 Date : {date_str}", "DEBUG")
                page.click(self.config['SEL_CHAMP_DATE'])
                page.keyboard.press("Control+A")
                page.keyboard.press("Delete")
                date_digits = date_str.replace("/", "")
                page.type(self.config['SEL_CHAMP_DATE'], date_digits, delay=50)
                page.keyboard.press("Tab")

            # Clic recherche
            self.log("  🔎 Lancement recherche...", "DEBUG")
            page.click(self.config['SEL_BOUTON_RECHERCHER'])

            # Attente résultat
            resultat = "NON TROUVÉ"
            try:
                page.wait_for_selector(
                    self.config['SEL_RESULTAT_NIU'],
                    state="visible",
                    timeout=self.config['TIMEOUT_RECHERCHE']
                )

                # Lecture NIU
                niu = page.input_value(self.config['SEL_RESULTAT_NIU']).strip()
                if not niu:
                    niu = page.inner_text(self.config['SEL_RESULTAT_NIU']).strip()

                if niu:
                    resultat = niu

            except PlaywrightTimeout:
                pass
            # Tentative B: Lien dans la table des voisins (le cas que vous avez décrit)
            if resultat == "NON TROUVÉ":
                try:
                    # Attente du sélecteur générique pour la table
                    page.wait_for_selector(self.config['SEL_RESULTAT_VOISIN'], state="visible", timeout=self.config['TIMEOUT_RECHERCHE'])

                    # Récupère le texte du premier lien trouvé
                    niu_voisin = page.inner_text(self.config['SEL_RESULTAT_VOISIN']).strip()

                    if niu_voisin:
                        resultat = niu_voisin
                        self.log("  ✅ Trouvé via Table Voisin", "DEBUG")

                except PlaywrightTimeout:
                    self.log("  ❌ Pas de résultat dans la Table Voisin", "DEBUG")
                    pass

            # --- SECTION CRITIQUE DE NETTOYAGE ---

            # 1. Vider le Nom
            page.evaluate(f"document.querySelector('{self.config['SEL_CHAMP_NOM']}').value = ''")

            # 2. Vider la Date
            page.evaluate(f"document.querySelector('{self.config['SEL_CHAMP_DATE']}').value = ''")

            # 3. [AJOUT IMPORTANT] Vider le champ Résultat (NIU)
            # On utilise un try/catch JS au cas où le champ ne supporterait pas .value = '' (ex: si c'est un span)
            try:
                page.evaluate(f"""
                    var el = document.querySelector('{self.config['SEL_RESULTAT_NIU']}');
                    if (el) {{
                        if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {{
                            el.value = '';
                        }} else {{
                            el.innerText = '';
                        }}
                    }}
                """)
            except Exception as e_clear:
                self.log(f"  ⚠️ Warning nettoyage résultat : {e_clear}", "DEBUG")

            time.sleep(self.config['DELAY_ENTRE_RECHERCHES'])

            return resultat

        except Exception as e:
            self.log(f"  ❌ Erreur recherche : {str(e)}", "DEBUG")
            return "ERREUR"

    def connect(self, page: Page):
        """Connexion au portail DGI avec retry. Retourne True si le formulaire est prêt."""
        for attempt in range(self.config['MAX_RETRY_CONNEXION']):
            try:
                self.log(f"🔗 Connexion (tentative {attempt + 1})...", "INFO")

                page.goto(self.config['URL'], timeout=self.config['TIMEOUT_PAGE'])
                time.sleep(3)
                page.wait_for_load_state('networkidle', timeout=15000)

                # Ouverture formulaire
                self.log("🔓 Ouverture formulaire...", "DEBUG")

                try:
                    page.wait_for_selector(
                        self.config['SEL_BOUTON_OUVRIR'],
                        state="visible",
                        timeout=self.config['TIMEOUT_ELEMENT']
                    )
                    time.sleep(1)
                    page.click(self.config['SEL_BOUTON_OUVRIR'])
                except Exception:
                    self.log("Essai JavaScript...", "DEBUG")
                    page.evaluate(
                        f"document.querySelector('{self.config['SEL_BOUTON_OUVRIR']}').click()"
                    )

                # Vérification
                page.wait_for_selector(
                    self.config['SEL_CHAMP_NOM'],
                    state="visible",
                    timeout=self.config['TIMEOUT_ELEMENT']
                )

                self.log("✅ Formulaire prêt !", "SUCCESS")
                return True

            except Exception as e:
                self.log(f"❌ Tentative {attempt + 1} échouée : {str(e)}", "ERROR")
                if attempt < self.config['MAX_RETRY_CONNEXION'] - 1:
                    self.log("⏳ Attente 5s...", "INFO")
                    time.sleep(5)

        return False

    def process(self, df, auto_save_interval, headless, on_row_done, on_save):
        """
        Traite chaque ligne de df (colonnes 'nom' / 'datenaissance'), remplit la
        colonne 'NIU'. Les lignes déjà pourvues d'un NIU valide sont sautées,
        ce qui permet de relancer un fichier partiellement traité sans tout refaire.

        on_row_done(idx, kind) est appelé après chaque ligne, kind in {"ok", "ko", "erreur"}.
        on_save(df) est appelé pour la sauvegarde périodique/finale.
        """
        if 'NIU' not in df.columns:
            df['NIU'] = ""

        self.log("🌐 Démarrage navigateur...", "INFO")

        with sync_playwright() as p:
            self._check_browser_available(p)

            browser = p.chromium.launch(
                headless=headless,
                slow_mo=50,
                args=['--disable-blink-features=AutomationControlled']
            )

            context = browser.new_context(
                viewport={'width': 1280, 'height': 800}
            )
            page = context.new_page()

            if not self.connect(page):
                browser.close()
                raise Exception("Échec connexion après plusieurs tentatives")

            self.log("=" * 60, "INFO")
            self.log("🚀 DÉBUT DU TRAITEMENT", "INFO")
            self.log("=" * 60, "INFO")

            for idx, row in df.iterrows():
                # Gestion pause/arrêt
                while self.should_pause() and not self.should_stop():
                    time.sleep(0.5)

                if self.should_stop():
                    self.log("⏹️ Arrêt", "WARNING")
                    break

                # Reprise : on saute les lignes déjà résolues lors d'un run précédent
                niu_existant = row.get('NIU', '')
                if not pd.isna(niu_existant) and str(niu_existant).strip() not in STATUTS_DEJA_TRAITES_EXCLUS:
                    self.log(f"[{idx + 1}/{len(df)}] ⏭️ Déjà traité ({niu_existant}), ligne ignorée", "DEBUG")
                    on_row_done(idx, "ok")
                    continue

                # Extraction (gestion des cellules vides/NaN)
                nom_val = row.get('nom', '')
                nom = "" if pd.isna(nom_val) else str(nom_val).strip()
                date_str = self.normalize_date(row.get('datenaissance', ''))

                self.log(f"[{idx + 1}/{len(df)}] 👤 {nom or '(nom vide)'}", "INFO")

                if not nom:
                    df.at[idx, 'NIU'] = "NOM MANQUANT"
                    self.log("   ⚠️ Nom vide, ligne ignorée", "WARNING")
                    on_row_done(idx, "erreur")
                    continue

                try:
                    niu = self.search_niu(page, nom, date_str)

                    # Tentative 2 : Nom court (si échec et si le nom est assez long)
                    if niu == "NON TROUVÉ":
                        mots = nom.split()
                        # S'il y a plus de 2 mots, on essaie avec les 2 premiers
                        if len(mots) > 2:
                            nom_court = " ".join(mots[:2])
                            self.log(f"   🔄 Retentative avec : {nom_court}", "INFO")
                            niu = self.search_niu(page, nom_court, date_str)

                    if niu and niu not in ["NON TROUVÉ", "ERREUR"]:
                        df.at[idx, 'NIU'] = niu
                        self.log(f"   ✅ NIU : {niu}", "SUCCESS")
                        on_row_done(idx, "ok")
                    elif niu == "NON TROUVÉ":
                        df.at[idx, 'NIU'] = "NON TROUVÉ"
                        self.log("   ⚠️ Non trouvé", "WARNING")
                        on_row_done(idx, "ko")
                    else:
                        df.at[idx, 'NIU'] = "ERREUR"
                        self.log("   ❌ Erreur", "ERROR")
                        on_row_done(idx, "erreur")

                except Exception as e:
                    df.at[idx, 'NIU'] = "ERREUR"
                    self.log(f"   ❌ Exception : {str(e)}", "ERROR")
                    on_row_done(idx, "erreur")

                # Sauvegarde auto
                if (idx + 1) % auto_save_interval == 0:
                    self.log("💾 Sauvegarde auto...", "INFO")
                    on_save(df)

            browser.close()
