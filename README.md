# Soirée Einladungen

Elegante Einladungs-App für Silvester und andere Feste: Event anlegen, Link teilen, Gäste melden sich Schritt für Schritt an und tragen sich in die gemeinsame Mitbringliste ein. Ein Dashboard steuert Texte, Fragen und Einstellungen.

- **App:** `index.html` (eine Datei, keine Build-Schritte)
- **Daten:** Firebase Firestore, Projekt `soiree-einladungen`, Gäste werden anonym angemeldet
- **Sicherheitsregeln:** `firestore.rules`

Ein Event öffnest du über `…/#CODE`, das Dashboard über `…/#CODE-admin`. `?e=CODE` funktioniert ebenfalls.

## WhatsApp-Vorschau

Messenger lesen kein JavaScript. Deshalb baut `tools/build.py` alle 5 Minuten (GitHub Action `pages.yml`) für jedes Event eine Seite `e/CODE/` mit eigenem Titel, Beschreibung und Vorschaubild und veröffentlicht sie auf dem Branch `gh-pages`. Diese Seite leitet sofort zur App weiter. Bis sie erstellt ist, übernimmt `404.html` die Weiterleitung.
