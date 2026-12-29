<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <b>Español</b> · <a href="README.it.md">Italiano</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.pt.md">Português</a> · <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.sv.md">Svenska</a> · <a href="README.da.md">Dansk</a> · <a href="README.nb.md">Norsk</a> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <a href="README.zh-Hans.md">简体中文</a>
</p>

# ASUSTOR NAS para Home Assistant

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![Versión](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![Licencia](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

Integración personalizada para supervisar un NAS **ASUSTOR** (ADM) desde Home Assistant mediante **SNMP** (ADM no tiene una API pública documentada). Todo es local, sin nube.

[![Abrir el repositorio en HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## Funciones

| Categoría | Sensores |
|---|---|
| Sistema | Uso de CPU (global y por núcleo), memoria (uso, total, disponible), swap, carga (1/5/15 min), tiempo en funcionamiento, modelo de CPU, estado de actualizaciones de ADM, zona horaria, hora |
| Hardware | Temperatura de CPU y del sistema, velocidad de los ventiladores |
| Volúmenes | Uso (%), espacio libre/usado/total, estado, nivel RAID, sistema de archivos |
| Discos | Temperatura, salud S.M.A.R.T., estado, tamaño; modelo y tipo como atributos |
| Red | Para `eth*` / `bond*`: bytes recibidos/enviados, **velocidad de recepción/transmisión (Mbit/s)**, estado del enlace, velocidad; direcciones IPv4/IPv6 y MAC del NAS |
| E/S de discos | Bytes leídos/escritos por disco, si el NAS expone UCD-DISKIO |
| SAI (UPS) | Estado, carga de la batería, autonomía, umbral de batería baja, tensión de entrada, sensibilidad — solo si hay un SAI conectado |
| Dispositivo | Modelo, versión de ADM, versión de BIOS, número de serie |

### Dispositivos

Las entidades se agrupan por dispositivo en Home Assistant:

- **NAS**: sistema, CPU, memoria, temperaturas, ventiladores, red (direcciones) y la entidad de **actualización del firmware ADM**
- **Un dispositivo por disco** (`Disk0`, `Disk1`…): temperatura, salud S.M.A.R.T., estado, tamaño
- **Un dispositivo por volumen** (`Volume 1`…): uso, espacio, estado, RAID, sistema de archivos
- **Un dispositivo por interfaz de red** (`eth0`, `eth1`, `bond0`…): tráfico acumulado, enlace, velocidad
- **Un dispositivo SAI**, si hay un SAI conectado

### Sensores binarios

Útiles para automatizaciones y notificaciones:

| Dispositivo | Sensor | Activo cuando… |
|---|---|---|
| Disco | **Problema** | salud S.M.A.R.T. `Risky`/`Dangerous`/`Bad`, o estado `Abnormal` |
| Volumen | **Problema** | estado `Degraded`, `Failed` o `Inactive` (una resincronización en curso no cuenta) |
| Interfaz | **Conectado** | el enlace de red está activo |
| SAI | **Con batería**, **Batería baja** | el SAI indica `OB` / `LB` |

Cada dispositivo hijo está vinculado al NAS («a través del NAS»).

### Actualización de ADM

La entidad `update` indica si hay una nueva versión de ADM disponible (según lo que informa el NAS por SNMP). La instalación se sigue haciendo desde ADM: la integración es de solo lectura.

Algunos sensores de diagnóstico (dirección MAC, zona horaria, tamaño de los discos, etc.) están desactivados por defecto: actívalos desde los ajustes de la entidad.

Los volúmenes, discos e interfaces se detectan automáticamente.

<a name="requirements"></a>
## Requisitos: activar SNMP en el NAS

La integración lee el NAS por SNMP, un servicio que está **desactivado por defecto** en ADM. Para activarlo:

1. Abre **ADM** en el navegador e inicia sesión con una cuenta de administrador.
2. Ve a **Servicios** → **SNMP**.
3. Marca **Habilitar servicio SNMP**.
4. Elige cómo se autenticará Home Assistant (puedes marcar ambos):
   - **SNMP Service V1 / SNMP V2**: introduce una **Comunidad** (`public` por defecto; mejor usar otro valor). Es la opción más sencilla.
   - **SNMP Service V3**: introduce un **Nombre de usuario** y una **Contraseña** (mínimo 8 caracteres) y confirma la contraseña. Más seguro, consulta [SNMP v2c o v3](#snmp-version).
5. Deja *Nivel de trap* y *Dirección de trap* como están: sirven para enviar alertas a un servidor de supervisión, no a Home Assistant.
6. Haz clic en **Aplicar**. ADM lo confirma cuando el servicio se ha iniciado.

Si usas el **cortafuegos de ADM** (*Preferencias* → *Seguridad* → *Cortafuegos*), permite el **puerto UDP 161** desde la dirección IP de Home Assistant.

> Para limitar la exposición, usa una comunidad personalizada (o SNMP v3) y restringe el acceso a la IP de Home Assistant.

<a name="snmp-version"></a>
### SNMP v2c o v3

- **v2c**: una comunidad (se envía en texto claro por la red). Sencillo, adecuado para una red local de confianza.
- **v3**: un usuario y una contraseña, con autenticación y cifrado.

**Con ADM**, que solo pide un **nombre de usuario** y una **contraseña**, basta con introducir esos dos valores en Home Assistant: los protocolos se **detectan automáticamente**. La integración prueba las combinaciones habituales (autenticación SHA o MD5; cifrado AES, DES o ninguno) con esa contraseña y se queda con la que acepta tu NAS. El cifrado reutiliza la contraseña.

Las *Opciones avanzadas* (plegadas por defecto) permiten imponer los protocolos (MD5, SHA, SHA-224/256/384/512; DES, 3DES, AES-128/192/256) o una segunda contraseña de cifrado, para otro agente SNMP v3.

Si más adelante se rechazan las credenciales v3, Home Assistant propone volver a introducirlas (reautenticación). Con v2c, una comunidad incorrecta parece un NAS apagado: no es posible la reautenticación.

## Instalación

### Con HACS (recomendado)

1. Haz clic en el botón de arriba, o: HACS → ⋮ → **Repositorios personalizados** → añade `https://github.com/aubierr/ha-asustor` con el tipo **Integración**.
2. Descarga **ASUSTOR NAS** y reinicia Home Assistant.

### Manual

Copia `custom_components/asustor` en la carpeta `config/custom_components/` de Home Assistant y reinicia.

## Configuración

[![Configurar la integración.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

En la misma red, Home Assistant normalmente **descubre el NAS por sí solo**: elige **Añadir** en el dispositivo descubierto. Los cambios de dirección IP se siguen entonces automáticamente y la página del dispositivo enlaza con ADM. Si otro NAS responde en la dirección configurada, aparece una alerta en **Ajustes → Reparaciones**.

O bien: **Ajustes → Dispositivos y servicios → Añadir integración → ASUSTOR NAS**, y rellena:

1. **Host** (la IP del NAS, p. ej. `192.168.10.18`), **puerto** (`161`) y **versión SNMP**:
   - **v2c** → la **comunidad** configurada en ADM (`public` por defecto);
   - **v3** → el **nombre de usuario** y la **contraseña** configurados en ADM.

Los datos se actualizan cada 60 segundos.

### Limpieza automática

Si un volumen, interfaz o SAI desaparece del NAS (3 lecturas seguidas), se elimina su dispositivo. Una tabla de discos o volúmenes **vacía** (lectura fallida) nunca elimina nada. También puedes eliminar a mano, desde su página, un dispositivo que ya no existe.

Un **disco** que desaparece puede haber fallado: su dispositivo se conserva y aparece una alerta en **Ajustes → Reparaciones**, hasta que el disco vuelva o elimines su dispositivo.

## Opciones y reconfiguración

- **Opciones** (⚙ en la integración): intervalo de actualización (de 10 s a 1 h, 60 s por defecto) e interfaces de red que se siguen. Al guardar se recarga la integración.
- **Reconfigurar** (⋮ → *Reconfigurar*): cambiar la IP, el puerto, la versión SNMP (v2c ↔ v3) o las credenciales sin eliminar la integración.

## Diagnóstico

En la página del dispositivo: ⋮ → **Descargar diagnósticos**. El archivo contiene los datos leídos y un volcado de la MIB de ASUSTOR; la IP, la comunidad, el número de serie, las direcciones MAC/IP, la zona horaria y el identificador ASUSTOR se ocultan. Adjúntalo a una issue para que se admita otro modelo.

## Idiomas

Interfaz y nombres de entidades traducidos a: English, Français, Deutsch, Español, Italiano, Português (PT y BR), Nederlands, Polski, Русский, Українська, Türkçe, Čeština, Svenska, Dansk, Norsk bokmål, Suomi, Magyar, Română, 日本語, 한국어, 简体中文, 繁體中文, Tiếng Việt.

¿Hay que corregir una traducción? Los archivos están en `custom_components/asustor/translations/` (y este README en `README.<idioma>.md`): basta con una pull request.

## Compatibilidad

Probado en un **AS5202T** (ADM 5.1.4), con los archivos MIB que proporciona ese NAS. Los OID de ASUSTOR (`1.3.6.1.4.1.44738`) pueden variar según el modelo: los sensores ausentes simplemente se omiten. Los sensores del SAI siguen la MIB oficial, pero no se han podido probar con un SAI real. Para comprobar un modelo:

```bash
snmpwalk -v2c -c public <ip-del-nas> 1.3.6.1.4.1.44738
```

El archivo MIB se puede descargar desde ADM (Servicios → SNMP).

## Solución de problemas

- **No se puede conectar**: comprueba que SNMP está activado en ADM (consulta [Requisitos](#requirements)), la comunidad o el usuario v3, y que el puerto UDP 161 es accesible desde Home Assistant (cortafuegos de ADM, VLAN).
- **«Credenciales no válidas» con v3**: comprueba el nombre de usuario y la contraseña configurados en ADM (mínimo 8 caracteres). Como los protocolos se detectan automáticamente, solo unas credenciales erróneas provocan este mensaje.
- **Los textos del formulario están en inglés o desactualizados**: reinicia Home Assistant tras la actualización y recarga la página (Ctrl+F5).
- **Falta un sensor**: puede que tu modelo no exponga el OID correspondiente (consulta Compatibilidad).
- **El uso de CPU difiere de ADM**: el sensor global muestra la media desde la lectura anterior, mientras que ADM muestra un valor casi instantáneo. Compáralo con la tendencia del gráfico de ADM.

## Contribuir

Las issues y pull requests son bienvenidas, sobre todo salidas de `snmpwalk` (o el archivo de diagnóstico) de otros modelos.

### Ejecutar las pruebas

Las pruebas reproducen respuestas SNMP grabadas de un AS5202T (`tests/fixtures/as5202t.json`, con los datos privados sustituidos): no hace falta ningún NAS.

```bash
pip install -r requirements_test.txt
pytest
```

Cubren la lectura SNMP (v2c y v3), dispositivos y entidades, sensores binarios, velocidad, limpieza de dispositivos, flujos de configuración (alta, reconfiguración, reautenticación, opciones), diagnósticos y la coherencia de las 23 traducciones. GitHub Actions las ejecuta en cada push, junto con `hassfest` y la validación de HACS.

> Home Assistant no funciona de forma nativa en Windows: usa Linux, macOS o WSL para ejecutar las pruebas.

## Licencia

Versión 0.1.7 — distribuido bajo licencia [MIT](LICENSE) © 2026 Kévin Aubier.

> ASUSTOR y su logotipo son marcas de su propietario (ASUSTOR Inc.). Este proyecto es independiente y no está afiliado ni respaldado por ASUSTOR; el logotipo solo se usa para identificar los NAS compatibles.
