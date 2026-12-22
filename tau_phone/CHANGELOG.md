## 0.4.0

- Option „Beim Sprechen unterbrechen (Beta)“ für Assist- und TRC-Gespräche. Die Erkennung läuft lokal und puffert den Anfang des Einwurfs.
- Die Assist-Verbindung liest Ereignisse bereits beim Senden von Sprache. Unterstützte Pipelines können die Antwort früher abspielen.
- Nur das Add-on aktualisieren. Für erste Tests ein Headset oder den Telefonhörer verwenden.

## 0.3.0

- Anrufoptionen mit Ansage, Kontakt, Startzeit und Auswahl des Verhaltens nach der Ansage.
- Dynamische Kontaktliste im Home-Assistant-Aktionseditor. Dafür auch die Integration auf 0.3.0 aktualisieren und Home Assistant Core neu starten.

## 0.2.0

- Eine leere Telefon-PIN erlaubt KI-Anrufe mit aktiven Kontakten. Eine vorhandene PIN lässt sich ausdrücklich entfernen.
- Die optionale Integration unterstützt Kontaktnamen, Textansagen und drei Anschlussaktionen. Für die neuen Felder auch die Integration aktualisieren.
- Der gemeinsame Schlüssel kann im Add-on erzeugt werden.

## 0.1.1

- Beim Auflegen am Telefon wechselt die Anzeige eines laufenden Gesprächs auf „Beendet“. Das gilt auch während der Ansage, der PIN-Eingabe und beim Zuhören.
- Die App setzt die Gesprächszeit und Eingaben der Telefontastatur beim Verbindungsende zurück. Ergebnisse abgeschlossener Audiotests bleiben sichtbar.
- Eine Pipeline lässt sich auch vor der PIN-Einrichtung speichern. Die Oberfläche prüft die gespeicherte Auswahl und weist auf fehlende Angaben hin.
- Bei bestehender SIP-Verbindung und unveränderten Zugangsdaten bleibt die Registrierung beim Speichern erhalten.
