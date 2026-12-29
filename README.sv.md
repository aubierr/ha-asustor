<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.it.md">Italiano</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.pt.md">Português</a> · <a href="README.pt-BR.md">Português (Brasil)</a> · <b>Svenska</b> · <a href="README.da.md">Dansk</a> · <a href="README.nb.md">Norsk</a> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS för Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Version](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![Licens](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Anpassad integration för att övervaka en **ASUSTOR**-NAS (ADM) från Home Assistant via **SNMP** (ADM har inget dokumenterat publikt API). Allt sker lokalt, utan moln.

[![Öppna repot i HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Funktioner

| Kategori | Sensorer |
|---|---|
| System | CPU-användning (totalt och per kärna), minne (användning, totalt, tillgängligt), swap, last (1/5/15 min), drifttid, CPU-modell, ADM-uppdateringsstatus, tidszon, tid |
| Hårdvara | CPU- och systemtemperatur, fläkthastighet |
| Volymer | Användning (%), ledigt/använt/totalt utrymme, status, RAID-nivå, filsystem |
| Diskar | Temperatur, S.M.A.R.T.-hälsa, status, storlek; modell och typ som attribut |
| Nätverk | För `eth*` / `bond*`: mottagna/skickade byte, **mottagnings-/sändningshastighet (Mbit/s)**, länkstatus, hastighet; NAS:ens IPv4/IPv6- och MAC-adresser |
| Disk-I/O | Lästa/skrivna byte per disk, om NAS:en exponerar UCD-DISKIO |
| UPS | Status, batteriladdning, återstående drifttid, tröskel för låg batterinivå, inspänning, känslighet — endast om en UPS är ansluten |
| Enhet | Modell, ADM-version, BIOS-version, serienummer |

### Enheter

Entiteterna grupperas per enhet i Home Assistant:

- **NAS**: system, CPU, minne, temperaturer, fläktar, nätverk (adresser) och entiteten för **ADM-firmwareuppdatering**
- **En enhet per disk** (`Disk0`, `Disk1`…): temperatur, S.M.A.R.T.-hälsa, status, storlek
- **En enhet per volym** (`Volume 1`…): användning, utrymme, status, RAID, filsystem
- **En enhet per nätverksgränssnitt** (`eth0`, `eth1`, `bond0`…): ackumulerad trafik, länk, hastighet
- **En UPS-enhet**, om en UPS är ansluten

### Binära sensorer

Praktiska för automationer och aviseringar:

| Enhet | Sensor | På när… |
|---|---|---|
| Disk | **Problem** | S.M.A.R.T.-hälsa `Risky`/`Dangerous`/`Bad`, eller status `Abnormal` |
| Volym | **Problem** | status `Degraded`, `Failed` eller `Inactive` (en pågående omsynkronisering räknas inte) |
| Gränssnitt | **Ansluten** | nätverkslänken är uppe |
| UPS | **På batteri**, **Låg batterinivå** | UPS:en rapporterar `OB` / `LB` |

Varje underordnad enhet är kopplad till NAS:en (”via NAS:en”).

### ADM-uppdatering

Entiteten `update` visar om en ny ADM-version finns tillgänglig (enligt vad NAS:en rapporterar via SNMP). Själva installationen görs fortfarande i ADM: integrationen läser bara.

Vissa diagnostiksensorer (MAC-adress, tidszon, diskstorlek osv.) är inaktiverade som standard: aktivera dem i entitetens inställningar.

Volymer, diskar och gränssnitt upptäcks automatiskt.

<a name="requirements"></a>
## Krav: aktivera SNMP på NAS:en

Integrationen läser NAS:en via SNMP, en tjänst som är **avstängd som standard** i ADM. Så här aktiverar du den:

1. Öppna **ADM** i webbläsaren och logga in med ett administratörskonto.
2. Gå till **Tjänster** → **SNMP**.
3. Markera **Aktivera SNMP-tjänst**.
4. Välj hur Home Assistant ska autentisera sig (du kan markera båda):
   - **SNMP Service V1 / SNMP V2**: ange en **Community** (`public` som standard; ett eget värde är bättre). Det enklaste alternativet.
   - **SNMP Service V3**: ange ett **Användarnamn** och ett **Lösenord** (minst 8 tecken) och bekräfta lösenordet. Säkrare, se [SNMP v2c eller v3](#snmp-version).
5. Låt *Trap-nivå* och *Trap-adress* vara som de är: de skickar larm till en övervakningsserver, inte till Home Assistant.
6. Klicka på **Verkställ**. ADM bekräftar när tjänsten har startat.

Om **ADM:s brandvägg** är aktiv (*Inställningar* → *Säkerhet* → *Brandvägg*), tillåt **UDP-port 161** från Home Assistants IP-adress.

> För att minska exponeringen, använd en egen community (eller SNMP v3) och begränsa åtkomsten till Home Assistants IP-adress.

<a name="snmp-version"></a>
### SNMP v2c eller v3

- **v2c**: en community (skickas i klartext på nätverket). Enkelt, passar ett betrott lokalt nätverk.
- **v3**: ett användarnamn och ett lösenord, med autentisering och kryptering.

**Med ADM**, som bara frågar efter ett **användarnamn** och ett **lösenord**, räcker det att ange de två värdena i Home Assistant: protokollen **identifieras automatiskt**. Integrationen provar de vanliga kombinationerna (autentisering SHA eller MD5; kryptering AES, DES eller ingen) med det lösenordet och behåller den som din NAS accepterar. Krypteringen återanvänder lösenordet.

Med *Avancerade alternativ* (hopfällda som standard) kan du tvinga fram protokollen (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) eller ett separat krypteringslösenord, för en annan SNMP v3-agent.

Om v3-uppgifterna senare avvisas erbjuder Home Assistant att du anger dem igen (omautentisering). Med v2c ser en felaktig community ut som en avstängd NAS: omautentisering är inte möjlig.

## Installation

### Via HACS (rekommenderas)

1. Klicka på knappen ovan, eller: HACS → ⋮ → **Anpassade repon** → lägg till `https://github.com/aubierr/ha-asustor` med typen **Integration**.
2. Ladda ner **ASUSTOR NAS** och starta om Home Assistant.

### Manuellt

Kopiera `custom_components/asustor` till mappen `config/custom_components/` i Home Assistant och starta sedan om.

## Konfiguration

[![Konfigurera integrationen.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

På samma nätverk **hittar Home Assistant normalt NAS:en själv**: välj **Lägg till** på den upptäckta enheten. En ändrad IP-adress följs sedan automatiskt och enhetens sida har en länk till ADM. Om en annan NAS svarar på den inställda adressen visas en varning under **Inställningar → Reparationer**.

Eller: **Inställningar → Enheter och tjänster → Lägg till integration → ASUSTOR NAS**, och fyll i:

1. **Värd** (NAS:ens IP, t.ex. `192.168.10.18`), **port** (`161`) och **SNMP-version**:
   - **v2c** → den **community** som angetts i ADM (`public` som standard);
   - **v3** → det **användarnamn** och **lösenord** som angetts i ADM.

Data uppdateras var 60:e sekund.

### Automatisk städning

Om en volym, ett gränssnitt eller en UPS försvinner från NAS:en (3 avläsningar i rad) tas dess enhet bort. En **tom** disk- eller volymtabell (misslyckad avläsning) tar aldrig bort något. Du kan också ta bort en enhet som inte längre finns manuellt, från dess sida.

En **disk** som försvinner kan ha gått sönder: dess enhet behålls och en varning visas under **Inställningar → Reparationer** tills disken kommer tillbaka eller du tar bort enheten.

## Alternativ och omkonfiguration

- **Alternativ** (⚙ på integrationen): uppdateringsintervall (10 s till 1 h, 60 s som standard) och vilka nätverksgränssnitt som ska följas. Att spara laddar om integrationen.
- **Konfigurera om** (⋮ → *Konfigurera om*): ändra IP-adress, port, SNMP-version (v2c ↔ v3) eller inloggningsuppgifter utan att ta bort integrationen.

## Diagnostik

På enhetens sida: ⋮ → **Ladda ner diagnostik**. Filen innehåller de avlästa uppgifterna och en dump av ASUSTOR-MIB:en; IP-adress, community, serienummer, MAC-/IP-adresser, tidszon och ASUSTOR-ID maskeras. Bifoga den till ett issue för att få stöd för en annan modell.

## Språk

Gränssnitt och entitetsnamn är översatta till: English, Français, Deutsch, Español, Italiano, Português (PT och BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

En översättning som behöver rättas? Filerna finns i `custom_components/asustor/translations/` (och denna README i `README.<språk>.md`): en pull request räcker.

## Kompatibilitet

Testad på en **AS5202T** (ADM 5.1.4), med MIB-filerna från den NAS:en. ASUSTOR-OID:er (`1.3.6.1.4.1.44738`) kan skilja sig mellan modeller: saknade sensorer hoppas helt enkelt över. UPS-sensorerna följer den officiella MIB:en men har inte kunnat testas med en riktig UPS. Så kontrollerar du en modell:

```bash
snmpwalk -v2c -c public <nas-ip> 1.3.6.1.4.1.44738
```

MIB-filen kan laddas ner i ADM (Tjänster → SNMP).

## Felsökning

- **Kan inte ansluta**: kontrollera att SNMP är aktiverat i ADM (se [Krav](#requirements)), community eller v3-användare, och att UDP-port 161 nås från Home Assistant (ADM:s brandvägg, VLAN).
- **”Ogiltiga inloggningsuppgifter” med v3**: kontrollera användarnamnet och lösenordet i ADM (minst 8 tecken). Eftersom protokollen identifieras automatiskt orsakas meddelandet bara av felaktiga uppgifter.
- **Formulärtexterna är på engelska eller inaktuella**: starta om Home Assistant efter uppdateringen och ladda om sidan (Ctrl+F5).
- **Sensor saknas**: din modell exponerar kanske inte motsvarande OID (se Kompatibilitet).
- **CPU-användningen skiljer sig från ADM**: den övergripande sensorn visar medelvärdet sedan föregående avläsning, medan ADM visar ett nästan momentant värde. Jämför den med trenden i ADM:s diagram.

## Bidra

Issues och pull requests är välkomna, särskilt `snmpwalk`-utdata (eller diagnostikfilen) från andra modeller.

### Köra testerna

Testerna spelar upp inspelade SNMP-svar från en AS5202T (`tests/fixtures/as5202t.json`, privata uppgifter ersatta): ingen NAS behövs.

```bash
pip install -r requirements_test.txt
pytest
```

De täcker SNMP-avläsning (v2c och v3), enheter och entiteter, binära sensorer, genomströmning, städning av enheter, konfigurationsflöden (tillägg, omkonfiguration, omautentisering, alternativ), diagnostik och konsekvensen i de 23 översättningarna. GitHub Actions kör dem vid varje push, tillsammans med `hassfest` och HACS-valideringen.

> Home Assistant körs inte direkt på Windows: använd Linux, macOS eller WSL för att köra testerna.

## Licens

Version 0.1.7 — släppt under [MIT](LICENSE)-licensen © 2026 Kévin Aubier.

> ASUSTOR och dess logotyp är varumärken som tillhör sin ägare (ASUSTOR Inc.). Detta projekt är fristående och är varken knutet till eller godkänt av ASUSTOR; logotypen används endast för att identifiera kompatibla NAS-enheter.
