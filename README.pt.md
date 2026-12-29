<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.it.md">Italiano</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <b>Português</b> · <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.sv.md">Svenska</a> · <a href="README.da.md">Dansk</a> · <a href="README.nb.md">Norsk</a> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS para o Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Versão](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![Licença](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Integração personalizada para monitorizar um NAS **ASUSTOR** (ADM) a partir do Home Assistant através de **SNMP** (o ADM não tem uma API pública documentada). Tudo é local, sem nuvem.

[![Abrir o repositório no HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Funcionalidades

| Categoria | Sensores |
|---|---|
| Sistema | Utilização da CPU (global e por núcleo), memória (utilização, total, disponível), swap, carga (1/5/15 min), tempo de atividade, modelo da CPU, estado das atualizações do ADM, fuso horário, hora |
| Hardware | Temperatura da CPU e do sistema, velocidade das ventoinhas |
| Volumes | Utilização (%), espaço livre/utilizado/total, estado, nível RAID, sistema de ficheiros |
| Discos | Temperatura, saúde S.M.A.R.T., estado, tamanho; modelo e tipo como atributos |
| Rede | Para `eth*` / `bond*`: bytes recebidos/enviados, **débito de receção/envio (Mbit/s)**, estado da ligação, velocidade; endereços IPv4/IPv6 e MAC do NAS |
| E/S dos discos | Bytes lidos/escritos por disco, se o NAS expuser UCD-DISKIO |
| UPS | Estado, carga da bateria, autonomia, limiar de bateria fraca, tensão de entrada, sensibilidade — apenas se estiver ligada uma UPS |
| Dispositivo | Modelo, versão do ADM, versão do BIOS, número de série |

### Dispositivos

As entidades estão agrupadas por dispositivo no Home Assistant:

- **NAS**: sistema, CPU, memória, temperaturas, ventoinhas, rede (endereços) e a entidade de **atualização do firmware ADM**
- **Um dispositivo por disco** (`Disk0`, `Disk1`…): temperatura, saúde S.M.A.R.T., estado, tamanho
- **Um dispositivo por volume** (`Volume 1`…): utilização, espaço, estado, RAID, sistema de ficheiros
- **Um dispositivo por interface de rede** (`eth0`, `eth1`, `bond0`…): tráfego acumulado, ligação, velocidade
- **Um dispositivo UPS**, se estiver ligada uma UPS

### Sensores binários

Úteis para automatizações e notificações:

| Dispositivo | Sensor | Ativo quando… |
|---|---|---|
| Disco | **Problema** | saúde S.M.A.R.T. `Risky`/`Dangerous`/`Bad`, ou estado `Abnormal` |
| Volume | **Problema** | estado `Degraded`, `Failed` ou `Inactive` (uma ressincronização em curso não conta) |
| Interface | **Ligado** | a ligação de rede está ativa |
| UPS | **Em bateria**, **Bateria fraca** | a UPS indica `OB` / `LB` |

Cada dispositivo filho está associado ao NAS («através do NAS»).

### Atualização do ADM

A entidade `update` indica se há uma nova versão do ADM disponível (conforme indicado pelo NAS via SNMP). A instalação continua a ser feita no ADM: a integração é só de leitura.

Alguns sensores de diagnóstico (endereço MAC, fuso horário, tamanho dos discos, etc.) estão desativados por predefinição: ative-os nas definições da entidade.

Os volumes, discos e interfaces são detetados automaticamente.

<a name="requirements"></a>
## Requisitos: ativar o SNMP no NAS

A integração lê o NAS por SNMP, um serviço que está **desativado por predefinição** no ADM. Para o ativar:

1. Abra o **ADM** no navegador e inicie sessão com uma conta de administrador.
2. Vá a **Serviços** → **SNMP**.
3. Marque **Ativar serviço SNMP**.
4. Escolha como o Home Assistant se vai autenticar (pode marcar ambos):
   - **SNMP Service V1 / SNMP V2**: introduza uma **Comunidade** (`public` por predefinição; é melhor usar outro valor). É a opção mais simples.
   - **SNMP Service V3**: introduza um **Nome de utilizador** e uma **Palavra-passe** (mínimo de 8 caracteres) e confirme a palavra-passe. Mais seguro, veja [SNMP v2c ou v3](#snmp-version).
5. Deixe *Nível de trap* e *Endereço de trap* como estão: servem para enviar alertas a um servidor de monitorização, não ao Home Assistant.
6. Clique em **Aplicar**. O ADM confirma assim que o serviço arrancar.

Se usar a **firewall do ADM** (*Definições* → *Segurança* → *Firewall*), permita a **porta UDP 161** a partir do endereço IP do Home Assistant.

> Para limitar a exposição, prefira uma comunidade personalizada (ou SNMP v3) e restrinja o acesso ao IP do Home Assistant.

<a name="snmp-version"></a>
### SNMP v2c ou v3

- **v2c**: uma comunidade (enviada em texto simples na rede). Simples, adequado a uma rede local de confiança.
- **v3**: um nome de utilizador e uma palavra-passe, com autenticação e encriptação.

**Com o ADM**, que só pede um **nome de utilizador** e uma **palavra-passe**, basta introduzir estes dois valores no Home Assistant: os protocolos são **detetados automaticamente**. A integração experimenta as combinações habituais (autenticação SHA ou MD5; encriptação AES, DES ou nenhuma) com essa palavra-passe e fica com a que o seu NAS aceitar. A encriptação reutiliza a palavra-passe.

As *Opções avançadas* (recolhidas por predefinição) permitem impor os protocolos (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) ou uma segunda palavra-passe de encriptação, para outro agente SNMP v3.

Se as credenciais v3 forem recusadas mais tarde, o Home Assistant propõe voltar a introduzi-las (reautenticação). Com v2c, uma comunidade errada parece um NAS desligado: a reautenticação não é possível.

## Instalação

### Através do HACS (recomendado)

1. Clique no botão acima, ou: HACS → ⋮ → **Repositórios personalizados** → adicione `https://github.com/aubierr/ha-asustor` com o tipo **Integração**.
2. Transfira **ASUSTOR NAS** e reinicie o Home Assistant.

### Manual

Copie `custom_components/asustor` para a pasta `config/custom_components/` do Home Assistant e reinicie.

## Configuração

[![Configurar a integração.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

Na mesma rede, o Home Assistant normalmente **descobre o NAS sozinho**: escolha **Adicionar** no dispositivo descoberto. As mudanças de endereço IP passam a ser seguidas automaticamente e a página do dispositivo tem uma ligação para o ADM. Se outro NAS responder no endereço configurado, surge um alerta em **Definições → Reparações**.

Ou: **Definições → Dispositivos e serviços → Adicionar integração → ASUSTOR NAS**, e preencha:

1. **Anfitrião** (o IP do NAS, p. ex. `192.168.10.18`), **porta** (`161`) e **versão SNMP**:
   - **v2c** → a **comunidade** configurada no ADM (`public` por predefinição);
   - **v3** → o **nome de utilizador** e a **palavra-passe** configurados no ADM.

Os dados são atualizados a cada 60 segundos.

### Limpeza automática

Se um volume, interface ou UPS desaparecer do NAS (3 leituras consecutivas), o respetivo dispositivo é removido. Uma tabela de discos ou volumes **vazia** (leitura falhada) nunca remove nada. Também pode eliminar manualmente, a partir da sua página, um dispositivo que já não existe.

Um **disco** que desaparece pode ter avariado: o seu dispositivo é mantido e surge um alerta em **Definições → Reparações**, até o disco voltar ou eliminar o dispositivo.

## Opções e reconfiguração

- **Opções** (⚙ na integração): intervalo de atualização (10 s a 1 h, 60 s por predefinição) e interfaces de rede a acompanhar. Guardar recarrega a integração.
- **Reconfigurar** (⋮ → *Reconfigurar*): alterar o IP, a porta, a versão SNMP (v2c ↔ v3) ou as credenciais sem remover a integração.

## Diagnóstico

Na página do dispositivo: ⋮ → **Transferir diagnósticos**. O ficheiro contém os dados lidos e um dump da MIB ASUSTOR; o IP, a comunidade, o número de série, os endereços MAC/IP, o fuso horário e o identificador ASUSTOR são ocultados. Anexe-o a uma issue para que outro modelo passe a ser suportado.

## Idiomas

Interface e nomes das entidades traduzidos para: English, Français, Deutsch, Español, Italiano, Português (PT e BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

Uma tradução a corrigir? Os ficheiros estão em `custom_components/asustor/translations/` (e este README em `README.<idioma>.md`): basta um pull request.

## Compatibilidade

Testado num **AS5202T** (ADM 5.1.4), com os ficheiros MIB fornecidos por esse NAS. Os OID da ASUSTOR (`1.3.6.1.4.1.44738`) podem variar consoante o modelo: os sensores em falta são simplesmente ignorados. Os sensores da UPS seguem a MIB oficial, mas não puderam ser testados com uma UPS real. Para verificar um modelo:

```bash
snmpwalk -v2c -c public <ip-do-nas> 1.3.6.1.4.1.44738
```

O ficheiro MIB pode ser transferido no ADM (Serviços → SNMP).

## Resolução de problemas

- **Não é possível ligar**: verifique se o SNMP está ativado no ADM (veja [Requisitos](#requirements)), a comunidade ou o utilizador v3, e se a porta UDP 161 está acessível a partir do Home Assistant (firewall do ADM, VLAN).
- **«Credenciais inválidas» em v3**: verifique o nome de utilizador e a palavra-passe definidos no ADM (mínimo de 8 caracteres). Como os protocolos são detetados automaticamente, só credenciais erradas provocam esta mensagem.
- **Os textos do formulário estão em inglês ou desatualizados**: reinicie o Home Assistant após a atualização e recarregue a página (Ctrl+F5).
- **Sensor em falta**: o seu modelo pode não expor o OID correspondente (veja Compatibilidade).
- **A utilização da CPU difere do ADM**: o sensor global indica a média desde a leitura anterior, enquanto o ADM mostra um valor quase instantâneo. Compare-o com a tendência do gráfico do ADM.

## Contribuir

Issues e pull requests são bem-vindos, sobretudo saídas de `snmpwalk` (ou o ficheiro de diagnóstico) de outros modelos.

### Executar os testes

Os testes reproduzem respostas SNMP gravadas de um AS5202T (`tests/fixtures/as5202t.json`, dados privados substituídos): não é preciso nenhum NAS.

```bash
pip install -r requirements_test.txt
pytest
```

Cobrem a leitura SNMP (v2c e v3), dispositivos e entidades, sensores binários, débito, limpeza de dispositivos, fluxos de configuração (adição, reconfiguração, reautenticação, opções), diagnósticos e a coerência das 23 traduções. O GitHub Actions executa-os a cada push, juntamente com o `hassfest` e a validação HACS.

> O Home Assistant não funciona nativamente no Windows: use Linux, macOS ou WSL para executar os testes.

## Licença

Versão 0.1.7 — distribuído sob a licença [MIT](LICENSE) © 2026 Kévin Aubier.

> ASUSTOR e o respetivo logótipo são marcas do seu proprietário (ASUSTOR Inc.). Este projeto é independente e não é afiliado nem aprovado pela ASUSTOR; o logótipo é usado apenas para identificar os NAS compatíveis.
