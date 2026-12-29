<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.it.md">Italiano</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.pt.md">Português</a> · <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.sv.md">Svenska</a> · <a href="README.da.md">Dansk</a> · <b>Norsk</b> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS for Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Versjon](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![Lisens](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Tilpasset integrasjon for å overvåke en **ASUSTOR**-NAS (ADM) fra Home Assistant via **SNMP** (ADM har ikke noe dokumentert offentlig API). Alt skjer lokalt, uten sky.

[![Åpne repositoriet i HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Funksjoner

| Kategori | Sensorer |
|---|---|
| System | CPU-bruk (totalt og per kjerne), minne (bruk, totalt, tilgjengelig), swap, last (1/5/15 min), oppetid, CPU-modell, ADM-oppdateringsstatus, tidssone, klokkeslett |
| Maskinvare | CPU- og systemtemperatur, viftehastighet |
| Volumer | Bruk (%), ledig/brukt/total plass, status, RAID-nivå, filsystem |
| Disker | Temperatur, S.M.A.R.T.-helse, status, størrelse; modell og type som attributter |
| Nettverk | For `eth*` / `bond*`: mottatte/sendte byte, **mottaks-/sendehastighet (Mbit/s)**, lenkestatus, hastighet; NAS-ens IPv4/IPv6- og MAC-adresser |
| Disk-I/O | Leste/skrevne byte per disk, hvis NAS-en eksponerer UCD-DISKIO |
| UPS | Status, batterinivå, gjenværende driftstid, terskel for lavt batteri, inngangsspenning, følsomhet — bare hvis en UPS er tilkoblet |
| Enhet | Modell, ADM-versjon, BIOS-versjon, serienummer |

### Enheter

Entitetene er gruppert per enhet i Home Assistant:

- **NAS**: system, CPU, minne, temperaturer, vifter, nettverk (adresser) og entiteten for **ADM-fastvareoppdatering**
- **Én enhet per disk** (`Disk0`, `Disk1`…): temperatur, S.M.A.R.T.-helse, status, størrelse
- **Én enhet per volum** (`Volume 1`…): bruk, plass, status, RAID, filsystem
- **Én enhet per nettverksgrensesnitt** (`eth0`, `eth1`, `bond0`…): akkumulert trafikk, lenke, hastighet
- **Én UPS-enhet**, hvis en UPS er tilkoblet

### Binære sensorer

Nyttige for automasjoner og varsler:

| Enhet | Sensor | På når… |
|---|---|---|
| Disk | **Problem** | S.M.A.R.T.-helse `Risky`/`Dangerous`/`Bad`, eller status `Abnormal` |
| Volum | **Problem** | status `Degraded`, `Failed` eller `Inactive` (en pågående resynkronisering teller ikke) |
| Grensesnitt | **Tilkoblet** | nettverkslenken er oppe |
| UPS | **På batteri**, **Lavt batteri** | UPS-en melder `OB` / `LB` |

Hver underordnet enhet er knyttet til NAS-en («via NAS-en»).

### ADM-oppdatering

Entiteten `update` viser om en ny ADM-versjon er tilgjengelig (slik NAS-en melder via SNMP). Selve installasjonen gjøres fortsatt i ADM: integrasjonen leser bare.

Noen diagnosesensorer (MAC-adresse, tidssone, diskstørrelse osv.) er deaktivert som standard: aktiver dem i innstillingene for entiteten.

Volumer, disker og grensesnitt oppdages automatisk.

<a name="requirements"></a>
## Krav: aktiver SNMP på NAS-en

Integrasjonen leser NAS-en via SNMP, en tjeneste som er **slått av som standard** i ADM. Slik slår du den på:

1. Åpne **ADM** i nettleseren og logg inn med en administratorkonto.
2. Gå til **Tjenester** → **SNMP**.
3. Kryss av for **Aktiver SNMP-tjeneste**.
4. Velg hvordan Home Assistant skal autentisere seg (du kan krysse av for begge):
   - **SNMP Service V1 / SNMP V2**: skriv inn et **Community** (`public` som standard; en egen verdi er bedre). Det enkleste alternativet.
   - **SNMP Service V3**: skriv inn et **Brukernavn** og et **Passord** (minst 8 tegn), og bekreft passordet. Sikrere, se [SNMP v2c eller v3](#snmp-version).
5. La *Trap-nivå* og *Trap-adresse* være som de er: de sender varsler til en overvåkingsserver, ikke til Home Assistant.
6. Klikk på **Bruk**. ADM bekrefter når tjenesten har startet.

Hvis **ADM-brannmuren** er slått på (*Innstillinger* → *Sikkerhet* → *Brannmur*), må du tillate **UDP-port 161** fra IP-adressen til Home Assistant.

> For å begrense eksponeringen bør du bruke et eget community (eller SNMP v3) og begrense tilgangen til IP-adressen til Home Assistant.

<a name="snmp-version"></a>
### SNMP v2c eller v3

- **v2c**: et community (sendes i klartekst på nettverket). Enkelt, passer for et betrodd lokalt nettverk.
- **v3**: et brukernavn og et passord, med autentisering og kryptering.

**Med ADM**, som bare ber om et **brukernavn** og et **passord**, holder det å skrive inn disse to verdiene i Home Assistant: protokollene **oppdages automatisk**. Integrasjonen prøver de vanlige kombinasjonene (autentisering SHA eller MD5; kryptering AES, DES eller ingen) med det passordet og beholder den som NAS-en din godtar. Krypteringen gjenbruker passordet.

Med *Avanserte alternativer* (skjult som standard) kan du tvinge protokollene (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) eller et eget krypteringspassord, for en annen SNMP v3-agent.

Hvis v3-påloggingen senere avvises, tilbyr Home Assistant å skrive den inn på nytt (ny autentisering). Med v2c ser et feil community ut som en avslått NAS: ny autentisering er ikke mulig.

## Installasjon

### Via HACS (anbefalt)

1. Klikk på knappen over, eller: HACS → ⋮ → **Egendefinerte repositorier** → legg til `https://github.com/aubierr/ha-asustor` med typen **Integrasjon**.
2. Last ned **ASUSTOR NAS** og start Home Assistant på nytt.

### Manuelt

Kopier `custom_components/asustor` til mappen `config/custom_components/` i Home Assistant, og start på nytt.

## Konfigurasjon

[![Sett opp integrasjonen.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

På samme nettverk **finner Home Assistant vanligvis NAS-en selv**: velg **Legg til** på enheten som ble funnet. En endret IP-adresse følges deretter automatisk, og siden til enheten har en lenke til ADM. Hvis en annen NAS svarer på den angitte adressen, vises et varsel under **Innstillinger → Reparasjoner**.

Eller: **Innstillinger → Enheter og tjenester → Legg til integrasjon → ASUSTOR NAS**, og fyll ut:

1. **Vert** (IP-en til NAS-en, f.eks. `192.168.10.18`), **port** (`161`) og **SNMP-versjon**:
   - **v2c** → **community** som er satt i ADM (`public` som standard);
   - **v3** → **brukernavnet** og **passordet** som er satt i ADM.

Dataene oppdateres hvert 60. sekund.

### Automatisk opprydding

Hvis et volum, et grensesnitt eller en UPS forsvinner fra NAS-en (3 avlesninger på rad), fjernes enheten. En **tom** disk- eller volumtabell (mislykket avlesning) fjerner aldri noe. Du kan også slette en enhet som ikke lenger finnes manuelt, fra siden til enheten.

En **disk** som forsvinner, kan ha sviktet: enheten beholdes, og et varsel vises under **Innstillinger → Reparasjoner** til disken kommer tilbake eller du sletter enheten.

## Alternativer og rekonfigurering

- **Alternativer** (⚙ på integrasjonen): oppdateringsintervall (10 s til 1 t, 60 s som standard) og nettverksgrensesnitt som skal følges. Lagring laster integrasjonen inn på nytt.
- **Konfigurer på nytt** (⋮ → *Konfigurer på nytt*): endre IP-adresse, port, SNMP-versjon (v2c ↔ v3) eller pålogging uten å fjerne integrasjonen.

## Diagnostikk

På enhetssiden: ⋮ → **Last ned diagnostikk**. Filen inneholder de avleste dataene og en dump av ASUSTOR-MIB-en; IP-adresse, community, serienummer, MAC-/IP-adresser, tidssone og ASUSTOR-ID skjules. Legg den ved et issue for å få støtte for en annen modell.

## Språk

Grensesnitt og entitetsnavn er oversatt til: English, Français, Deutsch, Español, Italiano, Português (PT og BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

En oversettelse som må rettes? Filene ligger i `custom_components/asustor/translations/` (og denne README-en i `README.<språk>.md`): en pull request er nok.

## Kompatibilitet

Testet på en **AS5202T** (ADM 5.1.4), med MIB-filene fra den NAS-en. ASUSTOR-OID-er (`1.3.6.1.4.1.44738`) kan variere mellom modeller: manglende sensorer hoppes ganske enkelt over. UPS-sensorene følger den offisielle MIB-en, men har ikke kunnet testes med en ekte UPS. Slik sjekker du en modell:

```bash
snmpwalk -v2c -c public <nas-ip> 1.3.6.1.4.1.44738
```

MIB-filen kan lastes ned i ADM (Tjenester → SNMP).

## Feilsøking

- **Kan ikke koble til**: sjekk at SNMP er aktivert i ADM (se [Krav](#requirements)), community eller v3-bruker, og at UDP-port 161 kan nås fra Home Assistant (ADM-brannmur, VLAN).
- **«Ugyldig pålogging» med v3**: sjekk brukernavnet og passordet i ADM (minst 8 tegn). Siden protokollene oppdages automatisk, skyldes denne meldingen bare feil pålogging.
- **Skjematekstene er på engelsk eller utdaterte**: start Home Assistant på nytt etter oppdateringen, og last inn siden på nytt (Ctrl+F5).
- **Manglende sensor**: modellen din eksponerer kanskje ikke tilsvarende OID (se Kompatibilitet).
- **CPU-bruken avviker fra ADM**: den samlede sensoren viser gjennomsnittet siden forrige avlesning, mens ADM viser en nesten øyeblikkelig verdi. Sammenlign den med trenden i ADM-grafen.

## Bidra

Issues og pull requests er velkomne, særlig `snmpwalk`-utdata (eller diagnostikkfilen) fra andre modeller.

### Kjøre testene

Testene spiller av innspilte SNMP-svar fra en AS5202T (`tests/fixtures/as5202t.json`, private data erstattet): det trengs ingen NAS.

```bash
pip install -r requirements_test.txt
pytest
```

De dekker SNMP-avlesning (v2c og v3), enheter og entiteter, binære sensorer, gjennomstrømning, opprydding av enheter, konfigurasjonsflyter (oppsett, rekonfigurering, ny autentisering, alternativer), diagnostikk og konsistensen i de 23 oversettelsene. GitHub Actions kjører dem ved hver push, sammen med `hassfest` og HACS-valideringen.

> Home Assistant kjører ikke direkte på Windows: bruk Linux, macOS eller WSL for å kjøre testene.

## Lisens

Versjon 0.1.7 — utgitt under [MIT](LICENSE)-lisensen © 2026 Kévin Aubier.

> ASUSTOR og logoen er varemerker som tilhører eieren (ASUSTOR Inc.). Dette prosjektet er uavhengig og er verken tilknyttet eller godkjent av ASUSTOR; logoen brukes bare for å identifisere kompatible NAS-enheter.
