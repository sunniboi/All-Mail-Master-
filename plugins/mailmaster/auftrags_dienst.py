#!/usr/bin/env python3
"""Holt Aufträge aus der Cloud ab und führt nur signierte, frische Aufträge aus.

Der PC öffnet keinen Zugang von außen. Er fragt selbst bei der Cloud nach.
Jeder Auftrag muss mit dem geheimen Schlüssel signiert sein, darf höchstens
120 Sekunden alt sein und darf nur einmal ausgeführt werden (Nonce).
Dateien werden nur aus den freigegebenen Ordnern gelesen (siehe server.py).
"""

import hashlib
import hmac
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import geheimnisse  # noqa: E402

KEY_KONTO = "auftrag-schluessel"
ZEITFENSTER = 120
ZUSTAND = Path.home() / ".local/share/mailmaster/auftraege_verbraucht.json"
ABFRAGE_SEK = 20


def schluessel():
    k = geheimnisse.passwort_lesen(KEY_KONTO)
    if not k:
        raise SystemExit("Kein Auftrags-Schlüssel gespeichert. Bitte einmal einrichten.")
    return k.encode()


def signatur(key, ts, nonce, körper):
    nachricht = f"{ts}.{nonce}.{körper}".encode()
    return hmac.new(key, nachricht, hashlib.sha256).hexdigest()


def verbraucht_lesen():
    """Nonce -> Zeitstempel des Auftrags. Alte Dateien (nur Liste) werden als jetzt gemerkt."""
    if not ZUSTAND.exists():
        return {}
    daten = json.loads(ZUSTAND.read_text(encoding="utf-8"))
    if isinstance(daten, list):
        return {n: time.time() for n in daten}
    return {n: float(t) for n, t in daten.items()}


def verbraucht_merken(daten):
    ZUSTAND.parent.mkdir(parents=True, exist_ok=True)
    ZUSTAND.write_text(json.dumps(daten), encoding="utf-8")


def nonce_verbrauchen(nonce, ts):
    """Merkt die Nonce, bevor der Auftrag läuft. Gibt False, wenn sie schon verbraucht ist.
    Entfernt nur Einträge, deren Auftrag außerhalb des Zeitfensters liegt, nie nach Reihenfolge."""
    daten = verbraucht_lesen()
    jetzt = time.time()
    daten = {n: t for n, t in daten.items() if jetzt - t <= 2 * ZEITFENSTER}
    if nonce in daten:
        verbraucht_merken(daten)
        return False
    daten[nonce] = float(ts)
    verbraucht_merken(daten)
    return True


def pruefe(auftrag_text, ts, nonce, sig, key, jetzt=None):
    """Gibt den Auftrag zurück, wenn alles stimmt. Sonst ValueError mit Grund."""
    jetzt = jetzt or time.time()
    try:
        ts_zahl = float(ts)
    except (TypeError, ValueError):
        raise ValueError("Zeitstempel fehlt oder ist ungültig.")
    if abs(jetzt - ts_zahl) > ZEITFENSTER:
        raise ValueError("Auftrag ist zu alt oder aus der Zukunft.")
    if not nonce or len(nonce) < 16:
        raise ValueError("Nonce fehlt.")
    erwartet = signatur(key, ts, nonce, auftrag_text)
    if not hmac.compare_digest(erwartet, sig or ""):
        raise ValueError("Signatur stimmt nicht.")
    if nonce in verbraucht_lesen():
        raise ValueError("Auftrag wurde schon ausgeführt (Wiederholung).")
    return json.loads(auftrag_text)


def fuehre_aus(auftrag):
    """Nur der Typ 'entwurf' ist erlaubt. Alles andere wird abgelehnt."""
    if auftrag.get("typ") != "entwurf":
        raise ValueError(f"Unbekannter Auftragstyp: {auftrag.get('typ')}")
    import server  # Werkzeuge der Erweiterung
    return server.create_draft({
        "account": auftrag.get("account"),
        "to": auftrag.get("to", ""),
        "subject": auftrag.get("subject", ""),
        "body": auftrag.get("body", ""),
        "anhaenge": auftrag.get("anhaenge", []),
    })


def verarbeite(auftrag_text, ts, nonce, sig):
    """Prüft und führt einen Auftrag aus. Gibt (ok, meldung) zurück."""
    key = schluessel()
    try:
        auftrag = pruefe(auftrag_text, ts, nonce, sig, key)
    except ValueError as fehler:
        return False, f"Abgelehnt: {fehler}"
    if not nonce_verbrauchen(nonce, ts):
        return False, "Abgelehnt: Auftrag wurde schon ausgeführt (Wiederholung)."
    try:
        return True, fuehre_aus(auftrag)
    except Exception as fehler:
        return False, f"Fehler: {fehler}"


def abfragen(basis_url):
    """Holt den nächsten Auftrag. Gibt None zurück, wenn keiner da ist."""
    key = schluessel()
    ts = str(int(time.time()))
    nonce = hashlib.sha256(f"{ts}{time.perf_counter()}".encode()).hexdigest()[:32]
    sig = signatur(key, ts, nonce, "")
    anfrage = urllib.request.Request(f"{basis_url}/auftrag/naechster", headers={
        "X-Zeit": ts, "X-Nonce": nonce, "X-Signatur": sig})
    try:
        with urllib.request.urlopen(anfrage, timeout=20) as antwort:
            if antwort.status == 204:
                return None
            return antwort.read().decode("utf-8")
    except urllib.error.HTTPError as fehler:
        if fehler.code == 204:
            return None
        raise


def melde(basis_url, auftrag_id, ok, meldung):
    """Meldet der Cloud signiert, ob der Entwurf angelegt wurde. Ein Fehler hier bricht den Dienst nicht ab."""
    ts = str(int(time.time()))
    nonce = hashlib.sha256(f"{ts}{time.perf_counter()}".encode()).hexdigest()[:32]
    körper = json.dumps({"id": auftrag_id, "ok": ok, "meldung": meldung[:1500]}, ensure_ascii=False)
    anfrage = urllib.request.Request(f"{basis_url}/auftrag/ergebnis", data=körper.encode("utf-8"), headers={
        "Content-Type": "application/json", "X-Zeit": ts, "X-Nonce": nonce,
        "X-Signatur": signatur(schluessel(), ts, nonce, körper)})
    try:
        with urllib.request.urlopen(anfrage, timeout=20):
            pass
    except OSError as fehler:
        print("Ergebnis konnte nicht gemeldet werden:", fehler, flush=True)


def schleife(basis_url):
    print("Auftrags-Dienst läuft. Fragt alle", ABFRAGE_SEK, "Sekunden nach.")
    while True:
        arbeit = False
        try:
            roh = abfragen(basis_url)
            if roh:
                umschlag = json.loads(roh)
                konto = json.loads(umschlag["auftrag"]).get("account", "?")
                ok, meldung = verarbeite(umschlag["auftrag"], umschlag["zeit"], umschlag["nonce"], umschlag["signatur"])
                print(f"[{konto}] " + ("OK: " if ok else "NICHT: ") + meldung, flush=True)
                melde(basis_url, umschlag["nonce"], ok, meldung)
                arbeit = True  # sofort den nächsten holen, damit kein Auftrag zu alt wird
        except Exception as fehler:
            print("Fehler bei der Abfrage:", fehler, flush=True)
        if not arbeit:
            time.sleep(ABFRAGE_SEK)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Aufruf: python3 auftrags_dienst.py <basis-url-des-dienstes>")
    schleife(sys.argv[1].rstrip("/"))
