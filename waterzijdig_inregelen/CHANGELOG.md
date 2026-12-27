# Changelog

## 0.3.3
- Warmteverlies uit PDF: ruimtes in tabellen met **smalle kolommen** worden nu herkend. pdf.js
  voegt daar naam en waarden samen ("1.01 Slaapkamer 2 18 11,2"); de app haalt de naam
  ("Slaapkamer 2"), de ontwerptemperatuur en het warmteverlies er weer uit. Een voorloopcode
  als "0.01" valt weg, een ruimtenummer blijft bij de naam, en een getal achter de naam telt
  alleen als temperatuur als het een gangbare ontwerptemperatuur is (14–26 °C).

## 0.3.2
- Dependencies bijgewerkt: FastAPI 0.168.5, uvicorn 0.58.0, python-multipart 0.0.37 en het
  Home Assistant base-image 3.13-alpine3.24-2026.11.1.
- PDF-ondersteuning naar **pdf.js 6.5.438** (was 3.11.174). Deze versie voert geen code uit
  fonts meer uit (CVE-2024-4367 is daarmee weg, niet alleen afgeschermd). Plattegronden met
  JPEG2000- of JBIG2-afbeeldingen werken via de JavaScript-decoders, zodat de
  beveiligingsregels (CSP) niet ruimer hoeven voor WebAssembly.
- Minder resources zolang de app draait (gemeten: ~⅓ minder CPU per verzoek tijdens een
  meetronde, en het log groeit niet meer mee met elk verzoek):
  - de stooklijn wordt ~3× sneller berekend (zelfde uitkomsten) en niet opnieuw als alleen
    metingen of posities veranderen;
  - de KNMI-dagtemperaturen blijven op de server: antwoorden zijn tientallen kB kleiner;
  - projecten worden compact opgeslagen (minder schrijfwerk, spaart SD-kaarten);
  - de ingebouwde OpenTelemetry-instrumentatie van FastAPI staat uit, en geen
    omgevingsvariabele kan die meer aanzetten;
  - toegangsregels per verzoek komen alleen nog in het log bij log-niveau *debug*;
  - app.js en style.css blijven in de browser bewaard tot de volgende update, dus minder
    verzoeken via de ingress-proxy;
  - de KNMI-netwerkcode wordt pas geladen als je temperaturen ophaalt;
  - het aantal gelijktijdige verbindingen is begrensd;
  - bytecode wordt bij het bouwen gecompileerd, en pip/setuptools staan niet meer in het
    image.

## 0.3.1
- Stooklijn: de rechte stooklijn staat er altijd in drie notaties, zodat hij op elke ketel of
  thermostaat direct in te stellen is:
  - **A · twee punten**: eindpunt, voetpunt bij de stookgrens, voetpunt bij +20 °C buiten,
    maximale aanvoer en stookgrens;
  - **B · helling en parallelverschuiving** ten opzichte van de ingestelde kamertemperatuur,
    met de formule erbij;
  - **C · aanvoer per buitentemperatuur** (−10 t/m +20 °C) voor regelaars die meerdere
    punten vragen.

## 0.3.0
- Nieuw tabblad **Warmteverlies**: ruimtes uit de warmteverliesberekening met
  ontwerptemperatuur en warmteverlies. Upload de berekening als CSV, Excel (.xlsx) of PDF
  (tekst-PDF); de app herkent de ruimtes, koppelt ze op naam aan de ruimtes van de
  elementen en laat je alles controleren voordat het wordt opgeslagen.
- Per element een **ontwerpretour** en **ontwerpdebiet**: de retourtemperatuur waarbij het
  element bij de ontwerp-aanvoer precies zijn deel van het warmteverlies afgeeft bij de
  ontwerptemperatuur van zijn eigen ruimte. Meerdere elementen in één ruimte delen het
  warmteverlies naar vermogen.
- Inregelen **op ontwerpdebiet**: als de berekening voor alle gemeten elementen compleet is,
  is het advies ontwerpdebiet / huidig debiet. De doelretour in de meetronde schuift mee met
  de gemeten aanvoer- en ruimtetemperatuur.
- Nieuwe projectinstellingen *ontwerp-aanvoer radiatoren* en *vloerverwarming* (leeg = de
  cv-temperatuur).
- Een niet gemeten ruimtetemperatuur valt terug op de ontwerptemperatuur van de ruimte.
- Meetronde met kolom **Doelretour**; CSV-export met ontwerptemperatuur, aandeel
  warmteverlies, ontwerpretour en ontwerpdebiet.
