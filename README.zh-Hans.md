<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/asustor-logo-white.svg">
    <img src="assets/asustor-logo-dark.svg" alt="ASUSTOR" width="260">
  </picture>
</p>

<p align="center">
<a href="README.md">English</a> · <a href="README.fr.md">Français</a> · <a href="README.de.md">Deutsch</a> · <a href="README.es.md">Español</a> · <a href="README.it.md">Italiano</a> · <a href="README.nl.md">Nederlands</a> · <a href="README.pl.md">Polski</a> · <a href="README.pt.md">Português</a> · <a href="README.pt-BR.md">Português (Brasil)</a> · <a href="README.sv.md">Svenska</a> · <a href="README.da.md">Dansk</a> · <a href="README.nb.md">Norsk</a> · <a href="README.cs.md">Čeština</a> · <a href="README.ru.md">Русский</a> · <a href="README.uk.md">Українська</a> · <b>简体中文</b>
</p>

# 适用于 Home Assistant 的 ASUSTOR NAS 集成

[![HACS Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Tests](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/tests.yml)
[![Validate](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml/badge.svg)](https://github.com/aubierr/ha-asustor/actions/workflows/validate.yml)
[![版本](https://img.shields.io/github/v/release/aubierr/ha-asustor)](https://github.com/aubierr/ha-asustor/releases)
[![许可证](https://img.shields.io/github/license/aubierr/ha-asustor)](LICENSE)

通过 **SNMP** 在 Home Assistant 中监控 **ASUSTOR**（华芸）NAS（ADM）的自定义集成（ADM 没有公开文档的 API）。全部在本地运行，无需云服务。

[![在 HACS 中打开仓库。](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=aubierr&repository=ha-asustor&category=integration)

## 功能

| 类别 | 传感器 |
|---|---|
| 系统 | CPU 使用率（总体及每个核心）、内存（使用率、总量、可用）、交换空间、负载（1/5/15 分钟）、运行时间、CPU 型号、ADM 更新状态、时区、时间 |
| 硬件 | CPU 和系统温度、风扇转速 |
| 存储卷 | 使用率（%）、可用/已用/总空间、状态、RAID 级别、文件系统 |
| 硬盘 | 温度、S.M.A.R.T. 健康状况、状态、容量；型号和类型作为属性 |
| 网络 | 针对 `eth*` / `bond*`：接收/发送字节数、**接收/发送速率（Mbit/s）**、链路状态、速度；NAS 的 IPv4/IPv6 和 MAC 地址 |
| 硬盘 I/O | 每块硬盘的读取/写入字节数（如果 NAS 提供 UCD-DISKIO） |
| UPS | 状态、电池电量、剩余续航、低电量阈值、输入电压、灵敏度——仅在连接 UPS 时提供 |
| 设备 | 型号、ADM 版本、BIOS 版本、序列号 |

### 设备

实体在 Home Assistant 中按设备分组：

- **NAS**：系统、CPU、内存、温度、风扇、网络（地址）以及 **ADM 固件更新**实体
- **每块硬盘一个设备**（`Disk0`、`Disk1`…）：温度、S.M.A.R.T. 健康状况、状态、容量
- **每个存储卷一个设备**（`Volume 1`…）：使用率、空间、状态、RAID、文件系统
- **每个网络接口一个设备**（`eth0`、`eth1`、`bond0`…）：累计流量、链路、速度
- **一个 UPS 设备**（如果连接了 UPS）

### 二元传感器

便于自动化和通知：

| 设备 | 传感器 | 开启条件 |
|---|---|---|
| 硬盘 | **问题** | S.M.A.R.T. 健康状况为 `Risky`/`Dangerous`/`Bad`，或状态为 `Abnormal` |
| 存储卷 | **问题** | 状态为 `Degraded`、`Failed` 或 `Inactive`（正在进行的重新同步不计入） |
| 接口 | **已连接** | 网络链路已连通 |
| UPS | **使用电池**、**电池电量低** | UPS 报告 `OB` / `LB` |

每个子设备都关联到 NAS（"通过 NAS"）。

### ADM 更新

`update` 实体显示是否有新的 ADM 版本可用（由 NAS 通过 SNMP 报告）。安装仍需在 ADM 中进行：本集成只读。

部分诊断传感器（MAC 地址、时区、硬盘容量等）默认处于禁用状态：可在实体设置中启用。

存储卷、硬盘和网络接口会被自动发现。

<a name="requirements"></a>
## 前提条件：在 NAS 上启用 SNMP

本集成通过 SNMP 读取 NAS 数据，而该服务在 ADM 中**默认关闭**。启用方法如下：

1. 在浏览器中打开 **ADM**，使用管理员帐户登录。
2. 进入 **服务** → **SNMP**。
3. 勾选 **启用 SNMP 服务**。
4. 选择 Home Assistant 的认证方式（可以同时勾选两者）：
   - **SNMP Service V1 / SNMP V2**：输入 **团体名（Community）**（默认 `public`，建议改用自定义值）。这是最简单的方式。
   - **SNMP Service V3**：输入 **用户名** 和 **密码**（至少 8 个字符），然后确认密码。更安全，参见 [SNMP v2c 还是 v3](#snmp-version)。
5. *Trap 级别* 和 *Trap 地址* 保持不变：它们用于向监控服务器发送告警，而不是发送给 Home Assistant。
6. 点击 **套用**。服务启动后 ADM 会给出确认。

如果启用了 **ADM 防火墙**（*偏好设置* → *安全* → *防火墙*），请允许来自 Home Assistant IP 地址的 **UDP 161 端口**。

> 为降低暴露风险，建议使用自定义团体名（或 SNMP v3），并将访问限制为 Home Assistant 的 IP 地址。

<a name="snmp-version"></a>
### SNMP v2c 还是 v3

- **v2c**：一个团体名（在网络上以明文传输）。简单，适合可信的局域网。
- **v3**：用户名和密码，支持认证和加密。

**对于 ADM**，它只要求 **用户名** 和 **密码**，只需在 Home Assistant 中输入这两项即可：协议会**自动检测**。本集成会使用该密码尝试常见组合（SHA 或 MD5 认证；AES、DES 或不加密），并保留 NAS 接受的组合。加密沿用同一密码。

*高级选项*（默认折叠）可强制指定协议（MD5、SHA、SHA-224/256/384/512；DES、3DES、AES-128/192/256）或单独的加密密码，适用于其他 SNMP v3 代理。

如果之后 v3 凭据被拒绝，Home Assistant 会提示重新输入（重新认证）。使用 v2c 时，错误的团体名看起来就像 NAS 已关机：无法进行重新认证。

## 安装

### 通过 HACS（推荐）

1. 点击上方按钮，或：HACS → ⋮ → **自定义存储库** → 添加 `https://github.com/aubierr/ha-asustor`，类别选择 **集成**。
2. 下载 **ASUSTOR NAS** 并重启 Home Assistant。

### 手动安装

将 `custom_components/asustor` 复制到 Home Assistant 的 `config/custom_components/` 目录，然后重启。

## 配置

[![设置集成。](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=asustor)

在同一网络中，Home Assistant 通常会**自动发现 NAS**：在发现的设备上选择**添加**即可。之后 IP 地址变化会自动跟随，设备页面也会提供 ADM 链接。如果配置的地址由另一台 NAS 响应，**设置 → 修复**中会显示警报。

或者：**设置 → 设备与服务 → 添加集成 → ASUSTOR NAS**，然后填写：

1. **主机**（NAS 的 IP，例如 `192.168.10.18`）、**端口**（`161`）和 **SNMP 版本**：
   - **v2c** → 在 ADM 中设置的**团体名**（默认 `public`）；
   - **v3** → 在 ADM 中设置的**用户名**和**密码**。

数据每 60 秒刷新一次。

### 自动清理

如果某个存储卷、网络接口或 UPS 从 NAS 中消失（连续 3 次读取），其对应设备会被删除。**空的**硬盘或存储卷表（读取失败）绝不会删除任何内容。你也可以在设备页面中手动删除已不存在的设备。

消失的**硬盘**可能已损坏：其设备会保留，并在**设置 → 修复**中显示警报，直到硬盘恢复或你删除该设备。

## 选项与重新配置

- **选项**（集成上的 ⚙）：刷新间隔（10 秒至 1 小时，默认 60 秒）以及要跟踪的网络接口。保存后会重新加载集成。
- **重新配置**（⋮ → *重新配置*）：在不删除集成的情况下更改 IP、端口、SNMP 版本（v2c ↔ v3）或凭据。

## 诊断

在设备页面：⋮ → **下载诊断信息**。文件包含读取到的数据和 ASUSTOR MIB 的转储；IP 地址、团体名、序列号、MAC/IP 地址、时区和 ASUSTOR ID 均已隐去。将其附加到 issue 中，即可申请支持其他型号。

## 语言

界面和实体名称已翻译为：English、Français、Deutsch、Español、Italiano、Português（PT 和 BR）、Nederlands、Polski、Русский、Українська、Türkçe、Čeština、Svenska、Dansk、Norsk bokmål、Suomi、Magyar、Română、日本語、한국어、简体中文、繁體中文、Tiếng Việt。

发现需要修正的翻译？文件位于 `custom_components/asustor/translations/`（本 README 位于 `README.<语言>.md`）：提交一个 pull request 即可。

## 兼容性

已在 **AS5202T**（ADM 5.1.4）上使用该 NAS 提供的 MIB 文件测试。ASUSTOR 的 OID（`1.3.6.1.4.1.44738`）可能因型号而异：缺失的传感器会被直接跳过。UPS 传感器遵循官方 MIB，但尚未使用真实 UPS 测试。检查某个型号的方法：

```bash
snmpwalk -v2c -c public <nas-ip> 1.3.6.1.4.1.44738
```

MIB 文件可在 ADM 中下载（服务 → SNMP）。

## 故障排除

- **无法连接**：确认 ADM 中已启用 SNMP（参见[前提条件](#requirements)），检查团体名或 v3 用户，并确认 Home Assistant 能访问 UDP 161 端口（ADM 防火墙、VLAN）。
- **v3 提示“凭据无效”**：检查在 ADM 中设置的用户名和密码（至少 8 个字符）。由于协议是自动检测的，只有凭据错误才会出现此消息。
- **表单文字是英文或已过时**：更新后重启 Home Assistant，然后刷新页面（Ctrl+F5）。
- **缺少传感器**：你的型号可能未提供相应的 OID（参见“兼容性”）。
- **CPU 使用率与 ADM 不一致**：总体传感器显示自上次读取以来的平均值，而 ADM 显示的是近乎瞬时的值。请将其与 ADM 图表的趋势进行比较。

## 参与贡献

欢迎提交 issue 和 pull request，尤其是其他型号的 `snmpwalk` 输出（或诊断文件）。

### 运行测试

测试会回放从 AS5202T 录制的 SNMP 响应（`tests/fixtures/as5202t.json`，私人数据已替换）：无需 NAS。

```bash
pip install -r requirements_test.txt
pytest
```

测试覆盖 SNMP 读取（v2c 和 v3）、设备和实体、二元传感器、速率、设备清理、配置流程（添加、重新配置、重新认证、选项）、诊断以及 23 种翻译的一致性。GitHub Actions 会在每次 push 时运行它们，同时运行 `hassfest` 和 HACS 验证。

> Home Assistant 无法在 Windows 上原生运行：请使用 Linux、macOS 或 WSL 运行测试。

## 许可证

版本 0.1.7 — 以 [MIT](LICENSE) 许可证发布 © 2026 Kévin Aubier。

> ASUSTOR 及其标志是其所有者（ASUSTOR Inc.）的商标。本项目为独立项目，与 ASUSTOR 无关联，也未获得 ASUSTOR 的认可；标志仅用于标识兼容的 NAS。
