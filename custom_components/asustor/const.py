"""Constants for the ASUSTOR NAS integration."""

DOMAIN = "asustor"

CONF_COMMUNITY = "community"

DEFAULT_PORT = 161
DEFAULT_COMMUNITY = "public"
CONF_SNMP_VERSION = "snmp_version"
CONF_USERNAME = "username"
CONF_AUTH_PROTOCOL = "auth_protocol"
CONF_AUTH_KEY = "auth_key"
CONF_PRIV_PROTOCOL = "priv_protocol"
CONF_PRIV_KEY = "priv_key"
SNMP_V2C = "2c"
SNMP_V3 = "3"
AUTO = "auto"  # SNMPv3 protocol: detect it by trying the likely candidates

CONF_SCAN_INTERVAL = "scan_interval"
CONF_INTERFACES = "interfaces"
# ADM's web interface, as announced over mDNS (absent until the NAS has been discovered)
CONF_ADM_PORT = "adm_port"
CONF_ADM_SSL = "adm_ssl"

DEFAULT_SCAN_INTERVAL = 60
MIN_SCAN_INTERVAL = 10
MAX_SCAN_INTERVAL = 3600

# Standard MIBs (net-snmp based, available on ADM once SNMP is enabled)
OID_SYS_DESCR = "1.3.6.1.2.1.1.1.0"
OID_SYS_NAME = "1.3.6.1.2.1.1.5.0"
OID_SYS_UPTIME = "1.3.6.1.2.1.1.3.0"  # hundredths of a second since the SNMP agent started
OID_HR_SYSTEM_UPTIME = "1.3.6.1.2.1.25.1.1.0"  # hundredths of a second since the NAS booted

# UCD-SNMP-MIB
OID_CPU_IDLE = "1.3.6.1.4.1.2021.11.11.0"
# ssCpuRaw*: cumulative CPU ticks over all cores, Counter32
OID_CPU_RAW_USER = "1.3.6.1.4.1.2021.11.50.0"
OID_CPU_RAW_NICE = "1.3.6.1.4.1.2021.11.51.0"
OID_CPU_RAW_SYSTEM = "1.3.6.1.4.1.2021.11.52.0"
OID_CPU_RAW_IDLE = "1.3.6.1.4.1.2021.11.53.0"
OID_CPU_RAW_WAIT = "1.3.6.1.4.1.2021.11.54.0"
OID_LOAD_1 = "1.3.6.1.4.1.2021.10.1.5.1"  # x100
OID_LOAD_5 = "1.3.6.1.4.1.2021.10.1.5.2"
OID_LOAD_15 = "1.3.6.1.4.1.2021.10.1.5.3"
OID_MEM_TOTAL = "1.3.6.1.4.1.2021.4.5.0"  # kB
OID_MEM_AVAIL = "1.3.6.1.4.1.2021.4.6.0"
OID_MEM_BUFFER = "1.3.6.1.4.1.2021.4.14.0"
OID_MEM_CACHED = "1.3.6.1.4.1.2021.4.15.0"
# hrStorageSize of net-snmp's fixed "Available memory" row: the kernel's MemAvailable, kB.
OID_HR_MEM_AVAILABLE = "1.3.6.1.2.1.25.2.3.1.5.11"

# HOST-RESOURCES-MIB hrStorageTable
OID_HR_STORAGE_TYPE = "1.3.6.1.2.1.25.2.3.1.2"
OID_HR_STORAGE_DESCR = "1.3.6.1.2.1.25.2.3.1.3"
OID_HR_STORAGE_UNITS = "1.3.6.1.2.1.25.2.3.1.4"
OID_HR_STORAGE_SIZE = "1.3.6.1.2.1.25.2.3.1.5"
OID_HR_STORAGE_USED = "1.3.6.1.2.1.25.2.3.1.6"
HR_STORAGE_FIXED_DISK = "1.3.6.1.2.1.25.2.1.4"

# IF-MIB
OID_IF_DESCR = "1.3.6.1.2.1.2.2.1.2"
OID_IF_HC_IN = "1.3.6.1.2.1.31.1.1.1.6"
OID_IF_HC_OUT = "1.3.6.1.2.1.31.1.1.1.10"

# ASUSTOR enterprise MIB (1.3.6.1.4.1.44738), verified on an AS5202T / ADM 5.1
OID_AS_MODEL = "1.3.6.1.4.1.44738.2.1.0"
OID_AS_ADM_VERSION = "1.3.6.1.4.1.44738.1.2.0"
OID_AS_FAN_SPEED = "1.3.6.1.4.1.44738.2.4.1.2.1"  # RPM
OID_AS_CPU_TEMP = "1.3.6.1.4.1.44738.2.5.1.2.1"  # deg C
OID_AS_SYS_TEMP = "1.3.6.1.4.1.44738.2.5.1.3.1"  # deg C
OID_AS_DISK_MODEL = "1.3.6.1.4.1.44738.4.1.1.3"
OID_AS_DISK_STATUS = "1.3.6.1.4.1.44738.4.1.1.5"  # Good
OID_AS_DISK_HEALTH = "1.3.6.1.4.1.44738.4.1.1.6"  # Healthy
OID_AS_DISK_TEMP = "1.3.6.1.4.1.44738.4.1.1.7"  # deg C
OID_AS_VOLUME_STATUS = "1.3.6.1.4.1.44738.5.1.1.4"  # healthy

