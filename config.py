"""Configuration du scraper NIU : valeurs par défaut et chargement depuis un fichier JSON optionnel."""
import json
import os
import sys

# === CONFIGURATION DGI (valeurs par défaut, surchargeables via nui_scraping_config.json) ===
DEFAULT_CONFIG = {
    'URL': "https://teledeclaration-dgi.cm/modules/Common/Account/Login.aspx",
    'SEL_BOUTON_OUVRIR': "#General_textLabelXX",
    'SEL_CHAMP_NOM': "#txtRAISON_SOCIALE3",
    'SEL_CHAMP_DATE': "#txtDATECREATION3_myText",
    'SEL_BOUTON_RECHERCHER': "#btnFIND",
    'SEL_RESULTAT_NIU': "#TabContainer1_TabPanelLogin_txtloginuser",
    'SEL_RESULTAT_VOISIN': "table#gridVoisins tr:nth-child(2) td:nth-child(2) a",  # Cible le premier lien <a> contenu dans une cellule <td>.
    'TIMEOUT_PAGE': 100000,
    'TIMEOUT_ELEMENT': 6000,
    'TIMEOUT_RECHERCHE': 4000,
    'MAX_RETRY_CONNEXION': 3,
    'DELAY_TYPING': 10,
    'DELAY_ENTRE_RECHERCHES': 0.5
}

CONFIG_FILENAME = "nui_scraping_config.json"

# Statuts NIU qui indiquent qu'une ligne n'a PAS besoin d'être retraitée (reprise de traitement)
STATUTS_DEJA_TRAITES_EXCLUS = ("", "NON TROUVÉ", "ERREUR", "NOM MANQUANT")


def get_base_path():
    """Dossier de l'exécutable (mode gelé PyInstaller) ou du script (mode développement)."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def load_config():
    """
    Charge la config depuis un fichier JSON placé à côté du script (ou de l'exe),
    en complément des valeurs par défaut. Permet d'ajuster sélecteurs/timeouts
    si le site DGI change sans avoir à modifier le code ni reconstruire l'exe.
    """
    base_path = get_base_path()
    config_path = os.path.join(base_path, CONFIG_FILENAME)
    config = DEFAULT_CONFIG.copy()

    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config.update(json.load(f))
        except Exception as e:
            print(f"Config invalide ({config_path}), valeurs par défaut utilisées : {e}", file=sys.stderr)

    return config
