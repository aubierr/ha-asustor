<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <b>Italiano</b> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.pt.md">Português</a> · <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.sv.md">Svenska</a> · <a href="README.da.md">Dansk</a> · <a href="README.nb.md">Norsk</a> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS per Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Versione](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![Licenza](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Integrazione personalizzata per monitorare un NAS **ASUSTOR** (ADM) da Home Assistant tramite **SNMP** (ADM non ha un'API pubblica documentata). Tutto resta in locale, senza cloud.

[![Apri il repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Funzionalità

| Categoria | Sensori |
|---|---|
| Sistema | Utilizzo CPU (totale e per core), memoria (utilizzo, totale, disponibile), swap, carico (1/5/15 min), tempo di attività, modello della CPU, stato degli aggiornamenti ADM, fuso orario, ora |
| Hardware | Temperatura CPU e di sistema, velocità delle ventole |
| Volumi | Utilizzo (%), spazio libero/usato/totale, stato, livello RAID, file system |
| Dischi | Temperatura, salute S.M.A.R.T., stato, dimensione; modello e tipo come attributi |
| Rete | Per `eth*` / `bond*`: byte ricevuti/inviati, **velocità di ricezione/trasmissione (Mbit/s)**, stato del collegamento, velocità; indirizzi IPv4/IPv6 e MAC del NAS |
| I/O dischi | Byte letti/scritti per disco, se il NAS espone UCD-DISKIO |
| UPS | Stato, carica della batteria, autonomia, soglia di batteria scarica, tensione di ingresso, sensibilità — solo se è collegato un UPS |
| Dispositivo | Modello, versione ADM, versione BIOS, numero di serie |

### Dispositivi

Le entità sono raggruppate per dispositivo in Home Assistant:

- **NAS**: sistema, CPU, memoria, temperature, ventole, rete (indirizzi) e l'entità di **aggiornamento del firmware ADM**
- **Un dispositivo per disco** (`Disk0`, `Disk1`…): temperatura, salute S.M.A.R.T., stato, dimensione
- **Un dispositivo per volume** (`Volume 1`…): utilizzo, spazio, stato, RAID, file system
- **Un dispositivo per interfaccia di rete** (`eth0`, `eth1`, `bond0`…): traffico cumulativo, collegamento, velocità
- **Un dispositivo UPS**, se è collegato un UPS

### Sensori binari

Utili per automazioni e notifiche:

| Dispositivo | Sensore | Attivo quando… |
|---|---|---|
| Disco | **Problema** | salute S.M.A.R.T. `Risky`/`Dangerous`/`Bad`, o stato `Abnormal` |
| Volume | **Problema** | stato `Degraded`, `Failed` o `Inactive` (una risincronizzazione in corso non conta) |
| Interfaccia | **Connesso** | il collegamento di rete è attivo |
| UPS | **A batteria**, **Batteria scarica** | l'UPS segnala `OB` / `LB` |

Ogni dispositivo figlio è collegato al NAS («tramite il NAS»).

### Aggiornamento ADM

L'entità `update` indica se è disponibile una nuova versione di ADM (secondo quanto riportato dal NAS via SNMP). L'installazione va comunque fatta da ADM: l'integrazione è di sola lettura.

Alcuni sensori diagnostici (indirizzo MAC, fuso orario, dimensione dei dischi, ecc.) sono disattivati per impostazione predefinita: attivali dalle impostazioni dell'entità.

Volumi, dischi e interfacce vengono rilevati automaticamente.

<a name="requirements"></a>
## Requisiti: attivare SNMP sul NAS

L'integrazione legge il NAS tramite SNMP, un servizio **disattivato per impostazione predefinita** su ADM. Per attivarlo:

1. Apri **ADM** nel browser e accedi con un account amministratore.
2. Vai su **Servizi** → **SNMP**.
3. Spunta **Abilita servizio SNMP**.
4. Scegli come si autenticherà Home Assistant (puoi spuntarli entrambi):
   - **SNMP Service V1 / SNMP V2**: inserisci una **Community** (`public` per impostazione predefinita; meglio un valore personalizzato). È l'opzione più semplice.
   - **SNMP Service V3**: inserisci un **Nome utente** e una **Password** (almeno 8 caratteri), poi conferma la password. Più sicuro, vedi [SNMP v2c o v3](#snmp-version).
5. Lascia *Livello trap* e *Indirizzo trap* così come sono: servono a inviare avvisi a un server di monitoraggio, non a Home Assistant.
6. Fai clic su **Applica**. ADM lo conferma una volta avviato il servizio.

Se usi il **firewall di ADM** (*Impostazioni* → *Sicurezza* → *Firewall*), consenti la **porta UDP 161** dall'indirizzo IP di Home Assistant.

> Per limitare l'esposizione, preferisci una community personalizzata (o SNMP v3) e limita l'accesso all'IP di Home Assistant.

<a name="snmp-version"></a>
### SNMP v2c o v3

- **v2c**: una community (inviata in chiaro sulla rete). Semplice, adatto a una rete locale affidabile.
- **v3**: un nome utente e una password, con autenticazione e cifratura.

**Con ADM**, che chiede solo un **nome utente** e una **password**, basta inserire questi due valori in Home Assistant: i protocolli vengono **rilevati automaticamente**. L'integrazione prova le combinazioni comuni (autenticazione SHA o MD5; cifratura AES, DES o nessuna) con quella password e mantiene quella accettata dal tuo NAS. La cifratura riutilizza la password.

Le *Opzioni avanzate* (chiuse per impostazione predefinita) permettono di imporre i protocolli (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) o una seconda password di cifratura, per un altro agente SNMP v3.

Se in seguito le credenziali v3 vengono rifiutate, Home Assistant propone di reinserirle (riautenticazione). Con v2c, una community errata sembra un NAS spento: la riautenticazione non è possibile.

## Installazione

### Con HACS (consigliato)

1. Fai clic sul pulsante qui sopra, oppure: HACS → ⋮ → **Repository personalizzati** → aggiungi `https://github.com/aubierr/ha-asustor` con il tipo **Integrazione**.
2. Scarica **ASUSTOR NAS** e riavvia Home Assistant.

### Manuale

Copia `custom_components/asustor` nella cartella `config/custom_components/` di Home Assistant, poi riavvia.

## Configurazione

[![Configura l'integrazione.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

Sulla stessa rete, Home Assistant normalmente **rileva il NAS da solo**: scegli **Aggiungi** sul dispositivo rilevato. Un cambio di indirizzo IP viene poi seguito automaticamente e la pagina del dispositivo contiene un link ad ADM. Se un altro NAS risponde all'indirizzo configurato, compare un avviso in **Impostazioni → Riparazioni**.

Oppure: **Impostazioni → Dispositivi e servizi → Aggiungi integrazione → ASUSTOR NAS**, poi compila:

1. **Host** (l'IP del NAS, ad es. `192.168.10.18`), **porta** (`161`) e **versione SNMP**:
   - **v2c** → la **community** configurata in ADM (`public` per impostazione predefinita);
   - **v3** → il **nome utente** e la **password** configurati in ADM.

I dati vengono aggiornati ogni 60 secondi.

### Pulizia automatica

Se un volume, un'interfaccia o un UPS scompare dal NAS (3 letture consecutive), il relativo dispositivo viene rimosso. Una tabella di dischi o volumi **vuota** (lettura non riuscita) non rimuove mai nulla. Puoi anche eliminare manualmente, dalla sua pagina, un dispositivo che non esiste più.

Un **disco** che scompare potrebbe essere guasto: il suo dispositivo viene conservato e compare un avviso in **Impostazioni → Riparazioni**, finché il disco non ritorna o non elimini il dispositivo.

## Opzioni e riconfigurazione

- **Opzioni** (⚙ sull'integrazione): intervallo di aggiornamento (da 10 s a 1 h, 60 s per impostazione predefinita) e interfacce di rete da monitorare. Il salvataggio ricarica l'integrazione.
- **Riconfigura** (⋮ → *Riconfigura*): cambia IP, porta, versione SNMP (v2c ↔ v3) o credenziali senza rimuovere l'integrazione.

## Diagnostica

Nella pagina del dispositivo: ⋮ → **Scarica diagnostica**. Il file contiene i dati letti e un dump della MIB ASUSTOR; IP, community, numero di serie, indirizzi MAC/IP, fuso orario e ID ASUSTOR sono oscurati. Allegalo a una issue per far supportare un altro modello.

## Lingue

Interfaccia e nomi delle entità tradotti in: English, Français, Deutsch, Español, Italiano, Português (PT e BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

Una traduzione da correggere? I file si trovano in `custom_components/asustor/translations/` (e questo README in `README.<lingua>.md`): basta una pull request.

## Compatibilità

Testato su un **AS5202T** (ADM 5.1.4), con i file MIB forniti da quel NAS. Gli OID ASUSTOR (`1.3.6.1.4.1.44738`) possono variare a seconda del modello: i sensori mancanti vengono semplicemente ignorati. I sensori UPS seguono la MIB ufficiale ma non è stato possibile testarli con un UPS reale. Per verificare un modello:

```bash
snmpwalk -v2c -c public <ip-del-nas> 1.3.6.1.4.1.44738
```

Il file MIB si può scaricare da ADM (Servizi → SNMP).

## Risoluzione dei problemi

- **Impossibile connettersi**: verifica che SNMP sia attivo in ADM (vedi [Requisiti](#requirements)), la community o l'utente v3, e che la porta UDP 161 sia raggiungibile da Home Assistant (firewall di ADM, VLAN).
- **«Credenziali non valide» con v3**: verifica nome utente e password impostati in ADM (almeno 8 caratteri). Poiché i protocolli vengono rilevati automaticamente, solo credenziali errate causano questo messaggio.
- **I testi del modulo sono in inglese o non aggiornati**: riavvia Home Assistant dopo l'aggiornamento, poi ricarica la pagina (Ctrl+F5).
- **Sensore mancante**: il tuo modello potrebbe non esporre l'OID corrispondente (vedi Compatibilità).
- **L'utilizzo della CPU è diverso da ADM**: il sensore complessivo indica la media dalla lettura precedente, mentre ADM mostra un valore quasi istantaneo. Confrontalo con l'andamento del grafico di ADM.

## Contribuire

Issue e pull request sono benvenute, in particolare output di `snmpwalk` (o il file di diagnostica) di altri modelli.

### Eseguire i test

I test riproducono le risposte SNMP registrate da un AS5202T (`tests/fixtures/as5202t.json`, dati privati sostituiti): non serve alcun NAS.

```bash
pip install -r requirements_test.txt
pytest
```

Coprono la lettura SNMP (v2c e v3), dispositivi ed entità, sensori binari, velocità di trasferimento, pulizia dei dispositivi, flussi di configurazione (aggiunta, riconfigurazione, riautenticazione, opzioni), diagnostica e la coerenza delle 23 traduzioni. GitHub Actions li esegue a ogni push, insieme a `hassfest` e alla validazione HACS.

> Home Assistant non funziona nativamente su Windows: usa Linux, macOS o WSL per eseguire i test.

## Licenza

Versione 0.1.7 — distribuito con licenza [MIT](LICENSE) © 2026 Kévin Aubier.

> ASUSTOR e il suo logo sono marchi del rispettivo proprietario (ASUSTOR Inc.). Questo progetto è indipendente e non è affiliato né approvato da ASUSTOR; il logo è usato solo per identificare i NAS compatibili.
