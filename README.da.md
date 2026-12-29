<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.it.md">Italiano</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.pt.md">Português</a> · <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.sv.md">Svenska</a> · <b>Dansk</b> · <a href="README.nb.md">Norsk</a> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS til Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Version](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![Licens](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Brugerdefineret integration til at overvåge en **ASUSTOR**-NAS (ADM) fra Home Assistant via **SNMP** (ADM har ingen dokumenteret offentlig API). Alt foregår lokalt, uden cloud.

[![Åbn repositoriet i HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Funktioner

| Kategori | Sensorer |
|---|---|
| System | CPU-forbrug (samlet og pr. kerne), hukommelse (forbrug, total, tilgængelig), swap, belastning (1/5/15 min), oppetid, CPU-model, ADM-opdateringsstatus, tidszone, klokkeslæt |
| Hardware | CPU- og systemtemperatur, blæserhastighed |
| Volumener | Forbrug (%), ledig/brugt/samlet plads, status, RAID-niveau, filsystem |
| Diske | Temperatur, S.M.A.R.T.-helbred, status, størrelse; model og type som attributter |
| Netværk | For `eth*` / `bond*`: modtagne/sendte bytes, **modtage-/sendehastighed (Mbit/s)**, linkstatus, hastighed; NAS'ens IPv4/IPv6- og MAC-adresser |
| Disk-I/O | Læste/skrevne bytes pr. disk, hvis NAS'en udstiller UCD-DISKIO |
| UPS | Status, batteriniveau, resterende driftstid, tærskel for lavt batteri, indgangsspænding, følsomhed — kun hvis en UPS er tilsluttet |
| Enhed | Model, ADM-version, BIOS-version, serienummer |

### Enheder

Entiteterne er grupperet efter enhed i Home Assistant:

- **NAS**: system, CPU, hukommelse, temperaturer, blæsere, netværk (adresser) og entiteten til **ADM-firmwareopdatering**
- **Én enhed pr. disk** (`Disk0`, `Disk1`…): temperatur, S.M.A.R.T.-helbred, status, størrelse
- **Én enhed pr. volumen** (`Volume 1`…): forbrug, plads, status, RAID, filsystem
- **Én enhed pr. netværksinterface** (`eth0`, `eth1`, `bond0`…): akkumuleret trafik, link, hastighed
- **Én UPS-enhed**, hvis en UPS er tilsluttet

### Binære sensorer

Praktiske til automatiseringer og notifikationer:

| Enhed | Sensor | Til når… |
|---|---|---|
| Disk | **Problem** | S.M.A.R.T.-helbred `Risky`/`Dangerous`/`Bad`, eller status `Abnormal` |
| Volumen | **Problem** | status `Degraded`, `Failed` eller `Inactive` (en igangværende gensynkronisering tæller ikke) |
| Interface | **Forbundet** | netværkslinket er oppe |
| UPS | **På batteri**, **Lavt batteri** | UPS'en melder `OB` / `LB` |

Hver underordnet enhed er knyttet til NAS'en („via NAS'en”).

### ADM-opdatering

Entiteten `update` viser, om en ny ADM-version er tilgængelig (som NAS'en melder via SNMP). Selve installationen foretages stadig i ADM: integrationen læser kun.

Nogle diagnosesensorer (MAC-adresse, tidszone, diskstørrelse osv.) er deaktiveret som standard: aktivér dem i entitetens indstillinger.

Volumener, diske og interfaces registreres automatisk.

<a name="requirements"></a>
## Krav: aktivér SNMP på NAS'en

Integrationen læser NAS'en via SNMP, en tjeneste der er **slået fra som standard** i ADM. Sådan slår du den til:

1. Åbn **ADM** i browseren, og log ind med en administratorkonto.
2. Gå til **Tjenester** → **SNMP**.
3. Markér **Aktivér SNMP-tjeneste**.
4. Vælg, hvordan Home Assistant skal godkende sig (du kan markere begge):
   - **SNMP Service V1 / SNMP V2**: angiv et **Community** (`public` som standard; en egen værdi er bedre). Den enkleste mulighed.
   - **SNMP Service V3**: angiv et **Brugernavn** og en **Adgangskode** (mindst 8 tegn), og bekræft adgangskoden. Mere sikkert, se [SNMP v2c eller v3](#snmp-version).
5. Lad *Trap-niveau* og *Trap-adresse* være som de er: de sender alarmer til en overvågningsserver, ikke til Home Assistant.
6. Klik på **Anvend**. ADM bekræfter, når tjenesten er startet.

Hvis **ADM's firewall** er slået til (*Indstillinger* → *Sikkerhed* → *Firewall*), skal du tillade **UDP-port 161** fra Home Assistants IP-adresse.

> For at begrænse eksponeringen bør du bruge et eget community (eller SNMP v3) og begrænse adgangen til Home Assistants IP-adresse.

<a name="snmp-version"></a>
### SNMP v2c eller v3

- **v2c**: et community (sendes i klartekst på netværket). Enkelt, passer til et betroet lokalt netværk.
- **v3**: et brugernavn og en adgangskode, med godkendelse og kryptering.

**Med ADM**, der kun beder om et **brugernavn** og en **adgangskode**, skal du blot indtaste de to værdier i Home Assistant: protokollerne **registreres automatisk**. Integrationen prøver de almindelige kombinationer (godkendelse SHA eller MD5; kryptering AES, DES eller ingen) med den adgangskode og beholder den, din NAS accepterer. Krypteringen genbruger adgangskoden.

Med *Avancerede indstillinger* (foldet sammen som standard) kan du gennemtvinge protokollerne (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) eller en separat krypteringsadgangskode, til en anden SNMP v3-agent.

Hvis v3-loginoplysningerne senere afvises, tilbyder Home Assistant at du indtaster dem igen (gengodkendelse). Med v2c ligner et forkert community en slukket NAS: gengodkendelse er ikke mulig.

## Installation

### Via HACS (anbefalet)

1. Klik på knappen ovenfor, eller: HACS → ⋮ → **Brugerdefinerede repositorier** → tilføj `https://github.com/aubierr/ha-asustor` med typen **Integration**.
2. Download **ASUSTOR NAS**, og genstart Home Assistant.

### Manuelt

Kopiér `custom_components/asustor` til mappen `config/custom_components/` i Home Assistant, og genstart.

## Konfiguration

[![Opsæt integrationen.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

På samme netværk **finder Home Assistant normalt selv NAS'en**: vælg **Tilføj** på den fundne enhed. En ændret IP-adresse følges derefter automatisk, og enhedens side har et link til ADM. Hvis en anden NAS svarer på den angivne adresse, vises en advarsel under **Indstillinger → Reparationer**.

Eller: **Indstillinger → Enheder og tjenester → Tilføj integration → ASUSTOR NAS**, og udfyld:

1. **Vært** (NAS'ens IP, f.eks. `192.168.10.18`), **port** (`161`) og **SNMP-version**:
   - **v2c** → det **community**, der er angivet i ADM (`public` som standard);
   - **v3** → det **brugernavn** og den **adgangskode**, der er angivet i ADM.

Data opdateres hvert 60. sekund.

### Automatisk oprydning

Hvis et volumen, et interface eller en UPS forsvinder fra NAS'en (3 aflæsninger i træk), fjernes den tilhørende enhed. En **tom** disk- eller volumentabel (mislykket aflæsning) fjerner aldrig noget. Du kan også selv slette en enhed, der ikke længere findes, fra dens side.

En **disk**, der forsvinder, kan være defekt: dens enhed bevares, og der vises en advarsel under **Indstillinger → Reparationer**, indtil disken kommer tilbage, eller du sletter enheden.

## Indstillinger og omkonfiguration

- **Indstillinger** (⚙ på integrationen): opdateringsinterval (10 s til 1 t, 60 s som standard) og netværksinterfaces, der skal følges. Når du gemmer, genindlæses integrationen.
- **Omkonfigurer** (⋮ → *Omkonfigurer*): skift IP-adresse, port, SNMP-version (v2c ↔ v3) eller loginoplysninger uden at fjerne integrationen.

## Diagnosticering

På enhedens side: ⋮ → **Download diagnosticering**. Filen indeholder de aflæste data og et dump af ASUSTOR-MIB'en; IP-adresse, community, serienummer, MAC-/IP-adresser, tidszone og ASUSTOR-ID skjules. Vedhæft den til et issue for at få understøttelse af en anden model.

## Sprog

Brugerflade og entitetsnavne er oversat til: English, Français, Deutsch, Español, Italiano, Português (PT og BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

En oversættelse, der skal rettes? Filerne ligger i `custom_components/asustor/translations/` (og denne README i `README.<sprog>.md`): en pull request er nok.

## Kompatibilitet

Testet på en **AS5202T** (ADM 5.1.4) med MIB-filerne fra den NAS. ASUSTOR-OID'er (`1.3.6.1.4.1.44738`) kan variere fra model til model: manglende sensorer springes blot over. UPS-sensorerne følger den officielle MIB, men har ikke kunnet testes med en rigtig UPS. Sådan tjekker du en model:

```bash
snmpwalk -v2c -c public <nas-ip> 1.3.6.1.4.1.44738
```

MIB-filen kan downloades i ADM (Tjenester → SNMP).

## Fejlfinding

- **Kan ikke oprette forbindelse**: tjek, at SNMP er aktiveret i ADM (se [Krav](#requirements)), community eller v3-bruger, og at UDP-port 161 kan nås fra Home Assistant (ADM's firewall, VLAN).
- **„Ugyldige loginoplysninger” med v3**: tjek brugernavn og adgangskode i ADM (mindst 8 tegn). Da protokollerne registreres automatisk, skyldes denne meddelelse kun forkerte loginoplysninger.
- **Formularteksterne er på engelsk eller forældede**: genstart Home Assistant efter opdateringen, og genindlæs siden (Ctrl+F5).
- **Manglende sensor**: din model udstiller måske ikke det tilsvarende OID (se Kompatibilitet).
- **CPU-forbruget afviger fra ADM**: den samlede sensor viser gennemsnittet siden forrige aflæsning, mens ADM viser en næsten øjeblikkelig værdi. Sammenlign den med tendensen i ADM's graf.

## Bidrag

Issues og pull requests er velkomne, især `snmpwalk`-output (eller diagnosticeringsfilen) fra andre modeller.

### Kør testene

Testene afspiller optagede SNMP-svar fra en AS5202T (`tests/fixtures/as5202t.json`, private data erstattet): der kræves ingen NAS.

```bash
pip install -r requirements_test.txt
pytest
```

De dækker SNMP-aflæsning (v2c og v3), enheder og entiteter, binære sensorer, gennemløb, oprydning af enheder, konfigurationsforløb (tilføjelse, omkonfiguration, gengodkendelse, indstillinger), diagnosticering og konsistensen af de 23 oversættelser. GitHub Actions kører dem ved hvert push sammen med `hassfest` og HACS-valideringen.

> Home Assistant kører ikke direkte på Windows: brug Linux, macOS eller WSL til at køre testene.

## Licens

Version 0.1.7 — udgivet under [MIT](LICENSE)-licensen © 2026 Kévin Aubier.

> ASUSTOR og logoet er varemærker tilhørende deres ejer (ASUSTOR Inc.). Dette projekt er uafhængigt og hverken tilknyttet eller godkendt af ASUSTOR; logoet bruges kun til at identificere kompatible NAS-enheder.
