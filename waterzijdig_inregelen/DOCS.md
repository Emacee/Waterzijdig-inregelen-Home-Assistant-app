# Waterzijdig Inregelen — documentatie

## Werkwijze

1. **Nieuw project** → kies de warmtebron. Die bepaalt het standaard doel-ΔT voor de
   radiatoren: cv-ketel 20 K, warmtepomp 5 K. Vloerverwarming heeft een eigen doel-ΔT
   (standaard 5 K). Alles is aan te passen onder ⚙.
2. **+ Plattegrond** → upload een of meer plattegronden (of sleep het bestand op de
   pagina). Dubbelklik op een tabblad om het te hernoemen of te verwijderen.
3. **Sleep** *Radiator*, *Vloerverwarming* of *Convector* uit de werkbalk op de
   plattegrond. Klik op een element om het te bewerken:
   * **Ventieltype** en **huidige stand** (voorinstelling, aantal slagen of l/min);
   * optioneel het **vermogen** (W, volgens typeplaatje bij 75/65/20, of voor
     vloerverwarming bij 35/30/20) en de **warmtevraag** van de ruimte (W).
   **Cv-temperatuur (optioneel):** vul onder ⚙ de aanvoertemperatuur van de cv-ketel of
   warmtepomp in. Dan hoef je per element alleen de retour te meten: ΔT = cv-temperatuur −
   retour, en de beoogde retour is cv-temperatuur − doel-ΔT (die staat bij het invullen
   direct in de instellingen en in het overzicht). Vloerverwarming achter een mengklep kan
   een eigen cv-temperatuur krijgen. Een aanvoer die je toch bij een element meet, gaat
   voor. Laat het veld leeg om weer per element te meten.
4. Laat de installatie een tijd stabiel draaien (thermostaat hoog, thermostatische
   koppen vol open of eraf) en **meet** aanvoer en retour bij elk element, bijvoorbeeld
   met een klem- of infraroodthermometer. Voer de waarden in bij het element of in de
   **Meetronde**-tabel (Enter springt naar het volgende veld). Meet niet te lang over
   een ronde: slaat de ketel tussendoor af, dan kloppen de laatste metingen niet meer.
   Bovenaan de meetronde kun je ook aanvoer en retour **bij de warmtebron zelf** invullen.
   Bij een cv-ketel waarschuwt de app als het ΔT daar boven de 20 K komt: dan kan de ketel
   in storing gaan.
5. Pas de ventielen aan volgens het advies en klik **Stand … ingesteld** (of in de
   meetronde **Alle geadviseerde standen ingesteld**). Elementen waarvan de stand na de
   laatste meting is veranderd krijgen een gestippelde rand en *meten*: doe na een tijdje
   een nieuwe meetronde. Herhaal tot (bijna) alles groen is.

## Warmteverliesberekening

Met een warmteverliesberekening (bijv. ISSO 51/53) regel je niet op één gelijk ΔT in, maar
op wat elke ruimte echt nodig heeft. Een badkamer van 24 °C met een krap bemeten radiator
heeft een hogere retour (meer debiet) nodig dan een slaapkamer van 18 °C met een ruime
radiator.

1. Open het tabblad **Warmteverlies** en klik **Warmteverliesberekening uploaden**:
   * **CSV of Excel (.xlsx)**: een tabel met een kolom voor de ruimte, de
     ontwerptemperatuur (°C) en het warmteverlies (W of kW). Staan er meerdere
     vermogenskolommen in (transmissie, ventilatie, totaal), dan wordt de totaalkolom
     gekozen.
   * **PDF**: de tekst wordt in de browser uitgelezen en per regel wordt een naam, een
     temperatuur (10–28 °C) en het grootste vermogen gezocht. Controleer dit goed en haal
     het vinkje weg bij regels die geen ruimte zijn. Een gescande PDF (afbeelding) werkt
     niet: vul de ruimtes dan met de hand in.
2. In het importvenster kies je per regel bij welke **ruimte in de app** hij hoort (de app
   doet een voorstel op naam, ook als er een code voor staat zoals "0.1 Woonkamer"). Twee
   regels op dezelfde ruimte worden opgeteld, bijv. woonkamer + open keuken. Je kunt ook
   met **+ Ruimte** zelf ruimtes invullen.
3. Een element hoort bij een ruimte als het veld **Ruimte** bij het element dezelfde naam
   heeft (hoofdletters en leestekens tellen niet). Vul bij elk element het **vermogen**
   in (typeplaatje bij 75/65/20).
