## Überblick
<!-- icon: help-about -->

Tretlager richtet Zwift unter Linux ein, startet es mit einem Klick und verbindet Trainer und
Pulsgurt.

- **Zwift unter Wine**: Der offizielle Windows-Client von Zwift läuft unter Wine, das Tretlager
  mitbringt. Tretlager lädt Zwift von Zwift, prüft die Signatur und verändert nichts daran.
- **Sensor-Bridge**: Zwift kann unter Wine kein Bluetooth. Die Bridge verbindet Trainer und
  Pulsgurt und bietet sie Zwift als Wahoo-Geräte an; ein Smartphone ist nicht nötig.
- **Oder die Companion App**: Alternativ verbindet die Zwift Companion App auf dem Smartphone die
  Sensoren und reicht sie über das lokale Netz an Zwift weiter. Der Weg lässt sich unter
  *Sensoren* wählen.
- **Kein Programm von Zwift**: Zwift unterstützt Linux nicht. Die Benutzung erfolgt auf eigene
  Gefahr.
- **XP und Drops**: Mit der Sensor-Bridge ist Zwift womöglich nicht glücklich darüber, dass eine
  Software Daten übermittelt, die sich manipulieren ließen. Einschränkungen bis hin zur Sperre des
  Kontos lassen sich nicht ausschließen. Mit der Companion App liefert Zwifts eigene App die
  Werte, der Hinweis entfällt dann. Die Warnhinweise vom ersten Start stehen unter *Über Tretlager*.

## Fahren
<!-- icon: media-playback-start -->

- **Zwift starten**: In der Übersicht oder im Startmenü unter *Zwift (Tretlager)*.
- **Vor dem Start**: Tretlager gleicht die Zwift-Umgebung mit der installierten Version ab (nach
  einem Tretlager-Update etwa an ein neues Wine) und spielt Zwift-Updates über den Zwift-Launcher ein.
- **Updates von Tretlager**: Wine und alles Übrige kommen mit Tretlager selbst, über die
  Softwareverwaltung bzw. `flatpak update`. Die zuletzt bewährte Wine-Version hebt Tretlager auf;
  läuft Zwift nach einem Update schlechter, in der Übersicht *Vorige Wine-Version nutzen* einschalten.
- **Während der Fahrt**: Tretlager wartet minimiert und räumt nach dem Beenden auf.
- **Fotos und Clips**: Zwift speichert sie in der Wine-Umgebung. Unter *Fotos und Clips nach der
  Fahrt* in der Übersicht verschiebt Tretlager die Fotos und Clips der Fahrt nach dem Beenden von
  Zwift in deine Ordner Bilder und Videos (Unterordner Zwift) oder in den Papierkorb, wenn dir die
  Fotos auf Zwift oder Strava genügen. Ältere Dateien bleiben, wo sie sind. Ton haben die Clips nur,
  wenn in Zwifts Einstellungen der Spielton eingeschaltet ist.
- **Nicht für Rennen mit der Sensor-Bridge**: Tretlager garantiert nicht, dass die Sensor-Bridge
  Leistung, Trittfrequenz und Puls korrekt an Zwift weitergibt. An Rennen und Wettbewerben mit
  Wertung daher nicht mit der Sensor-Bridge teilnehmen. Mit der Companion App laufen die Werte
  nicht über Tretlager.
- **Auf dem Notebook**: Netzteil vor dem Start anschließen und angeschlossen lassen. Ein Wechsel
  zwischen Netz und Akku kann den NVIDIA-Treiber zum Absturz bringen.

## Sensoren
<!-- icon: network-bluetooth -->

- **Zwei Wege**: Unter *Sensoren über* steht die Wahl zwischen der Sensor-Bridge von Tretlager
  (dieser Rechner verbindet sich per Bluetooth) und der Zwift Companion App (das Smartphone
  verbindet sich). Nur einen der beiden nutzen: Ein Sensor nimmt nur eine Verbindung zugleich an.
  Die folgenden Punkte gelten für die Sensor-Bridge.
- **Companion App**: Smartphone und Rechner müssen im selben lokalen Netz sein, ohne VPN; Zwift
  auf dem Rechner verbindet sich mit dem Smartphone, das Netz muss die beiden also zueinander
  durchlassen. App öffnen, mit demselben Zwift-Konto anmelden und Zwift starten; sobald die App
  meldet, dass sie verbunden ist, die Sensoren im Kopplungsbildschirm von Zwift auswählen. Bleibt die
  Liste dort leer, den Filter von *Recommended* auf *All* umschalten. Die
  Sensor-Bridge von Tretlager bleibt aus, und dieser Rechner braucht kein Bluetooth.
