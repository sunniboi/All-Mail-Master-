# Entwurf: Dateifreigabe mit Zustimmung im Chat

Stand 04.12.2026. Noch nicht gebaut.

## Ziel

Claude darf Dateien vom eigenen PC oder Server an Mail-Entwürfe hängen, auch wenn man nur
das Handy dabeihat. Jede Installation läuft für sich (eigene Cloud, eigener Schlüssel).
Es soll leicht zu bedienen und trotzdem sicher sein.

## Betriebsarten (Wahl bei der Einrichtung)

| Wahl | Ohne Rückfrage | Mit Zustimmung im Chat |
|---|---|---|
| Sicher (voreingestellt) | Ordner `AMM-Freigabe` | nichts |
| Eigene Ordner | die gewählten Ordner | nichts |
| Ganzer PC | die gewählten Ordner | alles andere im Benutzerordner und auf externen Laufwerken |

Die Wahl wird nur auf dem PC gespeichert und nur dort geändert.

## Ablauf bei „Ganzer PC“

1. Man bittet Claude, etwa: „Häng die Rechnung vom Mai an.“
2. Claude sucht auf dem PC. Gesucht wird nach Dateinamen, Inhalte werden nicht gelesen.
3. Liegt die Datei außerhalb der freien Ordner, merkt sich der PC den Auftrag und meldet
   Dateiname, Ordner, Größe und Empfänger zurück.
4. Claude zeigt das an. Man schreibt „freigeben“.
5. Der PC führt genau den gemerkten Auftrag aus. Danach ist die Zustimmung verbraucht.

## Grenzen (gelten immer, auch mit Zustimmung)

- Gesperrt: versteckte Dateien und Ordner (`.ssh`, `.config`, `.env` ...), Schlüsseldateien,
  Passwortspeicher, Browserprofile, Systemordner.
- Im Chat gibt es nur „einmal erlauben“. Ordner dauerhaft freigeben geht nur am PC.
- Die Zustimmung nennt nur die Auftragsnummer. Dateien und Empfänger lassen sich damit
  nicht austauschen.
- Eine offene Anfrage verfällt nach 10 Minuten.
- Es entsteht nur ein Entwurf. Gesendet wird weiterhin erst nach „absenden“.
- Der PC führt ein Protokoll, welche Datei wann an welchen Entwurf ging.

## Bekannte Schwäche

Wer die Verbindungsadresse kennt, kann selbst „freigeben“ auslösen. Die Zustimmung im Chat
schützt vor Versehen, nicht vor einem gestohlenen Zugang. Gegen diesen Fall helfen die
Sperrliste, die Voreinstellung „Sicher“ und das Protokoll.

## Wege, die zur Wahl standen

- **AMM-Seite mit PIN:** schützt auch bei gestohlenem Zugang, braucht eine zweite Seite und PIN.
- **Fenster am PC:** sicher, aber nutzlos, wenn man unterwegs ist.
- **Zustimmung im Chat (gewählt):** am bequemsten, geht am Handy und auf Servern ohne Bildschirm.

## Gehört dazu

- Einrichtung des Schlüssels und des Abholdienstes für jeden Nutzer, mit Anleitung.
- Windows mitdenken (Pfade, Autostart, Sperrliste). Hier nicht testbar.

## Nicht Teil davon

Suche in Dateiinhalten, Sandbox, Verschlüsselung der Freigabeordner, Versand direkt vom PC.

## Offen für die Umsetzung

Genaue Werkzeugnamen, Format der Einstellungsdatei, Größen- und Trefferbegrenzungen.