4. Vul de **ontwerp-aanvoertemperatuur** in: de aanvoer waarbij de berekening hoort
   (bij de ontwerp-buitentemperatuur). Leeg = de cv-temperatuur.

Per element toont de app dan:

* **aandeel**: het warmteverlies van de ruimte, verdeeld over de elementen in die ruimte
  naar wat ze bij de ontwerp-aanvoer kunnen afgeven;
* **ontwerpretour**: de retour waarbij het element bij de ontwerp-aanvoer en de
  ontwerptemperatuur van zijn ruimte precies dat aandeel afgeeft (EN 442-karakteristiek);
* **ontwerpdebiet**: aandeel / (1,163 · (aanvoer − ontwerpretour)).

Kan een element zijn aandeel niet leveren, dan meldt de app dat de afgifte te klein is
(hogere aanvoer of groter element nodig) en luidt het advies "volledig open".

**Inregelen**: met methode *Automatisch* wordt een groep op ontwerpdebiet ingeregeld zodra
alle gemeten elementen een complete ontwerpberekening hebben. Het advies is dan
ontwerpdebiet / gemeten debiet. Meet je bij een andere aanvoer- of kamertemperatuur dan in
het ontwerp, dan rekent de app de **doelretour** om naar die omstandigheden: het debiet
blijft het ontwerpdebiet, de retour waarop je moet uitkomen schuift mee. De verhouding
tussen de elementen blijft zo gelijk; wat in totaal te veel of te weinig is, verschijnt als
pompadvies. Een niet gemeten ruimtetemperatuur valt terug op de ontwerptemperatuur van de
ruimte.

**Excel-sjabloon**: de knop *Excel-sjabloon* downloadt een werkblad met de ruimtes van het
project (kolommen Ruimte, Ontwerptemperatuur, Warmteverlies). Vul het in en upload het weer.

## Stooklijn

Het tabblad **Stooklijn** berekent welke aanvoertemperatuur bij elke buitentemperatuur nodig
is, op basis van het werkelijke gasverbruik en de radiatoren per ruimte.

1. **Gasverbruik**: klik *Gasverbruik plakken (Excel)* en plak twee of drie kolommen:
   * meterstanden: `datum ⇥ meterstand` (oplopende standen);
   * verbruik per maand: `jan 2024 ⇥ 250` (optioneel een derde kolom met graaddagen);
   * perioden: `1-1-2024 ⇥ 1-4-2024 ⇥ 700` (van, tot, m³).

   Neem minstens een jaar mee, inclusief de zomer, uit een periode zonder grote
   verbouwingen of andere bewoning. Perioden zijn te bewerken in de tabel onderaan.
2. **Graaddagen**: kies het dichtstbijzijnde KNMI-station en klik *Graaddagen ophalen*. De app
   haalt de etmaaltemperaturen op en rekent ongewogen graaddagen uit:
   `max(0, stookgrens − etmaalgemiddelde)` per dag. Alleen het station en de datums gaan naar
   het KNMI. Zonder internet vul je de graaddagen per periode zelf in (basis 18 °C).
3. **Uitgangspunten**: ontwerp-buitentemperatuur (−10 °C volgens ISSO 51), stookgrens (18 °C),
   verbrandingswaarde (9,77 kWh/m³ bovenwaarde) en rendement van de ketel (HR ca. 90 %).

**Gasverbruik → warmtebehoefte.** Per periode geldt `gas = a · dagen + b · graaddagen`. De fit
geeft `a` (warm water en koken per dag) en `b` (gas per graaddag). Zitten er geen
zomerperioden in, vul dan *warm water en koken* zelf in. Dan is
`H = b · kWh/m³ · rendement · 1000 / 24` (W/K) en de warmtebehoefte bij ontwerp
`H · (stookgrens − ontwerp-buitentemperatuur)`. De stookgrens verdisconteert de interne warmte.
De grafiek *verbruik tegen graaddagen* laat zien hoe goed de perioden op de lijn passen.

**Lasten per element.** *Automatisch*: de verdeling uit de warmteverliesberekening, geschaald
zodat het totaal gelijk is aan de warmtebehoefte uit het gasverbruik (een berekening ligt
meestal hoger dan de praktijk). Zonder warmteverliesberekening wordt de warmtebehoefte naar
vermogen over de elementen verdeeld. Bij buitentemperatuur T is de last evenredig met
`stookgrens − T`.

