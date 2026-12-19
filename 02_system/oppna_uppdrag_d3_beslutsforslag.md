# D3 · Beslutsförslag: podd och mandat för `read_team_result`

Status: **godkänt 2026-12-19 med preciseringar, loggat som B-066.** Preciseringarna (bland annat att modelltext aldrig är
verifierat faktum) gäller före texten nedan. Bygget sker på egen gren (`claude/d3-team-results`). Den byggda utformningen och tabellen över
delarna står i [kontraktsdokumentet](oppna_uppdrag_kontrakt.md#d3-kontrollerad-åtkomst-till-andra-teams-resultat-b-066).
Vid skillnad gäller kontraktsdokumentet: `part` är `facts`, `sources`, `analysis`, `limitations` eller `questions`. Bygger på designförslaget i
[oppna_uppdrag_kontrakt.md](oppna_uppdrag_kontrakt.md#designförslag-för-d3-kontrollerad-åtkomst-till-andra-teams-resultat).
Beslutet bör föras in i `BESLUTSLOGG.md` först när operatören godkänt det.

## 1. Rekommendation

Skapa en **egen podd `team_results`** med ett enda verktyg, `read_team_result`. Den är skrivskyddad
och utan personuppgifter, och är den enda vägen för ett team att läsa ett annat teams resultat.

```yaml
team_results:
  owner_team: operator_central      # den som äger uppdragsregistret, inte teamen som läser
  mountable_by: [aktuarie, compliance]   # utökas först när ett team fått öppen ingång (kapital: separat beslut)
  pii: false
  allowed_effects: [read]
  skills:
    read_team_result: {gateway_tool: read_team_result}
```

Podden monteras på teamen men ger ingen behörighet i sig. Ett anrop lyckas bara om betrodd kod
hittar en giltig referens i det aktuella uppdraget (punkt 3).

## 2. Varför inte en befintlig podd

| Podd | Skäl att inte återanvända |
|---|---|
| `regelverk` | Läser godkända regel- och källdokument. Att lägga till teamresultat blandar källor med arbetsresultat och ger fler team läsrätt än avsett (`forsakring`, `operator_central`). |
| `bolagslage` | Bara `operator_central`. Läser bolagsaggregat, inte teamsvar. |
| `delegering` | Harness-verktyg som kör ett barn med egen profil och rotbudget. Rätt för att utföra arbete, fel för att läsa ett färdigt resultat. Kräver `delegation_targets`. |
| `coordination` | Orkestratorns skrivverktyg. Får aldrig monteras på de team som läser. |

En egen podd ger en tydlig revisionsyta (en rad i policyn visar vem som kan läsa teamresultat),
kan monteras på fler team utan att ändra något annat, och kan tas bort utan följdeffekter.

## 3. Minsta behörighet, vid varje anrop

Betrodd kod kontrollerar, inte modellen, och det görs vid varje anrop, inte bara vid beställning:

1. Referensen står i den beställda uppgiftens `depends_on` som `{id, part}`.
2. Resultatet hör till samma uppdrag och samma operatör.
3. Resultatets kontrollsumma stämmer med den sparade, och beställningsversionen är den aktuella.
4. Resultatet är verifierat, har status `answered` och är inte inaktuellt eller ersatt (se punkt 6).
5. `part` finns i en fast lista per resultattyp. Utkast, körjournal, modelltext och frågor ingår aldrig.
6. Utdraget ryms i en fast gräns (förslag: 1 500 tecken per referens, högst fyra referenser).
7. Inga personuppgifter i första versionen: ett resultat med personnummer eller personkoppling nekas,
   och verktyget är `pii: false`.

## 4. Underlag, aldrig instruktion

- Utdraget lämnas som data med ursprung (team, deluppdrag, körning, version, kontrollsumma).
  Det ingår inte i systemprompten.
- Det kan inte ge verktyg, mandat, mål eller nya referenser. Mottagarens profil räknas ut före körningen och
  ändras inte av innehållet.
- Det är en läsning i körningen, så talen i det räknas som stöd med samma talkontroll (D2). Frågor och fri text ger inget stöd.
- Typade åtgärder (aktivering, utvecklingsorder) kan inte byggas på ett utdrag. De kräver sina egna hashbundna underlag.

## 5. Indirekta beroenden

- Bara direkt `depends_on` ger läsrätt. Ett team som läser A får inte läsa det A läste.
- Aktualiteten är däremot transitiv: `stale_reasons` följer kedjan. Om C bygger på B och B på A, och A ersätts, blir både B och C inaktuella.
- Cykler nekas vid beställning. Djupet begränsas (förslag: tre led).
- Främmande uppdrag eller okänt id nekas.

## 6. Ersatta och inaktuella resultat

- `replaces` bevarar historiken. Det ersatta resultatet finns kvar men är nekat som underlag med skäl.
- Ett svar som byggts på ett utdrag bär utdragets kontrollsumma. Ändras källan blir svaret inaktuellt och slutsvaret nekas
  tills det är omräknat eller medvetet godkänt.
- Beslutsbundna underlag (beslut redan fattat) får inte ersättas utan nytt beslut.

## 7. Det som kräver ditt beslut

1. Godkänner du en egen podd `team_results` enligt punkt 1 (ägare, monterbar på `aktuarie` och `compliance`)?
2. Godkänns gränserna i punkt 3: 1 500 tecken per referens, fyra referenser, tre led?
3. Ska `kapital` få läsa först när det fått öppen ingång, som ett eget beslut?
4. Bekräftas att personuppgifter är uteslutna i första versionen?

Verktyget ska bara visas i uppdrag som anger `depends_on` (`only_skills`), så att typade förlopp inte påverkas.
Aktivering i E ändras inte av detta förslag.
