# Utredning – ändringen i ITP1 från 2028-01-01

> **Status:** Utredning och förslag. Inget är beslutat eller infört. | **Upprättad:** 2027-01-01
> **Rutin:** punkt 3 i [bevakningsrutinen](../../04_regulatoriskt/03_bevakning/kallandringar.md)
> **Gäller:** den **verkliga** avtalsändringen mellan Svenskt Näringsliv och PTK. Den fiktiva källan
> K-SIM-ITP-2027 är något annat, se avsnitt 6.

## 1. Slutsats

1. **Ändringen är större än premieåldrarna.** Från 2028-01-01 betalas premie från 24-årsmånaden till månaden
   före 67 år. Samtidigt flyttas den ordinarie utbetalningsåldern från 66 till 67 år (punkt 7.5). Det senare
   framgår inte av de PTK-sidor vi läst, bara av avtalet.
2. **Premiedelen är enkel för oss.** Två parameterversioner från 2028-01-01 räcker för själva beräkningen.
3. **Pensionsdelen kräver utveckling.** Åldern 66 är en konstant i koden, inte en parameter. Byts den rakt av
   mot 67 spärras dessutom den som vill börja vid 66.
4. **Avtalet har ingen övergångsregel för de ändrade punkterna.** Den som fyller 66 under februari–december 2027
   får enligt ordalydelsen ett premieuppehåll och sedan premie igen från januari 2028.
5. **Den första verkliga tidsgränsen är 1 juli 2027, inte årsskiftet.** Då ska den som fyller 66 i januari 2028
   få sin sexmånadersinformation, och den måste ange rätt ordinarie start. I det simulerade beståndet blir det
   skarpt i augusti 2027, för den första som är född i februari 1962. Beslut om pensionsstarten bör därför
   fattas i mars–april 2027, efter driftstartsgenomgången i vecka 8.

Inget behöver göras före genomgången i vecka 8. Reglerna för premier och pensionsstart är oförändrade under 2027.

## 2. Källor och hur de är kontrollerade