**Stooklijn.** Het ontwerppunt is de laagste aanvoer waarbij élk element zijn last haalt
met het doel-ΔT (⚙); het element dat die aanvoer bepaalt staat bovenaan onder *Bepaald door*,
met de aanvoer die nodig zou zijn zonder dat element. Vergroot je dáár de afgifte, dan kan de
hele stooklijn omlaag. Met die debieten vast (ingeregeld, thermostaatkranen open) volgt per
graad buitentemperatuur de benodigde aanvoer. Omdat veel ketels een rechte stooklijn hebben,
geeft de app ook de **rechte lijn door het ontwerppunt die nergens te laag is**: eindpunt (bij
de ontwerp-buitentemperatuur), voetpunt (bij de stookgrens) en helling in K aanvoer per K
buitentemperatuur. Die lijn staat er altijd in drie notaties, zodat hij voor elke ketel of
thermostaat direct bruikbaar is:

* **A · Twee punten**: *eindpunt* (aanvoer bij de ontwerp-buitentemperatuur, tevens de
  maximale aanvoer) en *voetpunt* (aanvoer bij de stookgrens). Ligt het voetpunt bij je
  regelaar vast op +20 °C buiten, gebruik dan *voetpunt bij +20 °C*.
* **B · Helling en parallelverschuiving**:
  `aanvoer = kamertemp. + helling · (kamertemp. − buiten) + verschuiving`, met de
  kamertemperatuur uit de projectinstellingen (standaard 20 °C). De verschuiving is zo gekozen
  dat het eindpunt exact klopt.
* **C · Aanvoer per buitentemperatuur** van −10 tot +20 °C, voor regelaars die meerdere
  punten vragen. Boven de stookgrens staat de verwarming uit (grijs).

Gebruikt je regelaar genummerde, gebogen stooklijnen, kies dan de curve die bij de
ontwerp-buitentemperatuur op het eindpunt uitkomt. Stel daarna in de praktijk bij in stappen
van 1–2 K.

*Gebruik … als ontwerp-aanvoer* zet het ontwerppunt als ontwerp-aanvoer in het tabblad
Warmteverlies, en schaalt (bij lasten uit het gasverbruik) het warmteverlies mee. Zo regel je
in op debieten die bij deze stooklijn horen. *Niet schalen* in het tabblad Warmteverlies
draait de schaal terug.

## Leidingverloop en hydraulisch schema

* **Leiding tekenen**: kies op de plattegrond **✎ Leiding** en klik de punten van het
  leidingverloop aan (Shift = haaks). Dubbelklik of Enter maakt de leiding af, Backspace
  haalt het laatste punt weg, Esc stopt. Een leiding staat voor het aanvoer/retour-paar
  en loopt vanaf het beginpunt (de stip).
* De eerste leiding op een plattegrond begint bij de aansluiting van die verdieping
  (stijgleiding of verdeler). Begin je een leiding óp een bestaande leiding (het punt
  snapt erop), dan is het een **aftakking**. Klik een leiding aan om haar een naam te
  geven, de richting om te draaien of haar te verwijderen.
* Het tabblad **Schema** tekent hieruit automatisch een hydraulisch schema: warmtebron
  links, per plattegrond een verdieping, elementen in de volgorde langs de leiding en
  elke aftakking als eigen tak. Een element hangt aan de dichtstbijzijnde leiding;
  ligt er geen leiding in de buurt, dan direct aan de verdieping (dat meldt het schema).
  Vloerverwarmingsgroepen komen per verdieping samen op een **verdeler**. Elk element
  toont zijn status-kleur en standadvies; klik erop om het op de plattegrond te openen.
* **Componenten** voeg je toe met de knoppen boven het schema:
  * **Secundaire pomp** en **mengklep** — op de hoofdleiding, een verdieping of de
    verdeler van de vloerverwarming;
  * **buffervat** en **boilervat** — bij de warmtebron (buffervat in de hoofdleiding,
    boilervat via een driewegklep);
  * **thermostaat** — regelt de warmtebron, een verdieping of de vloerverwarming
    (gestippelde regellijn).

  Het schema waarschuwt bij een buffervat zonder pomp op de hoofdleiding en bij een
  mengklep zonder eigen pomp. Met **SVG** download je het schema.

## Rekenmethode

Het afgegeven vermogen volgt de EN 442-karakteristiek
`Q = P_nom · (LMTD / LMTD_nom)^n` (n = 1,3 voor radiatoren, 1,1 voor vloerverwarming)
en het debiet `debiet [l/h] = Q / (1,163 · ΔT)`. Per element wordt een **doeldebiet**
bepaald; de verhouding *doel / huidig* is de **debietfactor** (> 1 = verder open).

