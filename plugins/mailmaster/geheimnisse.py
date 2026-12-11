"""Passwörter und Schlüssel. Es gibt keine Klartextdatei mehr.

Woher die Werte kommen, in dieser Reihenfolge:
1. systemd-Anmeldedaten (CREDENTIALS_DIRECTORY): Für den Dienst auf dem Server. Die Werte sind
   verschlüsselt an diesen Rechner gebunden (systemd-creds) und liegen nur zur Laufzeit im Speicher.
2. Schlüsselbund des Systems (keyring): Für die Einrichtung am Desktop.
Ohne eines von beiden wird nichts gelesen und nichts gespeichert.
"""

import hashlib
import os
import subprocess
import sys
from pathlib import Path

DIENST = "mailmaster"
LIBS = Path.home() / ".local/share/mailmaster/libs"

if LIBS.exists() and str(LIBS) not in sys.path:
    sys.path.insert(0, str(LIBS))


def cred_name(adresse):
    """Name der Anmeldedatei für ein Konto. Die Adresse selbst steht nicht im Dateinamen."""
    return "mm-" + hashlib.sha256(adresse.encode("utf-8")).hexdigest()[:20]


def keyring_verfügbar():
    try:
        import keyring  # noqa: F401
        return True
    except ImportError:
        return False


def keyring_installieren():
    LIBS.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", str(LIBS), "keyring"],
                       check=True, timeout=300, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (subprocess.SubprocessError, OSError):
        return False
    if str(LIBS) not in sys.path:
        sys.path.insert(0, str(LIBS))
    return keyring_verfügbar()


def _aus_anmeldedaten(name):
    verzeichnis = os.environ.get("CREDENTIALS_DIRECTORY")
    if not verzeichnis:
        return None
    datei = Path(verzeichnis) / name
    return datei.read_text(encoding="utf-8").strip() if datei.is_file() else None


def passwort_lesen(adresse):
    """Gibt das Passwort zurück oder None. Nie aus einer Klartextdatei."""
    gefunden = _aus_anmeldedaten(cred_name(adresse))
    if gefunden:
        return gefunden
    if keyring_verfügbar():
        import keyring
        return keyring.get_password(DIENST, adresse)
    return None


def passwort_speichern(adresse, passwort):
    if not keyring_verfügbar():
        raise RuntimeError("Kein Schlüsselbund vorhanden. Passwörter werden aus Sicherheitsgründen nicht gespeichert.")
    import keyring
    keyring.set_password(DIENST, adresse, passwort)


def passwort_löschen(adresse):
    if keyring_verfügbar():
        import keyring
        from keyring.errors import PasswordDeleteError
        try:
            keyring.delete_password(DIENST, adresse)
        except PasswordDeleteError:
            pass
