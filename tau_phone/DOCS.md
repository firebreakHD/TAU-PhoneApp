# TAU Phone einrichten

## Zwei Konten

1. Das persönliche Konto in der iPhone-App als Linphone-Konto anmelden. Mikrofon und Mitteilungen erlauben. Das zweite Konto gehört ausschließlich dem Add-on. Keine zusätzlichen Geräte erforderlich.
2. **Weboberfläche öffnen**. Als Benutzername von TAU nur den Teil vor dem @ und das dazugehörige Passwort eintragen. Der Server ist sip.linphone.org mit TLS. Das persönliche Passwort bleibt auf dem iPhone.
3. **Kontakt hinzufügen**. Anzeigename und persönlichen Linphone-Benutzernamen eintragen. **Aktiv** und **Anrufe aktiver Kontakte automatisch annehmen** einschalten.
4. **Nur Audiotest** wählen, **Speichern und verbinden**. Oben auf **Registriert** warten. Leere Geheimnisfelder behalten gespeicherte Werte. Neue Werte überschreiben alte.
5. Vom iPhone aus die Adresse des zweiten Kontos im Format `sip:benutzer@sip.linphone.org` anrufen. Die Ansage abwarten, vier Sekunden deutlich sprechen. Die Stimme sollte zurückgespielt werden. Der Anruf endet automatisch.
6. In der Oberfläche den persönlichen Kontakt wählen und **Sofort → Audiotest** drücken. Am iPhone abheben und den Test wiederholen. Keine PIN für das Echo nötig.
7. **In 12 Minuten → Audiotest** drücken. Countdown prüfen. WLAN am iPhone ausschalten, mobile Daten eingeschaltet lassen, Linphone in den Hintergrund legen und das iPhone mindestens zehn Minuten sperren. Die App nicht aus der App-Übersicht wegwischen. Auf dem Sperrbildschirm annehmen und beide Sprachrichtungen prüfen. Der Timer wählt nur einmal und belegt bis dahin die Leitung. **Abbrechen / Auflegen** verwirft ihn.
8. Auch vom Mobilfunknetz aus TAU anrufen. Nach Netzwechsel und längerer Inaktivität erneut prüfen. Erst ein erfolgreicher externer Anruf mit Sprache bestätigt den gesamten Weg.

## Mit der KI sprechen

Die Auswahl wird unabhängig von der PIN gespeichert. Ohne hinterlegte PIN starten KI-Gespräche direkt. Die Adresse eines aktiven Kontakts kann gefälscht werden. Keine sensiblen Geräte oder Daten freigeben. Zum Testen der Leitung ist weiterhin der Audiotest verfügbar.

In Home Assistant zuerst einen Sprachassistenten mit STT und TTS einrichten und dort testen. Für lokale Verarbeitung zum Beispiel Whisper und Piper wählen.

- **Assist** – unter Gesprächspartner die gewünschte HA-Pipeline auswählen. Die Liste kommt über die HA-WebSocket-API. Der Stern in der Telefontastatur unterbricht die Wiedergabe einer KI-Antwort. Nacheinander sprechen.
- **TRC / TAU** – zusätzlich die Sprachpipeline für STT/TTS, die interne TRC-Basisadresse samt Port, den Chat-Token und das Profil angeben. Beispiel für das Adressformat `http://interner-host:8099`. Im Zweifel den tatsächlichen Hostnamen der TRC-App verwenden. Direkter TRC-Betrieb verwendet den Wissensmodus. Für die bestehende TRC-Conversation-Integration eine HA-Pipeline mit diesem Agenten wählen.
- Telefon-PIN leer lassen oder optional 6 bis 10 Ziffern setzen und speichern. Für eine vorhandene PIN „Gespeicherte PIN entfernen“ auswählen und speichern. Nach der Registrierung am iPhone TAU anrufen oder **Gespräch starten** drücken. Falls aktiviert, PIN nach der Ansage zügig auf der Telefontastatur eingeben. Kein # erforderlich. Drei Fehlversuche innerhalb von fünf Minuten sperren Gespräche vorübergehend. Nach der Begrüßung kurz sprechen, Antwort abwarten, Folgefrage stellen. Beenden mit Auflegen. **Audiotest** führt immer nur den Test aus.

## Anrufoptionen

Kontakt und Startzeit auswählen. Unter **Anrufoptionen** einen Text eingeben und das Verhalten nach der Ansage auswählen. **Gespräch führen** öffnet den Dialog. **Auf das Auflegen warten** hält die Verbindung ohne Spracherkennung bis zum Auflegen oder zum Vier-Minuten-Limit. **Direkt auflegen** erfordert einen Text und beendet den Anruf nach dessen Wiedergabe. **Anrufen** verwendet diese Einstellungen auch bei späterem Start. **Audiotest** bleibt davon unabhängig.

## Störungen eingrenzen

| Beobachtung | Prüfen |
| --- | --- |
| App fehlt im Store | amd64, Repository-URL und Supervisor-Protokoll prüfen. |
| Anmeldung scheitert | TAU-Benutzer ohne Domain, TAU-Passwort, aktiviertes Konto, DNS, Uhrzeit und ausgehendes TLS prüfen. |
| Kein Klingeln | Rückrufziel aktiv, App mit echtem Linphone-Konto angemeldet, Benachrichtigungen erlaubt, Fokus aus. Erst im Vordergrund testen. |
| Nur eine Richtung hörbar | Mikrofonrecht und SRTP-Kompatibilität prüfen. Zwischen WLAN und Mobilfunk vergleichen. Bei restriktivem NAT kann ein Medienrelay nötig sein. Kein integrierter TURN-Dienst. |
| PIN abgelehnt | DTMF-Tastatur verwenden und die vollständige PIN ohne lange Pause eingeben. |
| Keine Pipelines | HA-WebSocket-Zugriff und verfügbare STT/TTS-Engines prüfen, Liste aktualisieren. Kein automatischer Wechsel zu einer anderen Pipeline. |
| Fehler nach PIN | Pipeline direkt in HA testen, bei TRC zusätzlich internen Host, Chat-Rolle, Profil und Streaming prüfen. |

Bei einer Fehlermeldung Uhrzeit, Richtung, Netz, Registrierungsstatus und letzte Statuszeile festhalten. Keine Passwörter, PINs oder Tokens weitergeben.