* **Gelijk ΔT** (standaard): elk element moet bij zijn eigen aanvoertemperatuur het
  doel-ΔT halen. Het vermogen is hiervoor niet nodig; het wordt alleen gebruikt om
  elementen naar hun debiet te wegen (zonder vermogen telt een element als het
  gemiddelde).
* **Op ontwerpdebiet**: zie *Warmteverliesberekening* hierboven. Heeft deze voorrang.
* **Op warmtevraag**: als bij **alle** gemeten elementen van een groep zowel vermogen als
  warmtevraag is ingevuld, wordt het totaal geleverde vermogen verdeeld naar rato van de
  warmtevraag. Kan een element zijn deel bij deze aanvoertemperatuur niet leveren, dan
  luidt het advies "volledig open".
* **Pompdebiet gelijk houden** (standaard aan): dichtdraaien van het ene ventiel geeft
  de andere meer water. Daarom worden de doeldebieten binnen een groep zo geschaald dat
  het totale debiet gelijk blijft. Wat er dan nog afwijkt van het doel-ΔT verschijnt als
  **pompadvies** (pomp hoger of lager). Met één gemeten element in een groep wordt niet
  geschaald.
* **Groepen**: radiatoren/convectoren en vloerverwarming worden als aparte circuits
  ingeregeld, elk met een eigen doel-ΔT en pompadvies.
* **Doel-ΔT en aanvoertemperatuur**: een ΔT van 15–20 K over de radiatoren is ideaal, maar
  20 K lukt meestal pas vanaf zo'n 60 °C aanvoer. Is de gemeten aanvoer van de radiatoren
  gemiddeld lager terwijl het doel-ΔT 18 K of meer is, dan stelt de app voor het doel-ΔT
  op 15 K te zetten.
* **Nieuwe stand**: bij een ongeveer gelijk drukverschil over het ventiel is het debiet
  evenredig met de kv-waarde, dus `kv_nieuw = kv_huidig · factor`, terugvertaald naar een
  stand via de kv-tabel van het ventieltype en afgerond op de stapgrootte.
* "Goed" betekent: binnen de tolerantie (standaard ±10 % debiet) of minder dan één stap
  van het ventiel.

### Ventieltypes

Meegeleverd (indicatieve kv-waarden, per project aan te passen onder ⚙ → *Ventieltypes*):
Danfoss RA-N (1–7, N), Heimeier V-exact II (1–6, N), retourkoppeling/voetventiel in
slagen, verdeler met debietmeter (l/min, de stand ís het debiet) en generiek 0–100 %.
Alleen de verhouding tussen de standen telt. Een stap noteer je als `stand=kv`, met
optioneel een label: `8=0.56:N`.

## Beperkingen

* De berekening gaat uit van een stabiele toestand en een ongeveer constant drukverschil
  over de ventielen; inregelen blijft daardoor een paar rondes meten en bijstellen.
* De kv-tabellen zijn indicatief. Gebruik voor een nauwkeurig resultaat de waarden uit
  het datablad van je ventiel.
* Het herkennen van een warmteverliesberekening is een hulpmiddel: rapporten hebben geen
  vaste indeling. Controleer de geïmporteerde waarden altijd.
* De stooklijn gaat uit van een stabiele toestand en is een startpunt: zon, wind,
  nachtverlaging en gebruik maken dat je in de praktijk nog bijstelt.
* PDF-plattegronden worden in de browser omgezet met pdf.js (meegeleverd met de add-on,
  dus zonder internet). Maximaal 20 pagina's per PDF.

## Beveiliging

* De add-on is alleen bereikbaar via Home Assistant (ingress): verzoeken die niet van de
  ingress-proxy komen worden geweigerd, en er wordt geen poort op de host geopend.
* De web-UI laadt geen scripts van buiten de add-on (Content-Security-Policy) en
  PDF's worden verwerkt met `isEvalSupported` uit (CVE-2024-4367).
* Tekst in de CSV-export die met `=`, `+`, `-` of `@` begint krijgt een `'` ervoor, zodat
  Excel er geen formule van maakt.

## Opties

| optie | standaard | betekenis |
|---|---|---|
| `log_level` | `info` | Hoeveel de add-on logt. Elk afzonderlijk verzoek komt alleen bij `debug` in het log. |
| `max_upload_mb` | `25` | Maximale grootte van een plattegrond of warmteverliesberekening. |

De cv-temperatuur, doel-ΔT's en ventieltypes zijn instellingen per project (⚙ in het
project), geen add-on-opties.