- **In Tretlager koppeln**: Unter *Sensoren* suchen und hinzufügen. Vorher kurz in die Pedale
  treten; ein Pulsgurt sendet nur mit Hautkontakt.
- **In Zwift koppeln**: Einmalig unter *Gekoppelte Geräte* „Wahoo KICKR …“ für Leistung,
  Trittfrequenz und Widerstand wählen, „Wahoo HRM …“ für den Puls. Die Warnsymbole für Bluetooth
  und ANT+ sind normal.
- **Pausieren**: Sensoren, die gerade nicht genutzt werden, pausieren statt entfernen. Tretlager
  sucht dann nicht mehr danach, die Kopplung bleibt erhalten.
- **Bluetooth-Adapter**: Ein USB-Stick mit Verlängerung neben dem Trainer hilft bei Funklöchern
  und bei Chips, die einen Sensor nicht vertragen.

## Pulsgurte
<!-- icon: network-bluetooth -->

- **Lange Verbindungsintervalle**: Wahoo TICKR und Garmin HRM-Pro Plus stellen ihre
  Bluetooth-Verbindung selbst auf ein langes Intervall um, der TICKR auf etwa 1 Sekunde, der HRM-Pro
  Plus auf etwa 2 Sekunden. Der Puls kommt trotzdem rechtzeitig an, aber Linux merkt sich das
  Intervall und beginnt die nächste Verbindung damit. Das Wiederverbinden dauert deshalb bis zu zwei
  Minuten (*Gefunden, Sensor wird ausgelesen …*), und etwa eine halbe Minute lang kommt der Puls nur
  alle paar Sekunden, bis der Gurt das Intervall wieder verkürzt.
- **Garmin HRM-Pro Plus**: Er beendet die Bluetooth-Verbindung alle 7 bis 15 Minuten von sich
  aus, auch direkt neben dem Rechner, und schweigt danach zwei bis fünf Minuten. Tretlager
  verbindet ihn selbstständig neu, in dieser Zeit fehlt aber der Puls. Für Zwift ist der Wahoo
  TICKR die bessere Wahl.
- **Nicht in den Systemeinstellungen koppeln**: Tretlager verbindet sich ohne Kopplung mit den
  Gurten. Ein Gurt, der verbunden ist, ohne dass jemand den Puls abruft, etwa beim Koppeln in den
  Bluetooth-Einstellungen, verlangt sofort das langsame Intervall, und gekoppelt behält Linux es
  sogar über einen Neustart hinaus. Versehentlich gekoppelte Gurte in den Bluetooth-Einstellungen
  entfernen.

## Virtuelles Schalten
<!-- icon: configure-shortcuts -->

- **So funktioniert es**: Die Kette bleibt auf einem Gang. Die Zusatztaster einer kabellosen
  Shimano Di2 (12-fach) schalten virtuelle Gänge, und die Sensor-Brücke ändert die Steigung, die
  Zwift an die Rolle schickt, sodass sie so stark bremst wie die Straße in diesem Gang. Zwift
  weiß davon nichts: Tempo und Leistung im Spiel bleiben, was die Rolle misst.
- **Di2 einrichten**: Lege in Shimanos App E-TUBE die Taster oben an den Griffen auf D-Fly-Kanäle
  (links Kanal 1, rechts Kanal 2) und trenne E-TUBE danach. Suche die Di2 auf der Seite
  *Schalten* und füge sie hinzu; vorher einen Taster drücken, damit das Schaltwerk aufwacht.
- **Echter Gang**: Trage Kettenblatt und Ritzel ein, auf denen die Kette bleibt. Der virtuelle
  Gang mit derselben Übersetzung bekommt Zwifts Steigung unverändert; schwerere Gänge bremsen
  stärker, auch in der Ebene.
- **Workouts**: Im ERG-Modus gibt Zwift die Leistung selbst vor. Das Schalten ruht, bis Zwift die
  Rolle wieder nach der Strecke steuert.
- **Schaltimpuls**: Manche Trainer, darunter der KICKR, fahren eine neue Steigung über etwa zwei
  Sekunden an. Mit *Schaltimpuls* übertreibt Tretlager jeden Schaltvorgang eine Sekunde lang, so
  kommt der neue Widerstand schneller an.
- **Schaltgeräusch**: Bei jedem Schaltvorgang spielt Tretlager ein kurzes Schaltwerk-Geräusch über
  das aktive Audiogerät: Schwerer klingt anders als leichter, ein langer Druck spielt drei
  Schaltvorgänge. Ausschalten und Lautstärke auf der Seite *Schalten*.
- **Ganganzeige**: Zwift zeigt den virtuellen Gang nicht. Unter Plasma blendet Tretlager ihn
  während der Fahrt über dem Zwift-Fenster ein, links unter Zwifts Leistungsanzeige. Andere
  Positionen: Seite *Schalten*, *Anzeige*.

