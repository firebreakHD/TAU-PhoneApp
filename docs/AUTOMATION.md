# Optionale HA-Aktionen

Nur für Automationen. Die Weboberfläche und die Anrufannahme funktionieren unabhängig davon.

1. Ordner `custom_components/tau_phone` aus diesem Repository nach `/config/custom_components/tau_phone` kopieren.
2. Mit einem Passwortmanager einen eigenen zufälligen 64-stelligen Hex-Schlüssel erstellen. Unter **Home-Assistant-Automationen** im Add-on eintragen und speichern. In `secrets.yaml` denselben Wert unter `tau_phone_key` ablegen.
3. Den tatsächlichen internen Hostnamen aus den App-Informationen übernehmen. Bei lokaler Installation lautet er typischerweise `local-tau-phone`. Über GitHub kommt ein anderer Präfix hinzu. In `configuration.yaml` eintragen.

```yaml
tau_phone:
  host: local-tau-phone
  key: !secret tau_phone_key
```

4. Konfiguration prüfen und HA neu starten. Assist oder TRC mit PIN aktivieren. Unter Entwicklerwerkzeuge → Aktionen erst `tau_phone.status` prüfen. Zum Anrufen den Benutzernamen des freigegebenen Kontakts ohne Domain angeben.

```yaml
action: tau_phone.call
data:
  contact: beispiel
  message: "Die Wäsche ist fertig."
  conversation: true
```

Die Nachricht wird nach erfolgreicher PIN-Eingabe gesprochen. Mit `conversation: false` endet der Anruf danach. `tau_phone.stop` beendet auch einen Timer. Die internen HTTP-Endpunkte auf Port 8098 verwenden einen Bearer-Schlüssel und werden nicht auf dem Host veröffentlicht. Das Ereignis `tau_phone_command` bestätigt nur die Annahme eines Befehls. Den tatsächlichen Zustand über `tau_phone.status` abfragen.
