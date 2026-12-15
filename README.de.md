# KurrentScholar

[English](README.md)

KurrentScholar ist eine lokal arbeitende Desktop-Anwendung für Windows und macOS zur Transkription
historischer deutscher Kurrentschrift. Manuskripte, Metadaten und Korrekturen bleiben auf dem eigenen
Rechner.

> **Für die Installationspakete sind weder Python noch Programmierkenntnisse, API-Schlüssel,
> Benutzerkonto oder kostenpflichtiges KI-Abonnement erforderlich.**

## Herunterladen

- [Windows 10/11 (x64)](https://github.com/98JoHu/KurrentScholar/releases/latest/download/KurrentScholar-Setup-Windows-x64.exe):
  Die Datei ist derzeit nicht codesigniert; bitte prüfen, dass die Adresse mit
  `https://github.com/98JoHu/KurrentScholar/` beginnt, und die veröffentlichte SHA-256-Prüfsumme vergleichen.
- macOS 12 oder neuer, signiert und von Apple notarisiert:
  [Apple Silicon (M1 oder neuer)](https://github.com/98JoHu/KurrentScholar/releases/latest/download/KurrentScholar-macOS-Apple-Silicon.dmg)
  oder [Intel-Mac](https://github.com/98JoHu/KurrentScholar/releases/latest/download/KurrentScholar-macOS-Intel.dmg).

Beim ersten Start wird das etwa 1,34 GB große Erkennungsmodell nach ausdrücklicher Bestätigung
heruntergeladen. Danach funktioniert die Transkription offline; Dokumente werden nicht hochgeladen.

## Arbeitsablauf

1. KurrentScholar installieren, starten und den einmaligen Modelldownload bestätigen.
2. PDF-, PNG-, JPEG- oder TIFF-Datei öffnen und ein lokales `.ksproj`-Projekt anlegen.
3. Aktuelle Seite, einen Seitenbereich wie `3-8,12` oder das ganze Dokument transkribieren. Die Seiten
   werden zuerst in Zeilen zerlegt; das Modell liest jeweils eine Zeile.
4. Ergebnisse schon während der Verarbeitung prüfen: Beim Überfahren einer Zeile wird ihr Bereich im
   Original markiert. Text korrigieren und eine Zeile erst nach dem Vergleich mit der Vorlage als geprüft
   markieren.
5. Einzelne Wörter als Person, Ort, Organisation, Datum, unklar oder mit eigenen Namen auszeichnen,
   Textstellen farbig hervorheben und die Lesereihenfolge einer Seite per Ziehen oder **Alt+↑/↓** ändern.
6. Das automatisch gespeicherte Projekt als Text, Word, CSV, Excel, JSON mit Herkunftsangaben oder als
   PAGE XML mit Seitenbildern exportieren. PAGE XML lässt sich in Transkribus, eScriptorium, kraken
   oder OCR-D weiterverwenden.

Die Erkennung ist eine Hilfe, keine Beglaubigung. Schwierige Hände, verblasste Scans, Randnotizen,
Tabellen und gestrichener Text können Zeilenerkennung wie Lesung scheitern lassen; auch hohe
Modellkonfidenz garantiert keine richtige Lesung. Neue Projekte zerlegen die Seiten mit dem neuronalen
Grundlinien-Detektor von [kraken](https://kraken.re) (Apache-2.0); auf Intel-Macs, für die kraken nicht
verfügbar ist, mit dem eingebauten OpenCV-Detektor. Bestehende Projekte behalten ihren Detektor.
**Re-segment** erkennt alle Zeilen neu und legt zuerst eine Sicherung des Projekts an. Details stehen im
[Benutzerhandbuch](docs/USER_GUIDE.md), in den [Hinweisen zum Datenschutz](docs/PRIVACY.md) und in der
[Fehlerbehebung](docs/TROUBLESHOOTING.md) (jeweils auf Englisch).

## Erkennungsmodelle und ihre Urheber

KurrentScholar hat die Erkennungsmodelle weder entwickelt noch trainiert. Es nutzt die offenen
TrOCR-Modelle der [Digital Humanities der Universität Bern](https://www.dh.unibe.ch/) (MIT-Lizenz):

- [`dh-unibe/trocr-kurrent`](https://huggingface.co/dh-unibe/trocr-kurrent) (Standard, 19. Jahrhundert),
  entwickelt von Jonas Widmer und Tobias Hodel; DOI [10.57967/hf/0442](https://doi.org/10.57967/hf/0442)
- [`dh-unibe/trocr-kurrent-XVI-XVII`](https://huggingface.co/dh-unibe/trocr-kurrent-XVI-XVII)
  (16.–18. Jahrhundert), entwickelt von Jonas Widmer, Anna Funk, Christa Schneider und Tobias Hodel;
  DOI [10.57967/hf/0441](https://doi.org/10.57967/hf/0441)
- [`dh-unibe/trocr-german-kurrent-xvi-xix-from-kurrent-v2`](https://huggingface.co/dh-unibe/trocr-german-kurrent-xvi-xix-from-kurrent-v2)
  (16.–19. Jahrhundert, experimentell), Digital Humanities, Universität Bern

Bitte das im Projekt verwendete Modell zusätzlich zu KurrentScholar zitieren; Exporte nennen Modell,
Urheber und Zitierangabe. Die Zitierangabe für KurrentScholar selbst steht in [CITATION.cff](CITATION.cff); jede Version ist auf
Zenodo archiviert (DOI [10.5281/zenodo.25238927](https://doi.org/10.5281/zenodo.25238927), führt immer zur neuesten Version).

## Kontakt

Fehler und Funktionswünsche bitte über [GitHub Issues](https://github.com/98JoHu/KurrentScholar/issues)
oder per E-Mail an [Jonas Hummel](mailto:jonas.hummel@kit.edu) am Karlsruher Institut für Technologie
(KIT) melden. Vertrauliche Manuskripte bitte nie an ein öffentliches Issue anhängen.
