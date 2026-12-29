<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.it.md">Italiano</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.pt.md">Português</a> · <b>Português (Brasil)</b> · <a href="README.sv.md">Svenska</a> · <a href="README.da.md">Dansk</a> · <a href="README.nb.md">Norsk</a> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS para Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Versão](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![Licença](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Integração personalizada para monitorar um NAS **ASUSTOR** (ADM) pelo Home Assistant via **SNMP** (o ADM não tem uma API pública documentada). Tudo é local, sem nuvem.

[![Abrir o repositório no HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Recursos

| Categoria | Sensores |
|---|---|
| Sistema | Uso da CPU (geral e por núcleo), memória (uso, total, disponível), swap, carga (1/5/15 min), tempo de atividade, modelo da CPU, status das atualizações do ADM, fuso horário, hora |
| Hardware | Temperatura da CPU e do sistema, velocidade das ventoinhas |
| Volumes | Uso (%), espaço livre/usado/total, status, nível RAID, sistema de arquivos |
| Discos | Temperatura, saúde S.M.A.R.T., status, tamanho; modelo e tipo como atributos |
| Rede | Para `eth*` / `bond*`: bytes recebidos/enviados, **taxa de recebimento/envio (Mbit/s)**, status do link, velocidade; endereços IPv4/IPv6 e MAC do NAS |
| E/S dos discos | Bytes lidos/gravados por disco, se o NAS expuser UCD-DISKIO |
| Nobreak (UPS) | Status, carga da bateria, autonomia, limite de bateria fraca, tensão de entrada, sensibilidade — somente se houver um nobreak conectado |
| Dispositivo | Modelo, versão do ADM, versão do BIOS, número de série |

### Dispositivos

As entidades são agrupadas por dispositivo no Home Assistant:

- **NAS**: sistema, CPU, memória, temperaturas, ventoinhas, rede (endereços) e a entidade de **atualização do firmware ADM**
- **Um dispositivo por disco** (`Disk0`, `Disk1`…): temperatura, saúde S.M.A.R.T., status, tamanho
- **Um dispositivo por volume** (`Volume 1`…): uso, espaço, status, RAID, sistema de arquivos
- **Um dispositivo por interface de rede** (`eth0`, `eth1`, `bond0`…): tráfego acumulado, link, velocidade
- **Um dispositivo de nobreak**, se houver um nobreak conectado

### Sensores binários

Úteis para automações e notificações:

| Dispositivo | Sensor | Ativo quando… |
|---|---|---|
| Disco | **Problema** | saúde S.M.A.R.T. `Risky`/`Dangerous`/`Bad`, ou status `Abnormal` |
| Volume | **Problema** | status `Degraded`, `Failed` ou `Inactive` (uma ressincronização em andamento não conta) |
| Interface | **Conectado** | o link de rede está ativo |
| Nobreak | **Na bateria**, **Bateria fraca** | o nobreak informa `OB` / `LB` |

Cada dispositivo filho fica vinculado ao NAS ("via o NAS").

### Atualização do ADM

A entidade `update` mostra se há uma nova versão do ADM disponível (conforme informado pelo NAS via SNMP). A instalação continua sendo feita pelo ADM: a integração é somente leitura.

Alguns sensores de diagnóstico (endereço MAC, fuso horário, tamanho dos discos etc.) vêm desativados por padrão: ative-os nas configurações da entidade.

Volumes, discos e interfaces são detectados automaticamente.

<a name="requirements"></a>
## Pré-requisitos: ativar o SNMP no NAS

A integração lê o NAS via SNMP, um serviço que vem **desativado por padrão** no ADM. Para ativá-lo:

1. Abra o **ADM** no navegador e faça login com uma conta de administrador.
2. Vá em **Serviços** → **SNMP**.
3. Marque **Ativar serviço SNMP**.
4. Escolha como o Home Assistant vai se autenticar (você pode marcar os dois):
   - **SNMP Service V1 / SNMP V2**: informe uma **Comunidade** (`public` por padrão; é melhor usar outro valor). É a opção mais simples.
   - **SNMP Service V3**: informe um **Nome de usuário** e uma **Senha** (mínimo de 8 caracteres) e confirme a senha. Mais seguro, veja [SNMP v2c ou v3](#snmp-version).
5. Deixe *Nível de trap* e *Endereço de trap* como estão: eles enviam alertas para um servidor de monitoramento, não para o Home Assistant.
6. Clique em **Aplicar**. O ADM confirma assim que o serviço for iniciado.

Se você usa o **firewall do ADM** (*Configurações* → *Segurança* → *Firewall*), libere a **porta UDP 161** a partir do endereço IP do Home Assistant.

> Para limitar a exposição, prefira uma comunidade personalizada (ou SNMP v3) e restrinja o acesso ao IP do Home Assistant.

<a name="snmp-version"></a>
### SNMP v2c ou v3

- **v2c**: uma comunidade (enviada em texto puro pela rede). Simples, adequado para uma rede local confiável.
- **v3**: um nome de usuário e uma senha, com autenticação e criptografia.

**Com o ADM**, que pede apenas um **nome de usuário** e uma **senha**, basta informar esses dois valores no Home Assistant: os protocolos são **detectados automaticamente**. A integração testa as combinações mais comuns (autenticação SHA ou MD5; criptografia AES, DES ou nenhuma) com essa senha e fica com a que o seu NAS aceitar. A criptografia reutiliza a senha.

As *Opções avançadas* (recolhidas por padrão) permitem forçar os protocolos (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) ou uma segunda senha de criptografia, para outro agente SNMP v3.

Se as credenciais v3 forem recusadas mais tarde, o Home Assistant oferece a opção de informá-las novamente (reautenticação). Com v2c, uma comunidade errada parece um NAS desligado: não é possível reautenticar.

## Instalação

### Pelo HACS (recomendado)

1. Clique no botão acima, ou: HACS → ⋮ → **Repositórios personalizados** → adicione `https://github.com/aubierr/ha-asustor` com o tipo **Integração**.
2. Baixe **ASUSTOR NAS** e reinicie o Home Assistant.

### Manual

Copie `custom_components/asustor` para a pasta `config/custom_components/` do Home Assistant e reinicie.

## Configuração

[![Configurar a integração.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

Na mesma rede, o Home Assistant normalmente **descobre o NAS sozinho**: escolha **Adicionar** no dispositivo descoberto. Mudanças de endereço IP passam a ser seguidas automaticamente, e a página do dispositivo tem um link para o ADM. Se outro NAS responder no endereço configurado, um alerta aparece em **Configurações → Reparos**.

Ou: **Configurações → Dispositivos e serviços → Adicionar integração → ASUSTOR NAS**, e preencha:

1. **Host** (o IP do NAS, por ex. `192.168.10.18`), **porta** (`161`) e **versão SNMP**:
   - **v2c** → a **comunidade** configurada no ADM (`public` por padrão);
   - **v3** → o **nome de usuário** e a **senha** configurados no ADM.

Os dados são atualizados a cada 60 segundos.

### Limpeza automática

Se um volume, interface ou nobreak sumir do NAS (3 leituras seguidas), o dispositivo correspondente é removido. Uma tabela de discos ou volumes **vazia** (leitura com falha) nunca remove nada. Você também pode excluir manualmente, pela página dele, um dispositivo que não existe mais.

Um **disco** que some pode ter falhado: o dispositivo dele é mantido e um alerta aparece em **Configurações → Reparos**, até o disco voltar ou você excluir o dispositivo.

## Opções e reconfiguração

- **Opções** (⚙ na integração): intervalo de atualização (de 10 s a 1 h, 60 s por padrão) e interfaces de rede a acompanhar. Salvar recarrega a integração.
- **Reconfigurar** (⋮ → *Reconfigurar*): alterar o IP, a porta, a versão SNMP (v2c ↔ v3) ou as credenciais sem remover a integração.

## Diagnóstico

Na página do dispositivo: ⋮ → **Baixar diagnósticos**. O arquivo contém os dados lidos e um dump da MIB da ASUSTOR; o IP, a comunidade, o número de série, os endereços MAC/IP, o fuso horário e o identificador ASUSTOR são ocultados. Anexe-o a uma issue para que outro modelo passe a ser suportado.

## Idiomas

Interface e nomes das entidades traduzidos para: English, Français, Deutsch, Español, Italiano, Português (PT e BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

Encontrou uma tradução para corrigir? Os arquivos ficam em `custom_components/asustor/translations/` (e este README em `README.<idioma>.md`): basta um pull request.

## Compatibilidade

Testado em um **AS5202T** (ADM 5.1.4), com os arquivos MIB fornecidos por esse NAS. Os OIDs da ASUSTOR (`1.3.6.1.4.1.44738`) podem variar conforme o modelo: sensores ausentes são simplesmente ignorados. Os sensores de nobreak seguem a MIB oficial, mas não puderam ser testados com um nobreak real. Para verificar um modelo:

```bash
snmpwalk -v2c -c public <ip-do-nas> 1.3.6.1.4.1.44738
```

O arquivo MIB pode ser baixado no ADM (Serviços → SNMP).

## Solução de problemas

- **Não é possível conectar**: verifique se o SNMP está ativado no ADM (veja [Pré-requisitos](#requirements)), a comunidade ou o usuário v3, e se a porta UDP 161 está acessível a partir do Home Assistant (firewall do ADM, VLAN).
- **"Credenciais inválidas" no v3**: verifique o nome de usuário e a senha configurados no ADM (mínimo de 8 caracteres). Como os protocolos são detectados automaticamente, só credenciais erradas causam essa mensagem.
- **Os textos do formulário estão em inglês ou desatualizados**: reinicie o Home Assistant após a atualização e recarregue a página (Ctrl+F5).
- **Sensor ausente**: talvez o seu modelo não exponha o OID correspondente (veja Compatibilidade).
- **O uso de CPU difere do ADM**: o sensor geral mostra a média desde a leitura anterior, enquanto o ADM mostra um valor quase instantâneo. Compare-o com a tendência do gráfico do ADM.

## Contribuir

Issues e pull requests são bem-vindos, principalmente saídas do `snmpwalk` (ou o arquivo de diagnóstico) de outros modelos.

### Executar os testes

Os testes reproduzem respostas SNMP gravadas de um AS5202T (`tests/fixtures/as5202t.json`, dados privados substituídos): não é preciso ter um NAS.

```bash
pip install -r requirements_test.txt
pytest
```

Eles cobrem a leitura SNMP (v2c e v3), dispositivos e entidades, sensores binários, taxa de transferência, limpeza de dispositivos, fluxos de configuração (adição, reconfiguração, reautenticação, opções), diagnósticos e a consistência das 23 traduções. O GitHub Actions os executa a cada push, junto com o `hassfest` e a validação do HACS.

> O Home Assistant não roda nativamente no Windows: use Linux, macOS ou WSL para executar os testes.

## Licença

Versão 0.1.7 — distribuído sob a licença [MIT](LICENSE) © 2026 Kévin Aubier.

> ASUSTOR e seu logotipo são marcas do seu proprietário (ASUSTOR Inc.). Este projeto é independente e não é afiliado nem endossado pela ASUSTOR; o logotipo é usado apenas para identificar os NAS compatíveis.