## Sprachchat
<!-- icon: audio-input-microphone -->

- **So geht es**: Auslöser drücken, einen Satz sprechen, kurz Pause. Tretlager erkennt ihn auf
  diesem Rechner (whisper.cpp), zeigt ihn drei Sekunden über Zwift und schickt ihn dann an die
  Fahrer in der Nähe. Erneut drücken oder „Stopp“ sagen bricht ab.
- **Auslöser**: ein Tastenkürzel (Standard Meta+Leertaste, auch wenn Zwift im Vordergrund ist),
  eine Shimano-Di2-Taste, auf der Seite *Schalten* auf *Sprachnachricht* gestellt, die
  Wristpilot-Aktion *Chatnachricht diktieren* oder ein Kommandowort wie „Tretlager“ (anfangs aus).
- **Voraussetzungen**: die Companion-Verbindung auf der Seite *Uhr-Fernbedienung* (eine Uhr braucht
  es dafür nicht) und das Sprachmodell, einmalig auf der Seite *Sprachchat* geladen (148 MB, das
  genauere 488 MB).
- **Datenschutz**: Keine Aufnahme verlässt den Rechner. Mit Kommandowort bleibt das Mikrofon
  während der Fahrt offen; bis zum Wort wird nur dieses eine Wort erkannt, gespeichert wird nichts.
- **Mikrofon**: Ein Headset funktioniert deutlich besser als ein eingebautes Mikrofon neben dem
  Lüfter.

## Anmeldung
<!-- icon: user-identity -->

Der Zwift Launcher kann sich unter Linux derzeit nicht anmelden. Tretlager öffnet die
Anmeldeseite von Zwift deshalb in einem eigenen Fenster. **Zwift erlaubt das nicht
(Nutzungsbedingungen, Abschnitt 5); die Nutzung erfolgt auf eigenes Risiko.**

- **Passwort**: Nur auf der Seite von Zwift eingeben. Tretlager liest und speichert es nicht.
- **Eigener Browser**: Für Passwortmanager oder die Anmeldung über Google oder Apple. Der Browser
  zeigt danach „Bad Request“; die Adresse kopieren, Tretlager übernimmt sie.
- **Sitzung**: Liegt im Schlüsselbund und erneuert sich selbst. Nach einer Woche ohne Fahrt ist
  eine neue Anmeldung nötig.
- **Abmelden**: Übersicht → *Neu anmelden …* → *Abmelden*. Das beendet die Sitzung auch bei Zwift.

## Datenschutz und Speicherorte
<!-- icon: security-high -->

- **Keine Nutzungsdaten**: Tretlager verbindet sich nur mit Zwift, GitHub (winetricks) und Microsoft
  (Komponenten über winetricks), dazu beim Laden der Sprachchat-Modelle mit Hugging Face und
  alphacephei.com. Zwift selbst sendet Absturzberichte an Sentry.
- **Alles an einem Ort**: `~/.var/app/de.linuxundich.Tretlager/` – Zwift-Umgebung und Sicherungen
  unter `data/tretlager`, Einstellungen der Bridge unter `config/tretlager`, Zwischenspeicher unter
  `cache/tretlager`.
- **Entfernen**: Mit Tretlager verschwindet das Programm; die Zwift-Umgebung (etwa 9 GB) bleibt, bis
  der Ordner gelöscht wird (`flatpak uninstall --delete-data de.linuxundich.Tretlager`).

## Einrichtung
<!-- icon: configure -->

- **1. Prüfen**: Grafik, Bluetooth, Geräte-Ankündigung, Speicher und Internet. Am System ändert
  sich nichts, ein Passwort ist nicht nötig.
- **2. Zwift**: Download und Installation, etwa zehn Minuten. Abbrechen geht jederzeit, beim
  nächsten Start geht es an derselben Stelle weiter.
- **3.–5. Anmeldung, Sensoren, Fertig**: Siehe die Abschnitte oben.
- **Zwift auf der NVIDIA-Karte**: Auf Notebooks mit zwei Grafikchips legt Tretlager
  Zwift selbst auf die NVIDIA (PRIME-Offload). Ist sie abgeschaltet (envycontrol „integrated“),
  vorher `sudo envycontrol -s hybrid`, neu starten und `flatpak update` ausführen (lädt den
  passenden NVIDIA-Teil fürs Flatpak). Tretlager richtet die Grafik beim nächsten Start neu ein.

## Wenn etwas nicht klappt
<!-- icon: help-hint; wide -->

- [emblem-important] **Puls viel zu hoch**: Elektroden anfeuchten, Gurt enger stellen und nur
  einen Gurt tragen. Hilft das nicht, die Batterie des Gurts wechseln: Eine schwache Batterie
  liefert oft sprunghafte oder zu hohe Werte.
