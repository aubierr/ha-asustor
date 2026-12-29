<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.it.md">Italiano</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.pt.md">Português</a> · <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.sv.md">Svenska</a> · <a href="README.da.md">Dansk</a> · <a href="README.nb.md">Norsk</a> · <b>Čeština</b> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS pro Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Verze](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![Licence](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Vlastní integrace pro sledování NAS **ASUSTOR** (ADM) z Home Assistant přes **SNMP** (ADM nemá zdokumentované veřejné API). Vše běží lokálně, bez cloudu.

[![Otevřít repozitář v HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Funkce

| Kategorie | Senzory |
|---|---|
| Systém | Využití CPU (celkové a po jádrech), paměť (využití, celková, dostupná), swap, zátěž (1/5/15 min), doba provozu, model CPU, stav aktualizací ADM, časové pásmo, čas |
| Hardware | Teplota CPU a systému, otáčky ventilátorů |
| Svazky | Využití (%), volné/použité/celkové místo, stav, úroveň RAID, souborový systém |
| Disky | Teplota, stav S.M.A.R.T., stav, velikost; model a typ jako atributy |
| Síť | Pro `eth*` / `bond*`: přijaté/odeslané bajty, **rychlost příjmu/odesílání (Mbit/s)**, stav linky, rychlost; adresy IPv4/IPv6 a MAC zařízení NAS |
| V/V disků | Přečtené/zapsané bajty na disk, pokud NAS poskytuje UCD-DISKIO |
| UPS | Stav, nabití baterie, zbývající doba provozu, práh vybité baterie, vstupní napětí, citlivost — jen pokud je připojena UPS |
| Zařízení | Model, verze ADM, verze BIOS, sériové číslo |

### Zařízení

Entity jsou v Home Assistant seskupeny podle zařízení:

- **NAS**: systém, CPU, paměť, teploty, ventilátory, síť (adresy) a entita **aktualizace firmwaru ADM**
- **Jedno zařízení na disk** (`Disk0`, `Disk1`…): teplota, stav S.M.A.R.T., stav, velikost
- **Jedno zařízení na svazek** (`Volume 1`…): využití, místo, stav, RAID, souborový systém
- **Jedno zařízení na síťové rozhraní** (`eth0`, `eth1`, `bond0`…): kumulovaný provoz, linka, rychlost
- **Jedno zařízení UPS**, pokud je UPS připojena

### Binární senzory

Užitečné pro automatizace a oznámení:

| Zařízení | Senzor | Zapnuto, když… |
|---|---|---|
| Disk | **Problém** | stav S.M.A.R.T. `Risky`/`Dangerous`/`Bad` nebo stav `Abnormal` |
| Svazek | **Problém** | stav `Degraded`, `Failed` nebo `Inactive` (probíhající resynchronizace se nepočítá) |
| Rozhraní | **Připojeno** | síťová linka je aktivní |
| UPS | **Na baterii**, **Vybitá baterie** | UPS hlásí `OB` / `LB` |

Každé podřízené zařízení je propojeno s NAS („přes NAS“).

### Aktualizace ADM

Entita `update` ukazuje, zda je k dispozici nová verze ADM (podle údajů, které NAS hlásí přes SNMP). Instalace se stále provádí v ADM: integrace pouze čte.

Některé diagnostické senzory (adresa MAC, časové pásmo, velikost disků atd.) jsou ve výchozím stavu vypnuté: zapněte je v nastavení entity.

Svazky, disky a rozhraní se rozpoznávají automaticky.

<a name="requirements"></a>
## Požadavky: zapnutí SNMP na NAS

Integrace čte NAS přes SNMP, což je služba, která je v ADM **ve výchozím stavu vypnutá**. Zapnete ji takto:

1. Otevřete **ADM** v prohlížeči a přihlaste se účtem správce.
2. Přejděte do **Služby** → **SNMP**.
3. Zaškrtněte **Povolit službu SNMP**.
4. Zvolte, jak se bude Home Assistant ověřovat (můžete zaškrtnout obojí):
   - **SNMP Service V1 / SNMP V2**: zadejte **Komunitu** (výchozí `public`; lepší je vlastní hodnota). Nejjednodušší možnost.
   - **SNMP Service V3**: zadejte **Uživatelské jméno** a **Heslo** (alespoň 8 znaků) a heslo potvrďte. Bezpečnější, viz [SNMP v2c nebo v3](#snmp-version).
5. *Úroveň trapů* a *Adresu trapů* ponechte beze změny: slouží k odesílání upozornění na monitorovací server, ne do Home Assistant.
6. Klikněte na **Použít**. ADM potvrdí spuštění služby.

Pokud používáte **firewall ADM** (*Nastavení* → *Zabezpečení* → *Firewall*), povolte **port UDP 161** z IP adresy Home Assistant.

> Pro omezení expozice použijte vlastní komunitu (nebo SNMP v3) a omezte přístup na IP adresu Home Assistant.

<a name="snmp-version"></a>
### SNMP v2c nebo v3

- **v2c**: komunita (přenáší se po síti jako prostý text). Jednoduché, vhodné pro důvěryhodnou místní síť.
- **v3**: uživatelské jméno a heslo, s ověřováním a šifrováním.

**S ADM**, které požaduje pouze **uživatelské jméno** a **heslo**, stačí tyto dvě hodnoty zadat v Home Assistant: protokoly se **rozpoznají automaticky**. Integrace s tímto heslem vyzkouší běžné kombinace (ověřování SHA nebo MD5; šifrování AES, DES nebo žádné) a ponechá tu, kterou váš NAS přijme. Šifrování používá stejné heslo.

*Pokročilé možnosti* (ve výchozím stavu sbalené) umožňují vynutit protokoly (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) nebo samostatné šifrovací heslo, pro jiného agenta SNMP v3.

Pokud budou přihlašovací údaje v3 později odmítnuty, Home Assistant nabídne jejich opětovné zadání (opětovné ověření). U v2c vypadá chybná komunita jako vypnutý NAS: opětovné ověření není možné.

## Instalace

### Přes HACS (doporučeno)

1. Klikněte na tlačítko výše, nebo: HACS → ⋮ → **Vlastní repozitáře** → přidejte `https://github.com/aubierr/ha-asustor` s typem **Integrace**.
2. Stáhněte **ASUSTOR NAS** a restartujte Home Assistant.

### Ručně

Zkopírujte `custom_components/asustor` do složky `config/custom_components/` v Home Assistant a restartujte.

## Konfigurace

[![Nastavit integraci.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

Ve stejné síti Home Assistant NAS obvykle **objeví sám**: u objeveného zařízení zvolte **Přidat**. Změna IP adresy se pak sleduje automaticky a stránka zařízení obsahuje odkaz na ADM. Pokud na nastavené adrese odpovídá jiné NAS, v **Nastavení → Opravy** se zobrazí upozornění.

Nebo: **Nastavení → Zařízení a služby → Přidat integraci → ASUSTOR NAS** a vyplňte:

1. **Hostitel** (IP adresa NAS, např. `192.168.10.18`), **port** (`161`) a **verze SNMP**:
   - **v2c** → **komunita** nastavená v ADM (výchozí `public`);
   - **v3** → **uživatelské jméno** a **heslo** nastavené v ADM.

Data se obnovují každých 60 sekund.

### Automatický úklid

Pokud z NAS zmizí svazek, rozhraní nebo UPS (3 po sobě jdoucí čtení), jeho zařízení se odstraní. **Prázdná** tabulka disků nebo svazků (neúspěšné čtení) nikdy nic neodstraní. Zařízení, které už neexistuje, můžete odstranit i ručně na jeho stránce.

**Disk**, který zmizí, mohl selhat: jeho zařízení zůstane zachováno a v **Nastavení → Opravy** se zobrazí upozornění, dokud se disk nevrátí nebo jeho zařízení neodstraníte.

## Možnosti a překonfigurování

- **Možnosti** (⚙ u integrace): interval obnovení (10 s až 1 h, výchozí 60 s) a sledovaná síťová rozhraní. Uložení integraci znovu načte.
- **Překonfigurovat** (⋮ → *Překonfigurovat*): změna IP adresy, portu, verze SNMP (v2c ↔ v3) nebo přihlašovacích údajů bez odebrání integrace.

## Diagnostika

Na stránce zařízení: ⋮ → **Stáhnout diagnostiku**. Soubor obsahuje načtená data a výpis MIB ASUSTOR; IP adresa, komunita, sériové číslo, adresy MAC/IP, časové pásmo a ID ASUSTOR jsou skryty. Přiložte jej k issue, aby mohl být podporován další model.

## Jazyky

Rozhraní a názvy entit jsou přeloženy do: English, Français, Deutsch, Español, Italiano, Português (PT a BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

Překlad k opravě? Soubory jsou v `custom_components/asustor/translations/` (a tento README v `README.<jazyk>.md`): stačí pull request.

## Kompatibilita

Testováno na **AS5202T** (ADM 5.1.4) se soubory MIB dodanými tímto NAS. OID ASUSTOR (`1.3.6.1.4.1.44738`) se mohou mezi modely lišit: chybějící senzory se jednoduše přeskočí. Senzory UPS odpovídají oficiální MIB, ale nebylo možné je otestovat se skutečnou UPS. Ověření modelu:

```bash
snmpwalk -v2c -c public <ip-nas> 1.3.6.1.4.1.44738
```

Soubor MIB lze stáhnout v ADM (Služby → SNMP).

## Řešení problémů

- **Nelze se připojit**: ověřte, že je v ADM zapnuté SNMP (viz [Požadavky](#requirements)), komunitu nebo uživatele v3 a že je port UDP 161 dostupný z Home Assistant (firewall ADM, VLAN).
- **„Neplatné přihlašovací údaje“ u v3**: ověřte uživatelské jméno a heslo nastavené v ADM (alespoň 8 znaků). Protože se protokoly rozpoznávají automaticky, tuto zprávu způsobí pouze chybné přihlašovací údaje.
- **Texty formuláře jsou anglicky nebo zastaralé**: po aktualizaci restartujte Home Assistant a znovu načtěte stránku (Ctrl+F5).
- **Chybějící senzor**: váš model možná neposkytuje příslušné OID (viz Kompatibilita).
- **Využití CPU se liší od ADM**: celkový senzor udává průměr od předchozího čtení, zatímco ADM zobrazuje téměř okamžitou hodnotu. Porovnejte jej s trendem grafu v ADM.

## Přispívání

Issues a pull requesty jsou vítány, zejména výstupy `snmpwalk` (nebo diagnostický soubor) z jiných modelů.

### Spuštění testů

Testy přehrávají zaznamenané odpovědi SNMP z AS5202T (`tests/fixtures/as5202t.json`, soukromá data nahrazena): žádný NAS není potřeba.

```bash
pip install -r requirements_test.txt
pytest
```

Pokrývají čtení SNMP (v2c a v3), zařízení a entity, binární senzory, propustnost, úklid zařízení, konfigurační toky (přidání, překonfigurování, opětovné ověření, možnosti), diagnostiku a konzistenci 23 překladů. GitHub Actions je spouští při každém push spolu s `hassfest` a validací HACS.

> Home Assistant nativně neběží ve Windows: ke spuštění testů použijte Linux, macOS nebo WSL.

## Licence

Verze 0.1.7 — šířeno pod licencí [MIT](LICENSE) © 2026 Kévin Aubier.

> ASUSTOR a jeho logo jsou ochranné známky svého vlastníka (ASUSTOR Inc.). Tento projekt je nezávislý a není se společností ASUSTOR spojen ani jí schválen; logo slouží pouze k označení kompatibilních zařízení NAS.
