<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.it.md">Italiano</a> · <b>Nederlands</b> · <a href="README.pl.md">Polski</a> · <a href="README.pt.md">Português</a> · <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.sv.md">Svenska</a> · <a href="README.da.md">Dansk</a> · <a href="README.nb.md">Norsk</a> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS voor Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Versie](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![Licentie](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Aangepaste integratie om een **ASUSTOR**-NAS (ADM) vanuit Home Assistant te monitoren via **SNMP** (ADM heeft geen gedocumenteerde openbare API). Alles blijft lokaal, zonder cloud.

[![Open de repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Functies

| Categorie | Sensoren |
|---|---|
| Systeem | CPU-gebruik (totaal en per kern), geheugen (gebruik, totaal, beschikbaar), swap, belasting (1/5/15 min), uptime, CPU-model, ADM-updatestatus, tijdzone, tijd |
| Hardware | CPU- en systeemtemperatuur, ventilatorsnelheid |
| Volumes | Gebruik (%), vrije/gebruikte/totale ruimte, status, RAID-niveau, bestandssysteem |
| Schijven | Temperatuur, S.M.A.R.T.-gezondheid, status, grootte; model en type als attributen |
| Netwerk | Voor `eth*` / `bond*`: ontvangen/verzonden bytes, **ontvangst-/verzenddoorvoer (Mbit/s)**, linkstatus, snelheid; IPv4/IPv6- en MAC-adressen van de NAS |
| Schijf-I/O | Gelezen/geschreven bytes per schijf, als de NAS UCD-DISKIO beschikbaar stelt |
| UPS | Status, batterijlading, resterende looptijd, drempel voor lage batterij, ingangsspanning, gevoeligheid — alleen als er een UPS is aangesloten |
| Apparaat | Model, ADM-versie, BIOS-versie, serienummer |

### Apparaten

De entiteiten zijn in Home Assistant per apparaat gegroepeerd:

- **NAS**: systeem, CPU, geheugen, temperaturen, ventilatoren, netwerk (adressen) en de entiteit voor de **ADM-firmware-update**
- **Eén apparaat per schijf** (`Disk0`, `Disk1`…): temperatuur, S.M.A.R.T.-gezondheid, status, grootte
- **Eén apparaat per volume** (`Volume 1`…): gebruik, ruimte, status, RAID, bestandssysteem
- **Eén apparaat per netwerkinterface** (`eth0`, `eth1`, `bond0`…): cumulatief verkeer, link, snelheid
- **Eén UPS-apparaat**, als er een UPS is aangesloten

### Binaire sensoren

Handig voor automatiseringen en meldingen:

| Apparaat | Sensor | Aan wanneer… |
|---|---|---|
| Schijf | **Probleem** | S.M.A.R.T.-gezondheid `Risky`/`Dangerous`/`Bad`, of status `Abnormal` |
| Volume | **Probleem** | status `Degraded`, `Failed` of `Inactive` (een lopende hersynchronisatie telt niet mee) |
| Interface | **Verbonden** | de netwerklink is actief |
| UPS | **Op batterij**, **Batterij bijna leeg** | de UPS meldt `OB` / `LB` |

Elk onderliggend apparaat is gekoppeld aan de NAS („via de NAS”).

### ADM-update

De `update`-entiteit geeft aan of er een nieuwe ADM-versie beschikbaar is (zoals gemeld door de NAS via SNMP). Installeren gebeurt nog steeds in ADM: de integratie leest alleen.

Sommige diagnostische sensoren (MAC-adres, tijdzone, schijfgrootte, enz.) zijn standaard uitgeschakeld: schakel ze in via de instellingen van de entiteit.

Volumes, schijven en interfaces worden automatisch gedetecteerd.

<a name="requirements"></a>
## Vereisten: SNMP inschakelen op de NAS

De integratie leest de NAS uit via SNMP, een dienst die in ADM **standaard is uitgeschakeld**. Zo schakel je hem in:

1. Open **ADM** in je browser en meld je aan met een beheerdersaccount.
2. Ga naar **Services** → **SNMP**.
3. Vink **SNMP-service inschakelen** aan.
4. Kies hoe Home Assistant zich aanmeldt (je kunt beide aanvinken):
   - **SNMP Service V1 / SNMP V2**: vul een **Community** in (standaard `public`; een eigen waarde is beter). Dit is de eenvoudigste optie.
   - **SNMP Service V3**: vul een **Gebruikersnaam** en een **Wachtwoord** (minimaal 8 tekens) in en bevestig het wachtwoord. Veiliger, zie [SNMP v2c of v3](#snmp-version).
5. Laat *Trap-niveau* en *Trap-adres* ongewijzigd: die sturen waarschuwingen naar een monitoringserver, niet naar Home Assistant.
6. Klik op **Toepassen**. ADM bevestigt zodra de dienst is gestart.

Als de **ADM-firewall** actief is (*Instellingen* → *Beveiliging* → *Firewall*), sta dan **UDP-poort 161** toe vanaf het IP-adres van Home Assistant.

> Gebruik voor minder blootstelling een eigen community (of SNMP v3) en beperk de toegang tot het IP-adres van Home Assistant.

<a name="snmp-version"></a>
### SNMP v2c of v3

- **v2c**: een community (onversleuteld over het netwerk). Eenvoudig, geschikt voor een vertrouwd lokaal netwerk.
- **v3**: een gebruikersnaam en een wachtwoord, met authenticatie en versleuteling.

**Met ADM**, dat alleen om een **gebruikersnaam** en een **wachtwoord** vraagt, vul je die twee waarden gewoon in Home Assistant in: de protocollen worden **automatisch gedetecteerd**. De integratie probeert de gangbare combinaties (authenticatie SHA of MD5; versleuteling AES, DES of geen) met dat wachtwoord en houdt de combinatie aan die je NAS accepteert. Voor de versleuteling wordt hetzelfde wachtwoord gebruikt.

Met de *Geavanceerde opties* (standaard ingeklapt) kun je de protocollen (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) of een apart versleutelingswachtwoord afdwingen, voor een andere SNMP v3-agent.

Worden de v3-inloggegevens later geweigerd, dan biedt Home Assistant aan ze opnieuw in te voeren (herauthenticatie). Bij v2c lijkt een verkeerde community op een uitgeschakelde NAS: herauthenticatie is dan niet mogelijk.

## Installatie

### Via HACS (aanbevolen)

1. Klik op de knop hierboven, of: HACS → ⋮ → **Aangepaste repositories** → voeg `https://github.com/aubierr/ha-asustor` toe met het type **Integratie**.
2. Download **ASUSTOR NAS** en herstart Home Assistant.

### Handmatig

Kopieer `custom_components/asustor` naar de map `config/custom_components/` van Home Assistant en herstart.

## Configuratie

[![De integratie instellen.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

Op hetzelfde netwerk **vindt Home Assistant de NAS normaal gesproken vanzelf**: kies **Toevoegen** bij het gevonden apparaat. Een gewijzigd IP-adres wordt dan automatisch gevolgd en de apparaatpagina bevat een link naar ADM. Als een andere NAS op het ingestelde adres antwoordt, verschijnt er een melding onder **Instellingen → Reparaties**.

Of: **Instellingen → Apparaten & diensten → Integratie toevoegen → ASUSTOR NAS**, en vul in:

1. **Host** (het IP van de NAS, bijv. `192.168.10.18`), **poort** (`161`) en **SNMP-versie**:
   - **v2c** → de in ADM ingestelde **community** (standaard `public`);
   - **v3** → de in ADM ingestelde **gebruikersnaam** en het **wachtwoord**.

De gegevens worden elke 60 seconden vernieuwd.

### Automatisch opruimen

Verdwijnt een volume, interface of UPS van de NAS (3 opeenvolgende uitlezingen), dan wordt het bijbehorende apparaat verwijderd. Een **lege** schijf- of volumetabel (mislukte uitlezing) verwijdert nooit iets. Je kunt een apparaat dat niet meer bestaat ook handmatig verwijderen via de pagina ervan.

Een **schijf** die verdwijnt, is mogelijk defect: het apparaat blijft behouden en er verschijnt een melding onder **Instellingen → Reparaties**, totdat de schijf terugkomt of je het apparaat verwijdert.

## Opties en herconfiguratie

- **Opties** (⚙ bij de integratie): vernieuwingsinterval (10 s tot 1 uur, standaard 60 s) en te volgen netwerkinterfaces. Opslaan herlaadt de integratie.
- **Opnieuw configureren** (⋮ → *Opnieuw configureren*): wijzig het IP-adres, de poort, de SNMP-versie (v2c ↔ v3) of de inloggegevens zonder de integratie te verwijderen.

## Diagnostiek

Op de apparaatpagina: ⋮ → **Diagnostische gegevens downloaden**. Het bestand bevat de uitgelezen gegevens en een dump van de ASUSTOR-MIB; IP-adres, community, serienummer, MAC-/IP-adressen, tijdzone en ASUSTOR-ID worden afgeschermd. Voeg het toe aan een issue om een ander model te laten ondersteunen.

## Talen

Interface en entiteitsnamen zijn vertaald in: English, Français, Deutsch, Español, Italiano, Português (PT en BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

Een vertaling verbeteren? De bestanden staan in `custom_components/asustor/translations/` (en deze README in `README.<taal>.md`): een pull request is genoeg.

## Compatibiliteit

Getest op een **AS5202T** (ADM 5.1.4), met de MIB-bestanden van die NAS. ASUSTOR-OID's (`1.3.6.1.4.1.44738`) kunnen per model verschillen: ontbrekende sensoren worden gewoon overgeslagen. De UPS-sensoren volgen de officiële MIB, maar konden niet met een echte UPS worden getest. Een model controleren:

```bash
snmpwalk -v2c -c public <nas-ip> 1.3.6.1.4.1.44738
```

Het MIB-bestand kun je downloaden in ADM (Services → SNMP).

## Probleemoplossing

- **Kan geen verbinding maken**: controleer of SNMP in ADM is ingeschakeld (zie [Vereisten](#requirements)), de community of v3-gebruiker, en of UDP-poort 161 bereikbaar is vanaf Home Assistant (ADM-firewall, VLAN).
- **„Ongeldige inloggegevens” bij v3**: controleer de gebruikersnaam en het wachtwoord in ADM (minimaal 8 tekens). Omdat de protocollen automatisch worden gedetecteerd, ontstaat deze melding alleen door verkeerde inloggegevens.
- **Formulierteksten zijn in het Engels of verouderd**: herstart Home Assistant na de update en herlaad de pagina (Ctrl+F5).
- **Ontbrekende sensor**: je model stelt de bijbehorende OID mogelijk niet beschikbaar (zie Compatibiliteit).
- **CPU-gebruik wijkt af van ADM**: de totaalsensor toont het gemiddelde sinds de vorige uitlezing, terwijl ADM een vrijwel actuele waarde toont. Vergelijk hem met de trend in de grafiek van ADM.

## Bijdragen

Issues en pull requests zijn welkom, vooral `snmpwalk`-uitvoer (of het diagnostiekbestand) van andere modellen.

### Tests uitvoeren

De tests spelen opgenomen SNMP-antwoorden van een AS5202T af (`tests/fixtures/as5202t.json`, privégegevens vervangen): er is geen NAS nodig.

```bash
pip install -r requirements_test.txt
pytest
```

Ze dekken het uitlezen via SNMP (v2c en v3), apparaten en entiteiten, binaire sensoren, doorvoer, het opruimen van apparaten, configuratieflows (toevoegen, herconfiguratie, herauthenticatie, opties), diagnostiek en de consistentie van de 23 vertalingen. GitHub Actions voert ze bij elke push uit, samen met `hassfest` en de HACS-validatie.

> Home Assistant draait niet native op Windows: gebruik Linux, macOS of WSL om de tests uit te voeren.

## Licentie

Versie 0.1.7 — uitgebracht onder de [MIT](LICENSE)-licentie © 2026 Kévin Aubier.

> ASUSTOR en het logo zijn handelsmerken van de eigenaar (ASUSTOR Inc.). Dit project is onafhankelijk en niet verbonden aan of goedgekeurd door ASUSTOR; het logo wordt alleen gebruikt om compatibele NAS-apparaten aan te duiden.
