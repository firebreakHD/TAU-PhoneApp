# TAU Phone · 0.3.0

Experimentelles Home-Assistant-OS-Add-on für amd64. Der Dienst arbeitet als eigener Linphone-Teilnehmer mit TLS, SRTP, einem zeitbegrenzten Audiotest und wählbarer Anbindung an Assist oder TRC. Die iOS-App und der Dienst von Linphone übernehmen die Zustellung unterwegs. Die lokale Telefonie wurde in Containern geprüft. Die reale Registrierung, iPhone-Zustellung und HAOS-Installation stehen noch aus.

## Installation über das Repository

1. In Home Assistant unter **Einstellungen → Apps (Add-ons) → App-Store → ⋮ → Repositories** diese Adresse hinzufügen.

   `https://github.com/firebreakHD/TAU-PhoneApp`

2. Den Store neu laden, **TAU Phone** öffnen, **Installieren** anklicken. Der erste Build lädt Debian-Pakete und kann einige Minuten dauern.
3. **Beim Booten starten** und **Watchdog** einschalten. **Starten → Weboberfläche öffnen**.
4. [Einrichtung, Testanruf und Hilfe](tau_phone/DOCS.md) folgen. Keine Ports am Router freigeben. Die zusätzliche Integration wird nur für Automationen benötigt.

Für die lokale Installation aus dem ZIP den Ordner mit der Datei `tau_phone/config.yaml` einschließlich Dockerfile und aller App-Dateien nach `/addons/tau_phone/` kopieren. Der Zielpfad ist `/addons/tau_phone/config.yaml`. Im Store nach Updates suchen und bei **Lokale Apps** installieren. Nur einen Installationsweg verwenden.

## Betrieb und Datenschutz

- Eine Leitung, vier Minuten je Anruf, maximal ein geplanter Rückruf. Ein Neustart verwirft den Timer. Die PIN ist optional. Ohne PIN genügt die SIP-Adresse eines aktiven Kontakts. Diese Adresse kann gefälscht werden. Bei einem ausgehenden Ruf kann auch eine Mailbox die Ansage empfangen. Der Audiotest hat keinen Zugang zu privaten Daten.
- Nur vertrauenswürdigen Administratoren Zugang zur Oberfläche geben. Passwörter und Tokens liegen im geschützten App-Datenverzeichnis im Klartext, die PIN als abgeleiteter Prüfwert. Backups schützen. Die Integration benötigt einen separaten Schlüssel. Die App hat über Supervisor Zugriff auf die Home-Assistant-API. Telefonteilnehmer sind keine einzelnen HA-Benutzer. Nur eine ausdrücklich eingeschränkte Sprachpipeline verwenden. Keine Türschlösser, Alarmanlagen oder ähnlichen Funktionen freigeben.
- Temporäre Audiodaten liegen im Arbeitsspeicher unter /dev/shm und werden nach dem Gespräch entfernt. Linphone verarbeitet Verbindungsdaten. HA und TRC können Verläufe speichern. Die Wahl der STT-, TTS- und KI-Dienste bestimmt, ob weitere externe Anbieter beteiligt sind.
- Prüfe vor Echtbetrieb die [Nutzungsbedingungen](https://www.linphone.org/en/terms-of-use/) für den gewählten Einsatz. Automatisierte Kontonutzung und Push-Zuverlässigkeit wurden vom Anbieter für dieses Projekt nicht bestätigt. Kein Notrufsystem.
- [Teststand und Grenzen](docs/DEVELOPMENT_STATUS.md) · [Optionale Automation](docs/AUTOMATION.md)
