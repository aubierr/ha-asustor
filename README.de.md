<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <b>Deutsch</b> · <a href="README.es.md">Español</a> · <a href="README.it.md">Italiano</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.pt.md">Português</a> · <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.sv.md">Svenska</a> · <a href="README.da.md">Dansk</a> · <a href="README.nb.md">Norsk</a> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS für Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Version](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![Lizenz](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Benutzerdefinierte Integration zur Überwachung eines **ASUSTOR**-NAS (ADM) in Home Assistant über **SNMP** (ADM hat keine dokumentierte öffentliche API). Alles bleibt lokal, ohne Cloud.

[![Repository in HACS öffnen.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Funktionen

| Kategorie | Sensoren |
|---|---|
| System | CPU-Auslastung (gesamt und pro Kern), Arbeitsspeicher (Auslastung, gesamt, verfügbar), Swap, Last (1/5/15 min), Betriebszeit, CPU-Modell, ADM-Update-Status, Zeitzone, Uhrzeit |
| Hardware | CPU- und Systemtemperatur, Lüfterdrehzahl |
| Volumes | Belegung (%), freier/belegter/gesamter Speicher, Status, RAID-Level, Dateisystem |
| Festplatten | Temperatur, S.M.A.R.T.-Zustand, Status, Größe; Modell und Typ als Attribute |
| Netzwerk | Für `eth*` / `bond*`: empfangene/gesendete Bytes, **Empfangs-/Sendedurchsatz (Mbit/s)**, Verbindungsstatus, Geschwindigkeit; IPv4/IPv6- und MAC-Adressen des NAS |
| Festplatten-E/A | Gelesene/geschriebene Bytes pro Festplatte, sofern das NAS UCD-DISKIO bereitstellt |
| USV | Status, Akkuladung, Restlaufzeit, Schwelle für niedrigen Akkustand, Eingangsspannung, Empfindlichkeit — nur wenn eine USV angeschlossen ist |
| Gerät | Modell, ADM-Version, BIOS-Version, Seriennummer |

### Geräte

Die Entitäten sind in Home Assistant nach Geräten gruppiert:

- **NAS**: System, CPU, Arbeitsspeicher, Temperaturen, Lüfter, Netzwerk (Adressen) und die Entität für das **ADM-Firmware-Update**
- **Ein Gerät pro Festplatte** (`Disk0`, `Disk1`…): Temperatur, S.M.A.R.T.-Zustand, Status, Größe
- **Ein Gerät pro Volume** (`Volume 1`…): Belegung, Speicherplatz, Status, RAID, Dateisystem
- **Ein Gerät pro Netzwerkschnittstelle** (`eth0`, `eth1`, `bond0`…): kumulierter Datenverkehr, Verbindung, Geschwindigkeit
- **Ein USV-Gerät**, wenn eine USV angeschlossen ist

### Binärsensoren

Praktisch für Automatisierungen und Benachrichtigungen:

| Gerät | Sensor | Ein, wenn… |
|---|---|---|
| Festplatte | **Problem** | S.M.A.R.T.-Zustand `Risky`/`Dangerous`/`Bad` oder Status `Abnormal` |
| Volume | **Problem** | Status `Degraded`, `Failed` oder `Inactive` (eine laufende Resynchronisierung zählt nicht) |
| Schnittstelle | **Verbunden** | die Netzwerkverbindung ist aktiv |
| USV | **Batteriebetrieb**, **Akku schwach** | die USV meldet `OB` / `LB` |

Jedes untergeordnete Gerät ist mit dem NAS verknüpft („über das NAS“).

### ADM-Update

Die `update`-Entität zeigt an, ob eine neue ADM-Version verfügbar ist (vom NAS per SNMP gemeldet). Die Installation erfolgt weiterhin in ADM: Die Integration greift nur lesend zu.

Einige Diagnosesensoren (MAC-Adresse, Zeitzone, Festplattengröße usw.) sind standardmäßig deaktiviert: Aktivieren Sie sie in den Einstellungen der Entität.

Volumes, Festplatten und Schnittstellen werden automatisch erkannt.

<a name="requirements"></a>
## Voraussetzung: SNMP auf dem NAS aktivieren

Die Integration liest das NAS per SNMP aus. Dieser Dienst ist in ADM **standardmäßig deaktiviert**. So aktivieren Sie ihn:

1. Öffnen Sie **ADM** im Browser und melden Sie sich mit einem Administratorkonto an.
2. Gehen Sie zu **Dienste** → **SNMP**.
3. Aktivieren Sie **SNMP-Dienst aktivieren**.
4. Wählen Sie, wie sich Home Assistant anmelden soll (beides ist möglich):
   - **SNMP Service V1 / SNMP V2**: Geben Sie eine **Community** ein (standardmäßig `public`; ein eigener Wert ist besser). Die einfachste Variante.
   - **SNMP Service V3**: Geben Sie einen **Benutzernamen** und ein **Passwort** (mindestens 8 Zeichen) ein und bestätigen Sie das Passwort. Sicherer, siehe [SNMP v2c oder v3](#snmp-version).
5. Lassen Sie *Trap-Level* und *Trap-Adresse* unverändert: Sie senden Warnungen an einen Monitoring-Server, nicht an Home Assistant.
6. Klicken Sie auf **Übernehmen**. ADM bestätigt, sobald der Dienst gestartet ist.

Wenn die **ADM-Firewall** aktiv ist (*Einstellungen* → *Sicherheit* → *Firewall*), erlauben Sie **UDP-Port 161** von der IP-Adresse von Home Assistant.

> Um die Angriffsfläche zu verkleinern, verwenden Sie eine eigene Community (oder SNMP v3) und beschränken Sie den Zugriff auf die IP-Adresse von Home Assistant.

<a name="snmp-version"></a>
### SNMP v2c oder v3

- **v2c**: eine Community (wird im Klartext übertragen). Einfach, geeignet für ein vertrauenswürdiges lokales Netzwerk.
- **v3**: Benutzername und Passwort, mit Authentifizierung und Verschlüsselung.

**Mit ADM**, das nur einen **Benutzernamen** und ein **Passwort** verlangt, genügt es, diese beiden Werte in Home Assistant einzugeben: Die Protokolle werden **automatisch erkannt**. Die Integration probiert die gängigen Kombinationen (Authentifizierung SHA oder MD5; Verschlüsselung AES, DES oder keine) mit diesem Passwort aus und übernimmt die, die Ihr NAS akzeptiert. Für die Verschlüsselung wird dasselbe Passwort verwendet.

Mit den *Erweiterten Optionen* (standardmäßig eingeklappt) lassen sich die Protokolle (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) oder ein separates Verschlüsselungspasswort festlegen, für einen anderen SNMP-v3-Agenten.

Werden die v3-Zugangsdaten später abgelehnt, bietet Home Assistant an, sie erneut einzugeben (erneute Authentifizierung). Bei v2c sieht eine falsche Community wie ein ausgeschaltetes NAS aus: Eine erneute Authentifizierung ist nicht möglich.

## Installation

### Über HACS (empfohlen)

1. Klicken Sie auf die Schaltfläche oben, oder: HACS → ⋮ → **Benutzerdefinierte Repositories** → `https://github.com/aubierr/ha-asustor` mit dem Typ **Integration** hinzufügen.
2. Laden Sie **ASUSTOR NAS** herunter und starten Sie Home Assistant neu.

### Manuell

Kopieren Sie `custom_components/asustor` in den Ordner `config/custom_components/` von Home Assistant und starten Sie neu.

## Konfiguration

[![Integration einrichten.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

Im selben Netzwerk **findet Home Assistant das NAS normalerweise von selbst**: Wählen Sie beim gefundenen Gerät **Hinzufügen**. Eine geänderte IP-Adresse wird dann automatisch übernommen, und die Geräteseite enthält einen Link zu ADM. Antwortet ein anderes NAS unter der eingestellten Adresse, erscheint eine Meldung unter **Einstellungen → Reparaturen**.

Oder: **Einstellungen → Geräte & Dienste → Integration hinzufügen → ASUSTOR NAS**, dann ausfüllen:

1. **Host** (die IP des NAS, z. B. `192.168.10.18`), **Port** (`161`) und **SNMP-Version**:
   - **v2c** → die in ADM eingestellte **Community** (standardmäßig `public`);
   - **v3** → der in ADM eingestellte **Benutzername** und das **Passwort**.

Die Daten werden alle 60 Sekunden aktualisiert.

### Automatische Bereinigung

Verschwindet ein Volume, eine Schnittstelle oder eine USV vom NAS (3 aufeinanderfolgende Abfragen), wird das zugehörige Gerät entfernt. Eine **leere** Festplatten- oder Volume-Tabelle (fehlgeschlagene Abfrage) entfernt nie etwas. Ein nicht mehr vorhandenes Gerät können Sie auch manuell auf seiner Seite löschen.

Eine **Festplatte**, die verschwindet, ist möglicherweise ausgefallen: Ihr Gerät bleibt erhalten und unter **Einstellungen → Reparaturen** erscheint eine Meldung, bis die Festplatte zurückkehrt oder Sie das Gerät löschen.

## Optionen und Neukonfiguration

- **Optionen** (⚙ bei der Integration): Aktualisierungsintervall (10 s bis 1 h, standardmäßig 60 s) und zu überwachende Netzwerkschnittstellen. Beim Speichern wird die Integration neu geladen.
- **Neu konfigurieren** (⋮ → *Neu konfigurieren*): IP-Adresse, Port, SNMP-Version (v2c ↔ v3) oder Zugangsdaten ändern, ohne die Integration zu entfernen.

## Diagnose

Auf der Geräteseite: ⋮ → **Diagnosedaten herunterladen**. Die Datei enthält die gelesenen Daten und einen Dump der ASUSTOR-MIB; IP-Adresse, Community, Seriennummer, MAC-/IP-Adressen, Zeitzone und ASUSTOR-ID werden unkenntlich gemacht. Hängen Sie sie an ein Issue an, damit ein weiteres Modell unterstützt werden kann.

## Sprachen

Oberfläche und Entitätsnamen sind übersetzt in: English, Français, Deutsch, Español, Italiano, Português (PT und BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

Eine Übersetzung ist fehlerhaft? Die Dateien liegen in `custom_components/asustor/translations/` (und diese README in `README.<Sprache>.md`): Ein Pull Request genügt.

## Kompatibilität

Getestet mit einem **AS5202T** (ADM 5.1.4) und den MIB-Dateien dieses NAS. Die ASUSTOR-OIDs (`1.3.6.1.4.1.44738`) können je nach Modell variieren: Fehlende Sensoren werden einfach übersprungen. Die USV-Sensoren folgen der offiziellen MIB, konnten aber nicht mit einer echten USV getestet werden. So prüfen Sie ein Modell:

```bash
snmpwalk -v2c -c public <nas-ip> 1.3.6.1.4.1.44738
```

Die MIB-Datei kann in ADM heruntergeladen werden (Dienste → SNMP).

## Fehlerbehebung

- **Keine Verbindung möglich**: Prüfen Sie, ob SNMP in ADM aktiviert ist (siehe [Voraussetzung](#requirements)), die Community bzw. den v3-Benutzer und ob UDP-Port 161 von Home Assistant aus erreichbar ist (ADM-Firewall, VLAN).
- **„Ungültige Zugangsdaten“ bei v3**: Prüfen Sie Benutzername und Passwort in ADM (mindestens 8 Zeichen). Da die Protokolle automatisch erkannt werden, wird diese Meldung nur durch falsche Zugangsdaten ausgelöst.
- **Formulartexte sind auf Englisch oder veraltet**: Starten Sie Home Assistant nach dem Update neu und laden Sie die Seite neu (Strg+F5).
- **Sensor fehlt**: Ihr Modell stellt die entsprechende OID möglicherweise nicht bereit (siehe Kompatibilität).
- **CPU-Auslastung weicht von ADM ab**: Der Gesamtsensor zeigt den Durchschnitt seit der letzten Abfrage, ADM dagegen einen nahezu aktuellen Momentanwert. Vergleichen Sie ihn mit dem Verlauf des ADM-Diagramms.

## Mitwirken

Issues und Pull Requests sind willkommen, insbesondere `snmpwalk`-Ausgaben (oder die Diagnosedatei) anderer Modelle.

### Tests ausführen

Die Tests spielen aufgezeichnete SNMP-Antworten eines AS5202T ab (`tests/fixtures/as5202t.json`, private Daten ersetzt): Es wird kein NAS benötigt.

```bash
pip install -r requirements_test.txt
pytest
```

Sie decken das Auslesen per SNMP (v2c und v3), Geräte und Entitäten, Binärsensoren, Durchsatz, Gerätebereinigung, Konfigurationsabläufe (Einrichtung, Neukonfiguration, erneute Authentifizierung, Optionen), Diagnose und die Konsistenz der 23 Übersetzungen ab. GitHub Actions führt sie bei jedem Push aus, zusammen mit `hassfest` und der HACS-Validierung.

> Home Assistant läuft nicht nativ unter Windows: Verwenden Sie Linux, macOS oder WSL, um die Tests auszuführen.

## Lizenz

Version 0.1.7 — veröffentlicht unter der [MIT](LICENSE)-Lizenz © 2026 Kévin Aubier.

> ASUSTOR und das ASUSTOR-Logo sind Marken ihres Inhabers (ASUSTOR Inc.). Dieses Projekt ist unabhängig und weder mit ASUSTOR verbunden noch von ASUSTOR unterstützt; das Logo dient nur zur Kennzeichnung kompatibler NAS-Geräte.