# --- extra OIDs (verified on AS5202T / ADM 5.1.4 unless noted) ---
OID_MEM_SWAP_TOTAL = "1.3.6.1.4.1.2021.4.3.0"
OID_MEM_SWAP_AVAIL = "1.3.6.1.4.1.2021.4.4.0"

OID_AS_SERIAL = "1.3.6.1.4.1.44738.1.1.0"
OID_AS_BIOS = "1.3.6.1.4.1.44738.1.3.0"
OID_AS_UPTIME_TEXT = "1.3.6.1.4.1.44738.1.4.0"
OID_AS_TIME = "1.3.6.1.4.1.44738.1.5.0"
OID_AS_TIMEZONE = "1.3.6.1.4.1.44738.1.6.0"
OID_AS_UPDATE = "1.3.6.1.4.1.44738.1.7.0"
OID_AS_CPU_MODEL = "1.3.6.1.4.1.44738.2.2.0"
OID_AS_CPU_USAGE = "1.3.6.1.4.1.44738.2.3.1.2"  # per core
OID_AS_FAN_TABLE = "1.3.6.1.4.1.44738.2.4.1.2"
# Small ASUSTOR tables (columns are in the OIDs below) are walked once as a whole.
OID_AS_TEMP_TABLE = "1.3.6.1.4.1.44738.2.5.1"
OID_AS_NET_TABLE = "1.3.6.1.4.1.44738.3.1.1"
OID_AS_DISK_TABLE = "1.3.6.1.4.1.44738.4.1.1"
OID_AS_VOLUME_TABLE = "1.3.6.1.4.1.44738.5.1.1"
OID_AS_CPU_TEMP_TABLE = "1.3.6.1.4.1.44738.2.5.1.2"
OID_AS_SYS_TEMP_TABLE = "1.3.6.1.4.1.44738.2.5.1.3"

OID_AS_NET_NAME = "1.3.6.1.4.1.44738.3.1.1.2"
OID_AS_NET_MAC = "1.3.6.1.4.1.44738.3.1.1.3"
OID_AS_NET_IPV4 = "1.3.6.1.4.1.44738.3.1.1.4"
OID_AS_NET_IPV6 = "1.3.6.1.4.1.44738.3.1.1.5"

OID_AS_DISK_NAME = "1.3.6.1.4.1.44738.4.1.1.2"
OID_AS_DISK_TYPE = "1.3.6.1.4.1.44738.4.1.1.4"
OID_AS_DISK_SMART = "1.3.6.1.4.1.44738.4.1.1.5"  # Good
OID_AS_DISK_SIZE = "1.3.6.1.4.1.44738.4.1.1.8"  # GB

OID_AS_VOLUME_LEVEL = "1.3.6.1.4.1.44738.5.1.1.3"
OID_AS_VOLUME_FS = "1.3.6.1.4.1.44738.5.1.1.5"

# UPS table 44738.6.1.1.<col>.<idx> (from ASUSTOR-UPS-MIB shipped with ADM)
OID_AS_UPS = "1.3.6.1.4.1.44738.6.1.1"
UPS_COLUMNS = {
    "manufacturer": 2,
    "model": 3,
    "vendor_id": 4,
    "product_id": 5,
    "input_sensitivity": 6,
    "status": 7,
    "battery_remaining": 8,  # seconds
    "battery_charge": 9,  # %
    "battery_low": 10,  # %
    "input_voltage": 11,
}

OID_AS_NET_SENT = "1.3.6.1.4.1.44738.3.1.1.6"  # KB
OID_AS_NET_RECEIVED = "1.3.6.1.4.1.44738.3.1.1.7"  # KB

# UCD-DISKIO-MIB (returned empty on ADM 5.1 AS5202T; used when available)
OID_DISKIO_DEVICE = "1.3.6.1.4.1.2021.13.15.1.1.2"
OID_DISKIO_READ = "1.3.6.1.4.1.2021.13.15.1.1.3"
OID_DISKIO_WRITE = "1.3.6.1.4.1.2021.13.15.1.1.4"

OID_IF_OPER_STATUS = "1.3.6.1.2.1.2.2.1.8"
OID_IF_HIGH_SPEED = "1.3.6.1.2.1.31.1.1.1.15"

PRUNE_AFTER_MISSES = 3  # polls a child device may be absent before it is removed
