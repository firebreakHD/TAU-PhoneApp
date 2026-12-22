# Version 0.4.0 · Teststand

Das Add-on ist ein Entwicklungsstand für die Abnahme mit zwei Konten. Der Dienst und das iPhone wurden in dieser Umgebung nicht angemeldet.

## Geprüft

- Regressionstest mit Auflegen durch die Gegenseite beim Zuhören und erneutem Ruf auf derselben Leitung. Pipeline nach Speichern mit und ohne PIN in Chromium neu geladen. Gespeicherte Datei in neuer Stationsinstanz geprüft.

- Docker-Build auf Linux amd64 aus Debian trixie-slim mit liblinphone12 5.3.105-5. Der gestartete Dienst beantwortete den Healthcheck mit 200. Der direkte Zugriff auf den Ingress-Port außerhalb des Supervisor-Proxys wurde mit 403 abgewiesen.
- Zwei lokale Linphone-Instanzen über Loopback mit SRTP, unterschiedlichen Testtönen und Messung der Gegenrichtung. Das Testprogramm verwendet lokale UDP-Signalisierung. Der normale Dienst öffnet für SIP ausschließlich TLS und prüft das Zertifikat.
- Eingehender Anruf mit Ansage, Audioerfassung und gemessenem 660-Hz-Echo. Ausgehender Ruf mit lokal umgeleitetem Ziel, echten DTMF-Ziffern und simulierter Sprachausgabe nach Freigabe. Die Tests ersetzen weder NAT noch die Registrierung bei Linphone. Die Bibliothek meldete u. a. fehlende Soundkarten und eine fehlende Wartemusik-Datei. Der Audiotest verwendet den Dateimodus.
- Acht automatisierte Prüfungen zu Konfiguration, Kontakten, Timer, HA-WebSocket und TRC-HTTP/SSE mit lokalen Testservern. Mobiler Chromium-Test der deutschen Oberfläche mit simulierten Antworten.
- Schnittstellenabgleich TRC-AI dev 6369109cba255298616cd004f17cb31fc8f9a935 und TAU-Remote main 37aa0bfb5c76512e4ac20b9bf3a47ef78d7885d0. Eigenständige Implementierung. TRC verwendet pro Gespräch eine eigene Chat-ID. Eine automatische Zuordnung zu individuellen HA-Benutzerrechten ist nicht implementiert.

## Noch ausstehend

1. HAOS-Installation, Ingress und Supervisor-Zugriff auf der Zielhardware. Erster echter Test gemäß DOCS.md mit Linphone-Registrierung, eingehendem Echo und einmaligem Rückruf auf das gesperrte iPhone im Mobilfunknetz. Reale TLS-, SRTP-, NAT-, Push- und DTMF-Kompatibilität sind offen.
2. HA-Pipelines, TRC und die Integration unter realer Last prüfen. Die Spracherkennung empfängt Audioblöcke. Bei fehlender Streaming-Unterstützung wartet die Wiedergabe auf die fertige Antwort. Separate Fehlerereignisse und differenzierte Kontaktrechte sind offen.
3. Text- und Sprachnachrichten sind noch nicht implementiert. Zuerst müssen authentifizierte Absender, kompatible Linphone-Chatmodi, Schlüsselverwaltung und der sichere Empfang von Anhängen mit iOS geprüft werden. Keine automatische Antwort auf unbestätigte SIP-Nachrichten.
4. Vor einem produktiven Rollout die Bedingungen des Vermittlungsdienstes und die Distributionspflichten prüfen. Es wird Quellcode bereitgestellt. Debian installiert liblinphone, eSpeak NG und FFmpeg beim lokalen Build. Die jeweiligen Lizenzangaben liegen im Container unter /usr/share/doc.

## Tests wiederholen

Im Repository unter Linux mit Docker ausführen.

```sh
docker build -t tau-phone tau_phone
for test in check loop echo outgoing hangup live stream; do
  docker run --rm -v "$PWD/tests:/tests:ro" -e PYTHONPATH=/app tau-phone python3 "/tests/$test.py" || exit 1
done
# Mit Playwright und Chromium unter /usr/bin/chromium
python3 tests/ui.py
```

## Aktionen in 0.2.0

- HA Core 2026.2.3 in einer Python-3.13-Testumgebung mit lokalem HTTP-Testserver. Der Test ruft den Einrichtungsschritt auf, registriert die Aktionen, sendet alle drei Modi, fragt den Status ab, legt auf und entlädt die Integration. Ausführen mit `PYTHONPATH=. python3 tests/ha.py` in einer Umgebung mit Home Assistant Core.
- Separat wurde die tatsächliche HTTP-Schnittstelle mit simulierter Wahlfunktion geprüft. Unberechtigte Aufrufe, unbekannte, doppelte und deaktivierte Kontakte werden abgewiesen.
- Lokale SRTP-Anrufe mit simuliertem TTS für alle drei Modi. Beim Warten erfolgt kein Aufruf der Spracherkennung. Der Auflege-Test erreicht bei Assist und TRC ohne PIN den Status „Hört zu“. Echte Antworten über das Mobilfunknetz und den installierten HAOS-Server bleiben zu prüfen.

## Auswahl in 0.3.0

Mobiles Chromium mit simulierten API-Antworten prüft die Auswahl des zweiten aktiven Kontakts, alle drei Modi und das Pflichtfeld bei direktem Auflegen. HA Core 2026.2.3 prüft das dynamische Aktionsschema, die Auswahlkennung und die Aktualisierung über einen lokalen HTTP-Testserver. Die tatsächliche Anzeige im HA-Frontend der Zielinstallation ist offen.

## Sprachunterbrechung 0.4.0

- Lokaler SRTP-Test mit zwei liblinphone-Instanzen, synthetischer Sprache und simulierter KI. Während der langen Ausgabe wurde erneut Sprache eingespeist. Der Status wechselte etwa 0,27 bis 0,29 Sekunden nach dem Einspeisen wieder auf „Hört zu“. Diese Messung enthält weder Mobilfunk noch das iPhone. Der Test prüft Audiopegel, Dauer, Abbruch einer laufenden Anfrage und erneute Aufnahme. Er prüft keine semantische Korrektur.
- WebSocket-Test mit vorzeitigem stt-end während laufender Aufnahme. Separater Streaming-Test mit lokalem HTTP-Server, der auf den ersten Wiedergabeaufruf wartet, bevor er den Rest sendet. Der dekodierte PCM-Datenstrom wurde vollständig abgeglichen. Die reale HA-TTS-Engine, akustisches Echo, Aussetzer an Segmentgrenzen und die Latenz am Endgerät sind offen.
- Lokale Erkennung über webrtcvad-wheels 2.0.14.post1 (CPython 3.13, Linux amd64). Der Docker-Build lädt das Wheel mit Prüfsumme. Es gibt keinen zusätzlichen Sprachdienst. Die bisherige Integration bleibt kompatibel.
