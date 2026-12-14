import os
import sys

# ------------------------------------------------------------------
# Determinare director persistent (portabil)
# ------------------------------------------------------------------
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------------------------
# Foldere pentru date
# ------------------------------------------------------------------
POZE_DIR = os.path.join(BASE_DIR, "poze_devize")
PDF_DIR = os.path.join(BASE_DIR, "pdf_generate")
ARHIVA_DIR = os.path.join(BASE_DIR, "arhiva_devize")
DB_PATH = os.path.join(BASE_DIR, "bikeshop.db")

# ------------------------------------------------------------------
# Iconita ferestrei - cale absoluta catre app.ico
# ------------------------------------------------------------------
ICON_PATH = os.path.join(BASE_DIR, "app.ico")

# ------------------------------------------------------------------
# Setari (cu fallback %APPDATA% sau langa exe)
# ------------------------------------------------------------------
def _gaseste_sau_creeaza_settings():
    candidat_portabil = os.path.join(BASE_DIR, "settings_BikeCenter-App.json")
    if os.path.exists(candidat_portabil):
        return candidat_portabil

    if os.name == "nt":
        config_dir = os.path.join(os.environ.get("APPDATA", BASE_DIR), "BikeCenter")
    else:
        config_dir = os.path.join(os.path.expanduser("~"), ".config", "BikeCenter")

    os.makedirs(config_dir, exist_ok=True)
    return os.path.join(config_dir, "settings_BikeCenter-App.json")


SETTINGS_FILE = _gaseste_sau_creeaza_settings()

# ------------------------------------------------------------------
# Creare automata a folderelor
# ------------------------------------------------------------------
os.makedirs(POZE_DIR, exist_ok=True)
os.makedirs(PDF_DIR, exist_ok=True)
os.makedirs(ARHIVA_DIR, exist_ok=True)


# ------------------------------------------------------------------
# Helper-e pentru portabilitate
# ------------------------------------------------------------------
def rezolva_cale_poza(nume_sau_cale):
    if not nume_sau_cale:
        return None
    if os.path.isabs(nume_sau_cale) and os.path.exists(nume_sau_cale):
        return nume_sau_cale
    candidat = os.path.join(POZE_DIR, os.path.basename(nume_sau_cale))
    return candidat if os.path.exists(candidat) else None


def rezolva_cale_pdf(nume_sau_cale):
    if not nume_sau_cale:
        return None
    if os.path.isabs(nume_sau_cale) and os.path.exists(nume_sau_cale):
        return nume_sau_cale
    candidat = os.path.join(PDF_DIR, os.path.basename(nume_sau_cale))
    return candidat if os.path.exists(candidat) else None