# FinOps G2 – kostnadsnormalisering och avstämning

## Omfattning

G2 ger en gemensam representation för enskilda modellförsök och kostnadsunderlag.
Uppdragsaggregering, operatörsvy och gemensam budgetverkställighet hör till senare kort.
Ingen migration eller ny behörighet behövs. Befintliga JSONL-loggar och utvecklingsjournaler används.

## Godkänd precisering av B-065 D10

Taket är 50 USD totalt för tillkommande, faktiskt debiterade modellkörningar i bygge och
prov från och med 12 december 2026 fram till genomgången. Projekthänförliga externa
CLI-körningar med sådan debitering ingår. Äldre körningar ligger utanför.
Abonnemangens användningsvärde redovisas separat. Fördelad abonnemangs- eller gemensam
kostnad hålls åtskild från direkt debitering och får inte dubbelräknas. Okänd förbrukning
är okänd och öppna reservationer visas separat. Säkert restutrymme kan inte anges före
avstämning. Inga nya betalda modellprov får göras innan utrymmet verifierats och ett
separat klartecken givits.

Förslag till operatören för BESLUTSLOGG.md, under B-065 D10

> D10 preciseras till 50 USD totalt i tillkommande faktiskt debiterade modellkörningar
> för bygge och prov från 12 december 2026 fram till genomgången, inklusive direkt
> debiterade projekthänförliga externa CLI-körningar. Äldre körningar undantas.
> Abonnemangens användningsvärde och fördelade gemensamma kostnader redovisas separat
> från direkt debitering. Okända belopp och öppna reservationer redovisas var för sig.
> Restutrymme verifieras genom avstämning. Nya betalda modellprov kräver verifierat
> utrymme och separat klartecken.

Operatören för in preciseringen i beslutsloggen.

## Underlag och avstämning

- `ai.client` loggar ett ID per synligt försök, föregående försök, tid, modell,
  effort, kontext när den är angiven, token och lokal prisversion med prisuppsättning.
  Beräknade belopp sparas med decimalprecision. Ett skickat fel kan ha debiterats.
- `ai.costs` normaliserar anropsrader och individuella CLI-försök. Äldre rader utan
  anrops-ID identifieras med ursprung och byteposition. Samma ID med motstridigt
  innehåll undantas från summan och redovisas som konflikt. En kopierad äldre rad
  saknar säker identitet om ursprunget är okänt.
- Utvecklingsjournalens `development_coder_attempt` avser ett försök. Den äldre
  kumulativa `development_coder_usage` kan användas för avstämning och summeras inte.
  Claude rapporterar ett CLI-beräknat värde. Codex kan rapportera token, medan belopp
  och modell kan saknas. Abonnemangsvärde och API-prisuppskattning är egna grunder.
- Fakturabelopp, prisuppskattning, abonnemangsvärde, fast abonnemangsavgift, fördelad
  kostnad, okänd kostnad och verifierad noll har separata kostnadsgrunder. En styrkt
  debitering kopplas till försökets ID med en stabil referens till debiteringen.
  Uppskattning och debitering summeras var för sig. Valutor summeras var för sig.
- D10-sammanställningen omfattar bygge och prov från 2026-12-12 00.00 UTC till vald
  sluttid, exklusive sluttiden. UTC är den tekniska periodgränsen för denna funktion.
  Okänd kategori och okänd debitering behöver avstämmas. Öppna reservationer anges
  separat. Funktionen anger inget verifierat restutrymme utan fullständig avstämning.

## Begränsningar och underlag för Karl

Programstatus anger ett Claude CLI-prov med licens den 14 december och ett
rapporterat användningsvärde på 0,0224 USD. Det ligger inom perioden och styrker
ingen direkt debitering. Det samlade fakturerade D10-utfallet är okänt.

Den lokala prisfilen är en konfigurerad prisuppsättning. Ett lokalt beräknat värde
styrker ingen fakturering. Om modellpris eller användning saknas blir beloppet okänt.
När leverantören kan byta modell internt och svaret anger en annan modell saknas
fördelning för säker prissättning. SDK:ernas interna omförsök har egna spårningsluckor.
Ett avbrott innan journalföring kan lämna ett försök utan slutpost. Oklassificerade
anrop behöver kontext från den betrodda startpunkten. Inga nya externa integrationer
eller privata konton läses här.

För ett styrkt D10-utfall behövs Karls projekthänförliga debiteringsunderlag för perioden,
inklusive eventuella externa CLI-avgifter, samt kända öppna reservationer och besked om
vilka körvägar som omfattas. Underlaget behöver tid, valuta, belopp, kostnadskategori
och stabil referens som kan kopplas till ett försök eller avstämmas manuellt. Fasta
abonnemangsavgifter och eventuell fördelningsgrund redovisas separat. Utan underlaget
är både totalt faktiskt utfall och säkert restutrymme okända.

## Verifiering

Lokala tester använder konfigurationsfilen, fejkad leverantör och simulerade CLI-svar.
De täcker prisbyte, okänt pris, interna modellbyten, omförsök, avbrott, dubbla rader,
kumulativa journalvärden, kostnadsgrunder och periodgräns. Verkliga modellkörningar,
fakturor och full täckning av externa körvägar har inte verifierats i G2.
