<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.it.md">Italiano</a> · <a href="README.nl.md">Nederlands</a> · <b>Polski</b> · <a href="README.pt.md">Português</a> · <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.sv.md">Svenska</a> · <a href="README.da.md">Dansk</a> · <a href="README.nb.md">Norsk</a> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS dla Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Wersja](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![Licencja](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Niestandardowa integracja do monitorowania serwera NAS **ASUSTOR** (ADM) z poziomu Home Assistant przez **SNMP** (ADM nie ma udokumentowanego publicznego API). Wszystko działa lokalnie, bez chmury.

[![Otwórz repozytorium w HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Funkcje

| Kategoria | Czujniki |
|---|---|
| System | Użycie CPU (łączne i na rdzeń), pamięć (użycie, całkowita, dostępna), swap, obciążenie (1/5/15 min), czas pracy, model CPU, stan aktualizacji ADM, strefa czasowa, godzina |
| Sprzęt | Temperatura CPU i systemu, prędkość wentylatorów |
| Woluminy | Zajętość (%), wolne/zajęte/całkowite miejsce, stan, poziom RAID, system plików |
| Dyski | Temperatura, kondycja S.M.A.R.T., stan, rozmiar; model i typ jako atrybuty |
| Sieć | Dla `eth*` / `bond*`: bajty odebrane/wysłane, **przepustowość odbioru/wysyłania (Mbit/s)**, stan łącza, prędkość; adresy IPv4/IPv6 i MAC serwera NAS |
| We/wy dysków | Bajty odczytane/zapisane na dysk, jeśli NAS udostępnia UCD-DISKIO |
| UPS | Stan, poziom naładowania baterii, czas pracy na baterii, próg niskiego poziomu baterii, napięcie wejściowe, czułość — tylko gdy podłączony jest UPS |
| Urządzenie | Model, wersja ADM, wersja BIOS, numer seryjny |

### Urządzenia

Encje są pogrupowane według urządzeń w Home Assistant:

- **NAS**: system, CPU, pamięć, temperatury, wentylatory, sieć (adresy) oraz encja **aktualizacji oprogramowania ADM**
- **Jedno urządzenie na dysk** (`Disk0`, `Disk1`…): temperatura, kondycja S.M.A.R.T., stan, rozmiar
- **Jedno urządzenie na wolumin** (`Volume 1`…): zajętość, miejsce, stan, RAID, system plików
- **Jedno urządzenie na interfejs sieciowy** (`eth0`, `eth1`, `bond0`…): łączny ruch, łącze, prędkość
- **Jedno urządzenie UPS**, jeśli UPS jest podłączony

### Czujniki binarne

Przydatne w automatyzacjach i powiadomieniach:

| Urządzenie | Czujnik | Włączony, gdy… |
|---|---|---|
| Dysk | **Problem** | kondycja S.M.A.R.T. `Risky`/`Dangerous`/`Bad` lub stan `Abnormal` |
| Wolumin | **Problem** | stan `Degraded`, `Failed` lub `Inactive` (trwająca resynchronizacja się nie liczy) |
| Interfejs | **Połączony** | łącze sieciowe jest aktywne |
| UPS | **Na baterii**, **Niski poziom baterii** | UPS zgłasza `OB` / `LB` |

Każde urządzenie podrzędne jest powiązane z serwerem NAS („przez NAS”).

### Aktualizacja ADM

Encja `update` pokazuje, czy dostępna jest nowa wersja ADM (zgodnie z informacją przekazaną przez NAS przez SNMP). Instalację nadal wykonuje się w ADM: integracja działa tylko w trybie odczytu.

Niektóre czujniki diagnostyczne (adres MAC, strefa czasowa, rozmiar dysków itp.) są domyślnie wyłączone: włącz je w ustawieniach encji.

Woluminy, dyski i interfejsy są wykrywane automatycznie.

<a name="requirements"></a>
## Wymagania: włącz SNMP na serwerze NAS

Integracja odczytuje dane z serwera NAS przez SNMP, a ta usługa jest w ADM **domyślnie wyłączona**. Aby ją włączyć:

1. Otwórz **ADM** w przeglądarce i zaloguj się na konto administratora.
2. Przejdź do **Usługi** → **SNMP**.
3. Zaznacz **Włącz usługę SNMP**.
4. Wybierz sposób uwierzytelniania Home Assistant (możesz zaznaczyć oba):
   - **SNMP Service V1 / SNMP V2**: wpisz **Społeczność** (domyślnie `public`; lepiej użyć własnej wartości). To najprostsza opcja.
   - **SNMP Service V3**: wpisz **Nazwę użytkownika** i **Hasło** (co najmniej 8 znaków), a następnie potwierdź hasło. Bezpieczniejsze, zobacz [SNMP v2c czy v3](#snmp-version).
5. Pozostaw *Poziom pułapek* i *Adres pułapek* bez zmian: służą do wysyłania alertów do serwera monitorującego, a nie do Home Assistant.
6. Kliknij **Zastosuj**. ADM potwierdzi uruchomienie usługi.

Jeśli używasz **zapory ADM** (*Ustawienia* → *Bezpieczeństwo* → *Zapora*), zezwól na **port UDP 161** z adresu IP Home Assistant.

> Aby ograniczyć ekspozycję, użyj własnej społeczności (lub SNMP v3) i ogranicz dostęp do adresu IP Home Assistant.

<a name="snmp-version"></a>
### SNMP v2c czy v3

- **v2c**: społeczność (przesyłana w sieci otwartym tekstem). Proste, odpowiednie dla zaufanej sieci lokalnej.
- **v3**: nazwa użytkownika i hasło, z uwierzytelnianiem i szyfrowaniem.

**W ADM**, który wymaga tylko **nazwy użytkownika** i **hasła**, wystarczy wpisać te dwie wartości w Home Assistant: protokoły są **wykrywane automatycznie**. Integracja próbuje typowych kombinacji (uwierzytelnianie SHA lub MD5; szyfrowanie AES, DES lub brak) z tym hasłem i zapamiętuje tę, którą akceptuje Twój NAS. Szyfrowanie używa tego samego hasła.

*Opcje zaawansowane* (domyślnie zwinięte) pozwalają wymusić protokoły (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) lub osobne hasło szyfrowania, dla innego agenta SNMP v3.

Jeśli dane logowania v3 zostaną później odrzucone, Home Assistant zaproponuje ich ponowne wpisanie (ponowne uwierzytelnienie). W v2c błędna społeczność wygląda jak wyłączony NAS: ponowne uwierzytelnienie nie jest możliwe.

## Instalacja

### Przez HACS (zalecane)

1. Kliknij przycisk powyżej albo: HACS → ⋮ → **Niestandardowe repozytoria** → dodaj `https://github.com/aubierr/ha-asustor` z typem **Integracja**.
2. Pobierz **ASUSTOR NAS** i uruchom ponownie Home Assistant.

### Ręczna

Skopiuj `custom_components/asustor` do folderu `config/custom_components/` Home Assistant, a następnie uruchom go ponownie.

## Konfiguracja

[![Skonfiguruj integrację.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

W tej samej sieci Home Assistant zwykle **sam wykrywa NAS**: wybierz **Dodaj** przy wykrytym urządzeniu. Zmiana adresu IP jest wtedy śledzona automatycznie, a strona urządzenia zawiera link do ADM. Jeśli pod skonfigurowanym adresem odpowie inny NAS, w **Ustawienia → Naprawy** pojawi się alert.

Albo: **Ustawienia → Urządzenia oraz usługi → Dodaj integrację → ASUSTOR NAS**, a następnie podaj:

1. **Host** (IP serwera NAS, np. `192.168.10.18`), **port** (`161`) i **wersję SNMP**:
   - **v2c** → **społeczność** ustawioną w ADM (domyślnie `public`);
   - **v3** → **nazwę użytkownika** i **hasło** ustawione w ADM.

Dane są odświeżane co 60 sekund.

### Automatyczne porządkowanie

Jeśli wolumin, interfejs lub UPS zniknie z serwera NAS (3 kolejne odczyty), jego urządzenie zostanie usunięte. **Pusta** tabela dysków lub woluminów (nieudany odczyt) nigdy niczego nie usuwa. Urządzenie, które już nie istnieje, możesz też usunąć ręcznie z jego strony.

**Dysk**, który zniknął, mógł ulec awarii: jego urządzenie zostaje zachowane, a w **Ustawienia → Naprawy** pojawia się alert, dopóki dysk nie wróci lub nie usuniesz jego urządzenia.

## Opcje i ponowna konfiguracja

- **Opcje** (⚙ przy integracji): interwał odświeżania (od 10 s do 1 h, domyślnie 60 s) i monitorowane interfejsy sieciowe. Zapisanie przeładowuje integrację.
- **Skonfiguruj ponownie** (⋮ → *Skonfiguruj ponownie*): zmień adres IP, port, wersję SNMP (v2c ↔ v3) lub dane logowania bez usuwania integracji.

## Diagnostyka

Na stronie urządzenia: ⋮ → **Pobierz dane diagnostyczne**. Plik zawiera odczytane dane i zrzut MIB ASUSTOR; adres IP, społeczność, numer seryjny, adresy MAC/IP, strefa czasowa i identyfikator ASUSTOR są ukryte. Dołącz go do zgłoszenia (issue), aby dodać obsługę innego modelu.

## Języki

Interfejs i nazwy encji są przetłumaczone na: English, Français, Deutsch, Español, Italiano, Português (PT i BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

Tłumaczenie wymaga poprawki? Pliki znajdują się w `custom_components/asustor/translations/` (a ten README w `README.<język>.md`): wystarczy pull request.

## Zgodność

Przetestowano na **AS5202T** (ADM 5.1.4) z plikami MIB dostarczonymi przez ten serwer NAS. Identyfikatory OID ASUSTOR (`1.3.6.1.4.1.44738`) mogą się różnić w zależności od modelu: brakujące czujniki są po prostu pomijane. Czujniki UPS są zgodne z oficjalnym MIB, ale nie zostały przetestowane z prawdziwym zasilaczem UPS. Aby sprawdzić model:

```bash
snmpwalk -v2c -c public <ip-nas> 1.3.6.1.4.1.44738
```

Plik MIB można pobrać w ADM (Usługi → SNMP).

## Rozwiązywanie problemów

- **Nie można połączyć**: sprawdź, czy SNMP jest włączone w ADM (zobacz [Wymagania](#requirements)), społeczność lub użytkownika v3 oraz czy port UDP 161 jest osiągalny z Home Assistant (zapora ADM, VLAN).
- **„Nieprawidłowe dane logowania” w v3**: sprawdź nazwę użytkownika i hasło ustawione w ADM (co najmniej 8 znaków). Ponieważ protokoły są wykrywane automatycznie, ten komunikat powodują wyłącznie błędne dane logowania.
- **Teksty formularza są po angielsku lub nieaktualne**: uruchom ponownie Home Assistant po aktualizacji i przeładuj stronę (Ctrl+F5).
- **Brak czujnika**: Twój model może nie udostępniać odpowiedniego OID (zobacz Zgodność).
- **Użycie procesora różni się od ADM**: czujnik ogólny podaje średnią od poprzedniego odczytu, a ADM pokazuje wartość niemal chwilową. Porównaj go z trendem na wykresie ADM.

## Współtworzenie

Zgłoszenia i pull requesty są mile widziane, zwłaszcza wyniki `snmpwalk` (lub plik diagnostyczny) z innych modeli.

### Uruchamianie testów

Testy odtwarzają nagrane odpowiedzi SNMP z AS5202T (`tests/fixtures/as5202t.json`, dane prywatne zastąpione): serwer NAS nie jest potrzebny.

```bash
pip install -r requirements_test.txt
pytest
```

Obejmują odczyt SNMP (v2c i v3), urządzenia i encje, czujniki binarne, przepustowość, porządkowanie urządzeń, przepływy konfiguracji (dodawanie, ponowna konfiguracja, ponowne uwierzytelnienie, opcje), diagnostykę oraz spójność 23 tłumaczeń. GitHub Actions uruchamia je przy każdym pushu, razem z `hassfest` i walidacją HACS.

> Home Assistant nie działa natywnie w systemie Windows: do uruchamiania testów użyj Linuksa, macOS lub WSL.

## Licencja

Wersja 0.1.7 — udostępniona na licencji [MIT](LICENSE) © 2026 Kévin Aubier.

> ASUSTOR i jego logo są znakami towarowymi ich właściciela (ASUSTOR Inc.). Ten projekt jest niezależny i nie jest powiązany z firmą ASUSTOR ani przez nią zatwierdzony; logo służy wyłącznie do oznaczenia zgodnych serwerów NAS.