| Källa | Kontrollerat 2027-01-01 |
|---|---|
| Ny: [ITP-planen avdelning 1, PTK:s fil daterad 2026-12-01](https://www.ptk.se/wp-content/uploads/2026/11/Avtal_ITP1_2026-12-01.pdf), 57 sidor | SHA-256 `4c1a5ca9ce0acee3b8c9e1da61b670d0aa983deaa6ddd400ca183e06c8e69249` |
| Gammal: [ITP/TGL från 2026-01-01](https://www.ptk.se/wp-content/uploads/2025/12/Avtal_ITP_och_TGL_2026.pdf), K-ITP-AVTAL-2026 | SHA-256 `407bca3483b750d52dec7b08d76bead639382fd1545ea1b37da946190b167609` |
| [PTK:s sida om ITP-avtalet](https://www.ptk.se/kollektivavtal/pension-och-forsakring/itp-avtalet/), ändrad 2026-11-27 | Ändringarna i ITP1 gäller från 2028-01-01 |
| [PTK om överenskommelsen](https://www.ptk.se/overenskommelse-om-pension-forsakring-och-omstallning/), 2026-11-09, och [om antagandet](https://www.ptk.se/overenskommelse-om-pension-forsakring-och-omstallning-antagna-av-ptks-medlemsforbund/), 2026-11-13 | Nya åldrar 24 och 67. ITP2 har inte förhandlats |
| [Collectum om ändringen 2023](https://collectum.se/administration/sa-rapporterar-du-ratt/forandringar-i-itp-planen-paverkar-rapporteringen) | Hur förra höjningen, från 65 till 66, hanterades |
| [Collectum om löpande premier](https://collectum.se/administration/sa-rapporterar-du-ratt/lopande-premier) | Frivillig premie 66–67 från 2026. Inget om 2028 |

**Metod.** Hela avdelning 1 är jämförd ord för ord mellan de två filerna, och alla ställen i den nya filen som
märkts med ett ikraftträdande är genomgångna. Avtalsfilerna sparas inte i repot. Länk, datum och kontrollsumma
räcker för att visa vilken utgåva som lästs.

**Begränsningar.**

- PTK:s fil är en avtalsmall med tomma partsfält. Den är inte ett undertecknat exemplar.
- PTK skriver att avtalen antogs 2026-11-13, men också att varje förbund tar ställning med sin motpart. Något
  underlag som visar att alla förbundsavtal är klara har inte hittats.
- Filens delar om ITP2, skiljeförfarande och utlandstjänst är bara sökta efter ikraftträdanden och åldrar. De
  ligger utanför produkten.
- Detta är bolagets egen läsning, inte en extern juridisk granskning.

## 3. Vad som ändras

### 3.1 Fyra punkter har en ny lydelse från 2028-01-01

Sidnumren avser PDF-sidor. Fram till och med 2027-12-31 gäller dagens lydelse, som står kvar parallellt i filen.

| Punkt | Till och med 2027 | Från 2028-01-01 | Sida ny/gammal | Berör oss |
|---|---|---|---|---|
| 3.2 Omfattning | Ålderspension och avgiftsbefrielse från 25-årsmånaden till månaden före 66 | Från **24**-årsmånaden till månaden före **67** | 4 / 11 | Ja |
| 7.1 Intjänande | Avgift 25 till månaden före 66. Därefter efter överenskommelse | Avgift **24** till månaden före **67**. Därefter efter överenskommelse | 5–6 / 13 | Ja |
| **7.5 Utbetalning** | Från 66-årsmånaden, eller annan tidpunkt som den anställde begär | Från **67**-årsmånaden, eller annan tidpunkt som den anställde begär | 8 / 15 | **Ja** |
| 10.3 Avgiftsbefrielse | Längst till månaden före 66 | Längst till månaden före **67** | 16 / 24 | Indirekt, som extern premie |

### 3.2 Det som inte ändras

- Satserna 4,5 och 30 procent samt gränserna 7,5 och 30 inkomstbasbelopp (7.1).
- Rätten att komplettera avgifterna (7.2).
- Tidigaste uttag vid 55 år, livsvarig pension som grund och minst fem år vid tidsbegränsad utbetalning (7.5).
- Könsneutral beräkning och pension till och med dödsmånaden (7.5).
- Pensionsmedförande lön (6).
- Sjukpensionens åldersgräns, som redan är 67 (9.1).
- Familjeskyddet, som fortfarande upphör månaden före 66 (8.2.4). Vi erbjuder inte det skyddet, men det gör att
  olika delar av planen får olika slutålder.

### 3.3 Övergång

De fyra punkterna saknar övergångsregel. Parterna har skrivit en sådan på ett annat ställe i samma fil: sjukpensionens
höjning 2026 har en uttrycklig anmärkning om dem som redan fyllt 66 (9.1, s. 14).

Vid höjningen 2023 skulle den som redan fyllt 65 och arbetade kvar **nyanmälas** för att få ITP1 till 66. Premien
återupptogs alltså. Det talar för samma läsning 2028, men Collectum har inte publicerat något om 2028 som vi hittat.

**Föreslagen läsning:** åldersfönstret prövas månad för månad med den regel som gäller premiemånaden.

| Född | Premie enligt ordalydelsen |
|---|---|
| Januari 1961 eller tidigare | Ingen ändring. Personen har fyllt 67 senast i januari 2028 |
| **Februari–december 1961** | Ordinarie premie upphör vid 66 under 2027. **Ny ordinarie premie från januari 2028** till månaden före 67, om anställningen pågår |
| Januari 1962 eller senare | Premie utan avbrott till månaden före 67 |
| Januari 2003 eller tidigare | Ingen ändring av premiestarten |
| **Februari 2003–januari 2004** | Premie från **januari 2028**, i stället för från 25-årsmånaden. Ingen premie i efterhand för 2027 |
| Februari 2004 eller senare | Premie från 24-årsmånaden |

Exempel: född 1961-12-15 får premie till och med november 2027, inget i december 2027 och premie igen januari till
november 2028. Utfallen är kontrollräknade med `is_in_age_window` i premiemotorn.

Lön som betalas ut i januari 2028 hör till premiemånaden januari 2028 även om den tjänats in i december, i linje
med PR-ITP1-013. En rättelse av en månad under 2027 använder 2027 års åldrar (PR-ITP1-032).

## 4. Vad som berörs hos oss

### 4.1 Tolkningar

| Dokument | Behov |
|---|---|
| [T-ITP1-006](../../04_regulatoriskt/tolkningar/T-ITP1-006-premie-lon-och-anslutning.md) | **Ändras.** Nya åldrar, övergången i avsnitt 3.3 och ny syn på grenen 66–67 |
| [T-ITP1-002](../../04_regulatoriskt/tolkningar/T-ITP1-002-uttag-och-paus.md) | **Ändras.** Skilj ordinarie start (67) från bolagets egen gräns för pensioneringsintyg (66) |
| [T-ITP1-004](../../04_regulatoriskt/tolkningar/T-ITP1-004-garanti-och-aktuariell-grund.md) | **Kompletteras.** Vilken referensålder en garantidel har |
| [T-ITP1-008](../../04_regulatoriskt/tolkningar/T-ITP1-008-avtal-information-och-rattigheter.md) och [T-ITP1-009](../../04_regulatoriskt/tolkningar/T-ITP1-009-simulering-och-historik.md) | **Kompletteras.** Information till berörda och ny brytpunkt i historiken |
| [T-ITP1-001](../../04_regulatoriskt/tolkningar/T-ITP1-001-premietrappa.md) | Bara källhänvisningen. Trappan är oförändrad |

### 4.2 Produktregler och villkor

| Dokument | Behov |
|---|---|
| [PR-ITP1-013](../../01_domän/produktregler/PR-ITP1-013-premieperioder.md) | **Huvudändringen.** 24 till månaden före 67 från premiemånad 2028-01, samt kontrollfall för återupptagen premie |
| [PR-ITP1-025](../../01_domän/produktregler/PR-ITP1-025-ordinarie-start.md) | **Huvudändringen.** Ordinarie start i 67-årsmånaden, referensstart för nya premier och informationstidpunkter |
| [PR-ITP1-016](../../01_domän/produktregler/PR-ITP1-016-kompletterande-premier.md) | **Ändras.** Frivillig gren 66–67 avslutas, och undre gränsen för särskilt avtal blir 24 |
| [PR-ITP1-002](../../01_domän/produktregler/PR-ITP1-002-tidigarelagt-uttag.md) och [PR-ITP1-024](../../01_domän/produktregler/PR-ITP1-024-deluttag.md) | **Beslut krävs.** Ska intyg och arbetsminskning gälla före 66 eller före 67? Se avsnitt 5.2 |
| [PR-ITP1-008](../../01_domän/produktregler/PR-ITP1-008-garanti.md) och [aktuariell grund §4](../../01_domän/aktuariell_grund.md) | **Kompletteras.** Två referensåldrar parallellt |
| [PR-ITP1-032](../../01_domän/produktregler/PR-ITP1-032-giltighet-och-historik.md) | **Kompletteras.** Ny brytpunkt 2028-01-01 |
| [PR-ITP1-001](../../01_domän/produktregler/PR-ITP1-001-premietrappa.md) | Ingen ändring i sak. Bara källhänvisningen |
| PR-ITP1-003, PR-ITP1-012 och PR-ITP1-029 | Exempel och informationstidpunkter ses över |
| [Försäkringsvillkoren](../../01_domän/försäkringsvillkor.md) §3 och §8 | **Ny villkorsversion.** Premieålder, frivillig premie och ordinarie start |
| [Regelverket](../../01_domän/ITP1_regelverk.md) och [parameterregistret](../../01_domän/parametrar/PARAMETERREGISTER.md) | Följdändringar |

### 4.3 Parametrar och kod

| Del | Läge i dag | Behov |
|---|---|---|
| `premium_age_start` | 25, tills vidare (`src/services/parameters.py`) | Ny version **24 från 2028-01-01** |
| `premium_age_end` | 66, tills vidare | Ny version **67 från 2028-01-01** |
| Premieberäkningen | Läser parametrarna per premiemånad | Ingen kodändring. Återupptagen premie ger rätt fönster direkt |
| Ordinarie pensionsålder | `PENSION_AGE = 66` i `payout_plan.py` och `month_close.py`, samt standardvärdet 66 i `actuarial_annuity.py` | **Måste bli tidsstyrd.** Förslag: en ny parameter, till exempel `pension_start_age`. Det kräver en migrering, eftersom tabellen bara tillåter kända nycklar |
| Start vid 66 enligt eget val | Uttag före `sixty_six_month` spärras (`start_plan` och `payout_plans.py`) | **Skilj spärren från ordinarie ålder.** Annars kan ingen välja 66 efter bytet |
| Referensplanen | `lifelong_from_66` är enda tillåtna värdet i värderingsgrunden. `reference_start` används i journal, premieintag, utdrag och FTA | **Aktuariellt val och kodändring.** Befintliga garantidelar får inte räknas om av ett ändrat standardvärde |
| Premie till redan startad del | Blockeras eller hålls inne. Ny försäkring för premien är inte byggd (`ledger_premiums.py`) | Behövs för den som startat pension 2027 och får premie igen 2028 |
| Anslutning | Startmånadens parametrar avgör `premium_from_month` och slutspärren (`enrollment.py`) | Den som ansluts 2027 och fyller 24 under 2028 får en för sen premiestart i beskedet. Själva premien blir rätt |
| Konsekvensanalysen | `estimate_parameter_change_impact` prövar en parameter i taget | Kör två gånger, eller bygg ut |
| Webben | "66 år" som rubrik och filter i pensionsvyerna | Texter och filter följer parametern |

**Schemaläggningen.** `schedule_product_parameter_change` klarar båda parametrarna, men tillåter inte att en
tidigare dag läggs in efteråt utan att den senare versionen först dras tillbaka. En återkallad dag kan inte heller
återanvändas. Därför bör 2028-versionerna läggas in först när reglerna är beslutade.

### 4.4 Ekonomisk konsekvens

Räknat lokalt med projektets motor och beståndets definition i repot. **Lakebase är inte läst**, så siffrorna ska
räknas om där före beslut.

| Fråga | Resultat |
|---|---|
| Huvudbeståndet, 471 aktiva födda 1979–2000 | Ingen berörs 2028. Den första extra premiemånaden kommer **2045** |
| Undre gränsen 24 | Ingen befintlig berörs. Den yngsta är född i december 2000 |
| Äldre kohorten, 24 personer födda 1961–1962 | Ingen extra premie. Anställningarna avslutades 2026 och försäkringarna är fribrev |
| **Ordinarie pensionsstart** | **12 personer, födda februari–november 1962**, flyttas från 2028 till 2029 om de inte väljer annat |
| Födda 1961, 12 personer | Startar vid 66 under 2027 enligt dagens regel. Berörs inte |
| Extra premie per hel extra år och person | 16 200 kr vid 30 000 kr i månadslön, 24 300 kr vid 45 000 kr och 122 378 kr vid 80 000 kr |
| Garanti vid referensålder 67 i stället för 66 | 3,4–4,2 procent högre månadsbelopp per premiekrona, men tolv månader färre |

Premieexemplen använder 2027 års inkomstbasbelopp, 86 600 kr. Beloppet för 2028 är inte fastställt. Garantieffekten
är räknad på premie mottagen 2027-12-31 för födda 1962–2003 med dagens garantigrund.

**Följd:** utan uppskov eller andra kundval börjar ingen ordinarie pension under 2028. Den som fyller 66 i
december 2027 startar då, och den som fyller 66 i januari 2028 startar först i januari 2029. Det är en enkel
kontroll efter införandet.

## 5. Konsekvenser för frivillig premie och pensionsstart

### 5.1 Frivillig premie 66–67

- **Under 2027 är inget ändrat.** Grenen behövs fortfarande och är det enda sättet att undvika uppehållet för den
  som fyller 66 under februari–december 2027.
- **Från premiemånad 2028-01 är 66–67 ordinarie premie.** Den frivilliga grenen blir tom. En pågående frivillig
  överenskommelse måste avslutas per 2027-12-31, annars kan samma lön faktureras två gånger.
- **Avtalad högre nivå** försvinner inte automatiskt. Den del som överstiger trappan kan fortsätta som komplettering
  enligt 7.2, om avtalet säger det.
- **Efter 67** tillåter avtalet premie efter överenskommelse. Det gör även dagens lydelse, för tiden efter 66.
  Collectums nuvarande administration slutar vid 67.

**Förslag:** avsluta grenen 66–67 och erbjud fortsatt inte premie efter 67 förrän Collectum beskrivit hur den
administreras. Frivillig premie är inte byggd i systemet, så inget behöver avvecklas i kod.

### 5.2 Ordinarie pensionsstart

Avtalet flyttar den ordinarie starten, inte rätten att välja. Den försäkrade kan fortfarande begära en annan
tidpunkt från 55 år.

| Fråga | Förslag | Alternativ |
|---|---|---|
| Vilka får ordinarie start vid 67? | De vars 66-årsmånad är **januari 2028 eller senare**, även fribrev | Behåll 66 för fribrev från före 2028. Skonsammare, men ger två regler under lång tid och saknar stöd i avtalstexten |
| Redan startad eller vald plan? | Ändras aldrig. En registrerad start vid 66 under 2028 står kvar | – |
| Gränsen för pensioneringsintyg och arbetsminskning | **Behåll 66.** Det är bolagets eget villkor, och avtalet kräver ingen skärpning | Höj till 67. Försämrar dagens villkor och kräver prövning enligt PR-ITP1-030 |
| Den som inte svarar | Ordinarie start i 67-årsmånaden, efter information om att 66 fortfarande går att välja | – |
| Ej startad dels garanti | Behåll varje garantidel med referensålder 66 och räkna om den värdebevarande när planen ändras (PR-ITP1-008) | Räkna om alla delar 2028-01-01. Fler transaktioner, samma värde |
| Referensålder för nya premier | 67 för premier som **mottas** från 2028-01-01, eftersom garantin uppstår vid mottagandet | Styr på premiemånad i stället |

**Rättslig kontroll före beslut:** att flytta ordinarie start för fribrev som redan finns bör prövas mot
PR-ITP1-030 och försäkringsavtalslagen 20 kap. Parterna har själva beslutat ändringen, och värdet bevaras, men den
som räknat med pension vid 66 får den ett år senare om hen inte svarar.

**Den som startat pension 2027 och får premie igen 2028.** Premien kan inte läggas på den startade delen, utan går
till en ny försäkring (PR-ITP1-025). Med dagens referensregel, 66 eller månaden efter mottagandet, skulle varje ny
premie få en egen start. Med 67 som referens samlas nästan alla till 67-årsmånaden. Inget i dagens simulerade
bestånd träffar fallet, men det ska finnas som testfall eller stoppas med ett ärende.

## 6. Skillnaden mot den fiktiva källan

| | Verklig ändring | K-SIM-ITP-2027 (fiktiv) |
|---|---|---|
| Källa | Svenskt Näringsliv och PTK, november 2026 | Konstruerad för flaggskeppsdemon (B-035) |
| Gäller från | **2028-01-01** | 2027-01-01 |
| Premiestart | **24 år** | 25 år, oförändrad |
| Premieslut | Månaden före 67 | Månaden före 67 |
| Ordinarie pensionsstart | **67 år** | Nämns inte |
| Övergång | Ingen uttrycklig regel | Uttrycklig regel om återupptagen premie |

Likheten är en tillfällighet. Den fiktiva källans punkt 3 får **inte** användas som stöd för att premien återupptas
2028. Det stödet är avtalets ordalydelse och hanteringen 2023.

**Kontroll före införandet:** se till att ingen parameterversion med källan K-SIM-ITP-2027 är giltig i Lakebase. Den
skulle ge fel premier redan 2027 och hindra 2028-versionen. Repots dokumentation anger att demon kördes mot
testdatabasen, men det är inte kontrollerat i Lakebase här.

## 7. Förslag till införande

| När | Vad | Beslut eller grind |
|---|---|---|
| Nu till vecka 8 | Inget införande. Raden om 2028 i bevakningsunderlaget på grenen `claude/ap5-1-arsskifte` kompletteras med utbetalningsåldern när den mergas | Karls OK till merge |
| Mars–april 2027 | Registrera ny källa, förslagsvis **K-ITP-AVTAL-2028**, vid sidan av K-ITP-AVTAL-2026. Uppdatera tolkningarna. Besluta frågorna i avsnitt 8 | Nytt B-beslut |
| April–juni 2027 | Bygg tidsstyrd pensionsålder, skild spärr för val av 66 och referensålder per garantidel. Prova i `svc_test` | Granskning av aktuarie och compliance |
| **Senast 30 juni 2027** | Rätt information klar för dem som fyller 66 från januari 2028. Första i nuvarande kohort är född i februari 1962 och ska informeras i augusti 2027 | Karls OK till texten |
| September–oktober 2027 | Ny kontroll av Collectum, PTK och Avtalat: återupptagen premie, nyanmälan, premie efter 67 och förbundens antagande | Avvikelse ger nytt beslut |
| Oktober–november 2027 | Nya versioner av produktregler och villkor. Generalrepetition i kopia med december 2027 och januari 2028. Information till arbetsgivare och försäkrade | Samlat införandebeslut (rutinens punkt 4) |
| **November 2027** | Backup, konsekvensanalys i Lakebase och därefter schemaläggning av parametrarna från 2028-01-01 | Karls OK per punkt |
| Januari–februari 2028 | Kontrollera första premieperioden och januaristängningen | Kontrollerna nedan |

Premieåldrarna och pensionsåldern bör beslutas och införas **tillsammans**. Införs bara premiedelen får den som
fyller 66 under 2028 ordinarie pension och ordinarie premie samtidigt, vilket avtalet inte avser som normalfall.

**Kontrollfall**

1. Född 2003-06: ingen premie december 2027, premie januari 2028.
2. Född 2004-06: första premie juni 2028.
3. Född 1961-12 med pågående anställning: premie november 2027, ingen i december, premie januari–november 2028.
4. Född 1961-01: ingen premie 2028.
5. Född 1962-06 utan val: ordinarie start juni 2029. Med eget val: start juni 2028 utan intyg.
6. Rättelse 2028 av en premiemånad 2027: åldrarna 25 och 66.
7. Garantidelar från före 2028: oförändrade belopp i journalen efter bytet.
8. Januari–december 2028: inga ordinarie starter utan kundval.

**Återställning.** Före 2028-01-01 kan parameterversionerna dras tillbaka utan ekonomisk effekt. Därefter rättas fel
framåt med rättelser enligt PR-ITP1-019, inte genom att ändra versionen.

## 8. Beslut som behövs, efter vecka 8

| Nr | Fråga | Rekommendation |
|---|---|---|
| 1 | Ska premien återupptas för den som fyllt 66 under 2027? | **Ja**, från januari 2028 om anställningen pågår. Bekräftas mot Collectum hösten 2027 |
| 2 | Gäller ordinarie start vid 67 även fribrev? | **Ja**, när 66-årsmånaden är januari 2028 eller senare, efter rättslig kontroll |
| 3 | Ska 66 vara kvar som gräns för intyg och arbetsminskning? | **Ja** |
| 4 | Ska premie efter 67 erbjudas? | **Nej**, inte förrän administrationen är känd |
| 5 | Hur behandlas befintliga garantidelar? | Behåll 66 som referens och räkna om vid planändring. Aktuarien bekräftar |

## 9. Öppna uppgifter

- Undertecknat avtal och besked om att alla förbundsavtal är klara.
- Collectums anvisningar och filspecifikation för 2028. Dagens filspecifikation bygger på 66.
- Om den som fyllt 66 under 2027 måste nyanmälas, som 2023.
- Om avgiftsbefrielse återupptas för den som fyllt 66 under 2027. Det är en extern fråga men påverkar mottagna premier.
- Skattereglerna för 2028. De är inte granskade här.
- Det verkliga beståndet och parameterläget i Lakebase.