- **Excel-sjabloon** voor de warmteverliesberekening met de ruimtes van het project; ingevuld
  weer te uploaden.
- Nieuw tabblad **Stooklijn**:
  - gasverbruik plakken uit Excel (meterstanden, verbruik per maand of van–tot-perioden);
  - graaddagen automatisch ophalen bij het KNMI (21 stations) of zelf invullen;
  - fit van verbruik tegen graaddagen: gas voor warm water en koken, gas per graaddag,
    warmteverliescoëfficiënt H en de warmtebehoefte bij de ontwerp-buitentemperatuur,
    vergeleken met de warmteverliesberekening;
  - benodigde aanvoertemperatuur per buitentemperatuur voor radiatoren en
    vloerverwarming, met de rechte stooklijn (eindpunt, voetpunt, helling) die nergens te
    laag is en de ruimtes die de stooklijn bepalen;
  - met één klik het ontwerppunt overnemen als ontwerp-aanvoer, met het warmteverlies
    geschaald naar het werkelijke gasverbruik.

## 0.2.1
- Meetronde: aanvoer en retour **bij de warmtebron** in te vullen; bij een cv-ketel volgt
  een waarschuwing als het ΔT daar boven de 20 K komt (kans op storing). Staat ook in het
  overzicht en de CSV-export.
- Hint om het doel-ΔT op 15 K te zetten als de radiatoren gemiddeld minder dan ~60 °C
  aanvoer krijgen terwijl het doel-ΔT 18 K of meer is.

## 0.2.0
- Leidingverloop intekenen op de plattegronden (aftakkingen snappen op bestaande leidingen).
- Nieuw tabblad **Schema**: hydraulisch schema op basis van plattegronden en leidingverloop,
  met verdiepingen, aftakkingen, vloerverwarmingsverdeler en het advies per element.
- Componenten toe te voegen aan het schema: secundaire pomp, boilervat, buffervat,
  thermostaat en mengklep. Schema te downloaden als SVG.

## 0.1.3
- Nieuwe projectinstelling **cv-temperatuur** (aanvoer van cv-ketel of warmtepomp, optioneel
  apart voor vloerverwarming). Metingen hebben dan alleen de retour nodig: ΔT =
  cv-temperatuur − retour. De beoogde retour (cv-temperatuur − doel-ΔT) staat in de
  instellingen en in het overzicht. Een bij het element gemeten aanvoer gaat voor.
- Een leeggemaakte projectinstelling valt terug op de standaardwaarde.

## 0.1.2
- Beveiliging: alleen bereikbaar via de ingress-proxy van Home Assistant (andere containers
  worden geweigerd; X-Forwarded-For wordt niet meer vertrouwd).
- Beveiliging: pdf.js meegeleverd in plaats van via cdnjs geladen, en PDF's verwerkt met
  `isEvalSupported: false` (CVE-2024-4367). PDF-upload werkt daardoor ook zonder internet.
- Beveiliging: Content-Security-Policy en andere beveiligingsheaders, geen `/docs` en
  `/openapi.json` meer, strengere invoercontrole (ventieltypes, tijdstempels,
  plattegrondnamen), te grote uploads geweigerd vóór het inlezen.
- CSV-export: bescherming tegen formule-injectie in Excel; bestandsnamen met niet-ASCII-tekens
  geven geen fout meer.
- Sneller herberekenen en tekenen bij veel elementen (opzoeken per id in plaats van zoeken in
  de hele lijst).

## 0.1.1
- Verhuisd naar een eigen repository:
  https://github.com/Emacee/Waterzijdig-inregelen-Home-Assistant-app-
  (voorheen onderdeel van Emacee/ha-app). Geen functionele wijzigingen.

## 0.1.0
- Eerste versie: projecten, plattegronden (PNG/JPG/WebP, PDF via pdf.js in de browser),
  radiatoren/vloerverwarming/convectoren slepen op de plattegrond, metingen per element of
  als meetronde, advies verder open/dicht met nieuwe voorinstelling, meethistorie en
  CSV-export.
- Rekenmethode gelijk ΔT of op warmtevraag (EN 442-karakteristiek), per groep
  (radiatoren / vloerverwarming) met pompadvies; totaal pompdebiet blijft gelijk bij het
  verdelen.
- Icoon en logo voor de add-on store en de web-UI.