- [view-refresh] **Sensor bleibt bei „Sucht das Gerät …“**: Kurz in die Pedale treten oder den
  Gurt kurz abklipsen; die Bridge sucht alle zehn Sekunden. Bluetooth-Kopfhörer am selben Adapter
  verdrängen die Sensoren, solange Ton läuft: trennen oder über einen zweiten Adapter verbinden;
  Tretlager weist darauf hin.
- [data-warning] **Sensor wird gefunden, verbindet sich aber nie**: Er verträgt den
  Bluetooth-Chip nicht; bekannte Fälle meldet Tretlager am Sensor. Abhilfe: USB-Bluetooth-Stick.
- [network-bluetooth] **Sensor kommt nach einer Pause nicht zurück**: Bis zu drei Minuten
  abwarten (siehe *Pulsgurte*). Zeigt der Sensor dann *Bluetooth-Stick ab- und wieder anstecken
  oder den Rechner neu starten*, hält Linux für ihn eine langsame Verbindungseinstellung fest, die
  nur das löscht; Bluetooth aus- und einschalten hilft nicht. Kommt gar keine Verbindung zustande,
  hängt der Bluetooth-Chip: Tretlager schaltet Bluetooth dann einmal selbst aus und wieder ein,
  außer wenn Kopfhörer oder andere Geräte verbunden sind.
- [system-suspend-inhibited] **Bildschirm wird während der Fahrt dunkel oder sperrt**: Im
  Hauptfenster *Bildschirm während der Fahrt anlassen* einschalten. Das gilt nur, solange Zwift läuft.
- [video-display] **Mausklicks kommen in Zwift nicht an (zwei oder mehr Bildschirme)**: In der
  Übersicht *Zwift-Fenster* auf *Automatisch* lassen. Dann läuft Zwift in einem eigenen Wine-Desktop,
  der den ganzen Bildschirm füllt, und Klicks kommen auf jedem Bildschirm an. Alt+Tab wechselt wie
  gewohnt zu anderen Programmen.
- [network-bluetooth] **Die Uhr zeigt keine Verbindung zu Zwift**: Zwift muss laufen. Nach einem
  Neustart von Tretlager findet die Uhr es von selbst wieder; klappt das nicht, im Menü der Uhr-App
  *Neu verbinden* wählen.
- [network-wireless-disconnected] **Verbindung bricht oft ab**: Rechner näher an den Trainer
  stellen oder einen USB-Bluetooth-Stick mit Verlängerung neben den Trainer legen.
- [network-bluetooth] **Zwift findet die Sensoren nicht**: Unter *Sensoren* prüfen, ob die Bridge
  läuft und die Sensoren verbunden sind; ohne laufendes Avahi (`avahi-daemon`) findet Zwift sie nicht.
  Mit der Companion App: Smartphone und Rechner im selben Netz, kein VPN, App geöffnet, mit
  demselben Konto angemeldet und mit Bluetooth-Berechtigung (Android: *Geräte in der Nähe*); dann die App neu starten, während Zwift läuft.
- [battery-low] **Zwift hängt nach dem Ab- oder Anstecken des Netzteils**: Mit Alt+F4 beenden und
  mit Netzteil neu starten; hilft das nicht, den Rechner neu starten.
- [video-display] **Bild unscharf unter Plasma**: *Systemeinstellungen* → *Anzeige* →
  *Legacy-Anwendungen (X11)* → *Skalierung selbst anwenden*.
- [update-none] **Zwift startet nach einem Update nicht**: Seitenleiste → *Einrichtung prüfen*.
  Die Sicherung vor dem Update bleibt erhalten.
- [view-fullscreen] **Zwifts Bild ragt über den Bildschirmrand**: Zweimal auf Zwifts Titelleiste
  doppelklicken (verkleinern, maximieren). Tretlager merkt sich den Monitor, auf dem Zwift lief,
  und öffnet es beim nächsten Mal dort.
- [debug-run] **Problem melden**: *Über Tretlager* → *Fehlerberichte*: *Ausführliches Protokoll*
  einschalten, das Problem nachstellen, dann *Fehlerbericht speichern…* und die ZIP-Datei an den
  Entwickler schicken. Sie enthält Systeminformationen und die Protokolle von Tretlager,
  Sensor-Bridge, Wine und Zwift (Zwifts Protokoll nennt auch die Namen von Fahrern in der Nähe);
  Anmeldedaten, Passwörter und Mailadressen werden entfernt. Alternativ über *Mit ausführlichem
  Protokoll starten* im Anwendungsmenü (Rechtsklick auf Tretlager) oder
  `flatpak run de.linuxundich.Tretlager --debug`.
