# Anrufe aus Home Assistant

Die Integration wird separat vom Add-on installiert. Sie verwendet einen eigenen Schlüssel. Das Linphone-Passwort bleibt im Add-on.

## Einrichtung

1. TAU Phone auf **0.3.0** aktualisieren. Im Add-on eine Assist-Pipeline oder TRC mit Sprachpipeline auswählen. Mindestens einen Kontakt aktivieren. Speichern und auf „Registriert“ warten.
2. Unter **Home-Assistant-Automationen** den Schlüssel erzeugen, anzeigen, vor dem Speichern kopieren und sicher aufbewahren. Anschließend speichern. Ein vorhandener gemeinsamer Schlüssel kann weiterverwendet werden.
3. [Repository als ZIP laden](https://github.com/firebreakHD/TAU-PhoneApp/archive/refs/heads/main.zip) und entpacken. Den vollständigen Ordner **aus custom_components** nach `/config/custom_components/tau_phone` kopieren. Der Zielpfad muss `/config/custom_components/tau_phone/manifest.json` enthalten. Bei einem Update den alten Integrationsordner ersetzen. Home Assistant Core neu starten.
4. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen → TAU Phone** den internen Hostnamen aus der App-Info und den gemeinsamen Schlüssel eintragen. Der Hostname enthält weder http noch Port. Bei einer lokalen Installation ist es typischerweise `local-tau-phone`, bei GitHub hat der Name einen anderen Präfix.
5. Als Administrator unter **Entwicklerwerkzeuge → Aktionen** zuerst `tau_phone.status` aufrufen. Bei aktiver Anmeldung ist `registered` wahr. Dann **TAU Phone → Anrufen** auswählen, einen aktiven Kontakt auswählen und den gewünschten Modus auswählen.

Bestehende YAML-Konfigurationen funktionieren weiter. Bei vorhandener YAML-Konfiguration Schritt 4 überspringen. Pro Installation wird nur eine Verbindung unterstützt. Zum Umstieg die bisherige Konfiguration entfernen und HA Core neu starten. Die internen Endpunkte unter Port 8098 verwenden HTTP mit Bearer-Schlüssel. Nicht am Router oder auf dem Host freigeben.

## Auswahl im Aktionseditor

Bei einem Update auch den Integrationsordner ersetzen und Home Assistant Core neu starten. Die Aktion **TAU Phone → Anrufen** zeigt gespeicherte aktive Kontakte als Dropdown. Die Integration lädt die Liste alle 30 Sekunden. Bei Änderungen den Editor danach neu laden. Anzeigenamen können für andere HA-Benutzer in den Aktionsbeschreibungen sichtbar sein. Die Aktion selbst erfordert Administratorrechte. Der ausgewählte Kontakt bleibt über eine aus dem SIP-Benutzernamen abgeleitete Kennung zugeordnet. Bei Änderung des SIP-Benutzernamens muss der Kontakt neu ausgewählt werden. Bestehende YAML-Aufrufe über eindeutige Namen bleiben gültig.

**Ansage** enthält den vorzulesenden Text. Unter **Nach der Ansage** zwischen Gespräch, Warten und Auflegen wählen. Direktes Auflegen erfordert eine Ansage.

## Beispiele für den YAML-Editor einer Aktion

Den Beispielnamen durch einen eindeutigen Anzeigenamen oder den Benutzernamen ohne Domain ersetzen. Groß- und Kleinschreibung spielen keine Rolle. Ohne Nachricht beginnt der Gesprächsmodus mit einer Begrüßung.

### Direkt anrufen und sprechen

```yaml
action: tau_phone.call
data:
  contact: Beispiel
```

### Nachricht sprechen und anschließend auflegen

```yaml
action: tau_phone.call
data:
  contact: Beispiel
  message: "Die Wäsche ist fertig."
  after: hangup
```

### Nachricht sprechen und warten, bis die Person auflegt

```yaml
action: tau_phone.call
data:
  contact: Beispiel
  message: "Das Garagentor ist noch offen."
  after: wait
```

Die Leitung bleibt ohne Spracherkennung offen. Das Gesamtlimit von vier Minuten gilt weiterhin.

### Nachricht sprechen und eine Antwort ermöglichen

```yaml
action: tau_phone.call
data:
  contact: Beispiel
  message: "Das Fenster ist offen. Möchtest du die Temperatur wissen?"
  after: conversation
```

Antworten gehen an die gewählte Pipeline oder TRC. Der Ansagetext wird vorgelesen und nicht automatisch in den Kontext der KI eingefügt. Die Aktion liefert kein Antworttranskript an die Automation zurück. Ein `conversation: false` aus älteren Automationen entspricht `after: hangup` mit Nachricht. Das neue Feld hat Vorrang.

Eine aktivierte PIN wird vor der Nachricht abgefragt. Ohne PIN kann auch eine Mailbox die Ansage empfangen. Verwende keine vertraulichen Texte. Das Ereignis `tau_phone_command` bestätigt die Annahme eines Befehls. Den tatsächlichen Zustand über `tau_phone.status` abfragen. `tau_phone.stop` beendet auch einen Timer.
