# daq_wrapper — 采集卡统一封装 SDK

## 这是什么

对 NET2415 系列硬件采集卡（网络化数据采集卡）的 Python 封装。

厂家原始 SDK 是一个 Windows DLL，调用需要大量 ctypes 裸指针操作。
本封装的目标是：
- 对外提供一个**干净的配置入口**和**一行拿数据的接口**
- 架构上支持后续接入其他厂家的采集卡，只需新增一个驱动文件

---

## 文件结构

```
daq_wrapper/
├── __init__.py          # 对外只暴露 DaqConfig、DaqManager 两个类
├── config.py            # 所有配置项集中在 DaqConfig 这一个 dataclass 里
├── base.py              # 抽象基类 BaseDaqDriver，所有厂家驱动必须实现它
├── manager.py           # DaqManager，用户唯一需要交互的入口
└── drivers/
    └── net2415.py       # NET2415 具体实现，封装了所有 DLL ctypes 调用
```

---

## 依赖

```bash
pip install numpy
```

`ctypes` 是 Python 内置库，无需安装。

还需要厂家提供的库文件，统一放在项目根目录的 `lib/` 下：

| 文件名 | 平台 |
|--------|------|
| `net2415.dll` | Windows 64位 |
| `net2415_x86.dll` | Windows 32位 |
| `libnet2415_64.so` | Linux x86 64位 |
| `libnet2415_32.so` | Linux x86 32位 |
| `libnet2415_arm_64.so` | Linux ARM 64位 |
| `libnet2415_arm_32.so` | Linux ARM 32位 |
| `libnet2415_arm_be_64.so` | Linux ARM 大端64位 |

`dll_path` 留空时驱动自动根据当前平台选择对应文件，无需手动指定。

---

## 快速开始

```python
from daq_wrapper import DaqConfig, DaqManager

config = DaqConfig(
    driver="net2415",
    dll_path="SDK/dll64/net2415.dll",   # DLL 实际路径
    device_ip="192.168.1.200",           # 采集卡 IP
    channels=[0, 1, 2, 3],              # 激活的通道
    sample_rate=10000,                   # 采样率 Hz
    frame_size=2048,                     # 每帧采样点数
)

with DaqManager(config) as daq:
    while True:
        frame = daq.read_frame()         # shape=(2048, 4)，单位 V
        result = your_algorithm(frame)
```

---

## DaqConfig 全部配置项

### 基础配置

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `driver` | `"net2415"` | 驱动标识，新增厂家时改这里 |
| `dll_path` | `""` | DLL / .so 路径，留空自动选择 |
| `local_ip` | `""` | 本机网卡 IP，留空自动检测 |
| `device_ip` | `""` | 采集卡 IP，留空自动连第一台 |

### 采集参数

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `channels` | `[0,1,2,3]` | 激活的通道号列表，支持 0-15，最多 16 个通道 |
| `sample_rate` | `10000.0` | 采样率（Hz），自动换算为硬件参数 |
| `frame_size` | `1024` | `read_frame()` 每次返回的点数 |

### 信号调理

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `coupling` | `"DC"` | 耦合：`"DC"` / `"AC"` |
| `gain_range` | `"BIP10V"` | 量程：`"BIP10V"` / `"BIP5V"` / `"BIP2V"` / `"BIP1V"` |
| `constant_current` | `False` | 是否开启 IEPE 恒流源 |

### 触发与时钟

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `trigger` | `"SOFTWARE"` | 触发：`"SOFTWARE"` / `"RISING"` / `"FALLING"` / `"BOTH"` |
| `clock` | `"INTERNAL"` | 时钟源：`"INTERNAL"` / `"EXTERNAL"` |
| `pre_trigger_samples` | `0` | 预采集点数，触发前保留的点数，仅外触发模式有效 |

### 高级参数

| 字段 | 默认值 | 说明 |
|------|--------|------|
| `timeout_ms` | `5000` | 通信超时（ms） |
| `use_calibration` | `False` | 是否使用出厂校准 |
| `fixed_length` | `0` | 定长采集点数，`0` = 连续采集 |
| `rtc_sync` | `False` | 是否在连接时同步采集卡时钟到本机时间 |
| `timestamp_in_data` | `False` | 是否在数据流中附带时间戳 |

---

## 两个数据读取方法

### `read_frame()` — 算法侧推荐用法

按 `config.frame_size` 固定返回一帧，帧大小在配置里统一管理：

```python
config = DaqConfig(frame_size=2048, ...)

with DaqManager(config) as daq:
    frame = daq.read_frame()   # shape=(2048, n_channels)
```

### `read(n)` — 临时读取任意点数

```python
with DaqManager(config) as daq:
    data = daq.read(512)    # shape=(512, n_channels)
```

两种方法都是**同步阻塞**，采够指定点数才返回。

---

## 连续采集 vs 定长采集

**连续采集**（默认，`fixed_length=0`）：硬件一直采，循环调用 `read_frame()` 不断取数据。

```python
config = DaqConfig(frame_size=2048)   # fixed_length 默认 0

with DaqManager(config) as daq:
    while True:
        frame = daq.read_frame()
        process(frame)
```

**定长采集**（`fixed_length=N`）：硬件采满 N 点后自动停止，适合"触发一次采一段"。

```python
config = DaqConfig(fixed_length=8192, frame_size=2048)

with DaqManager(config) as daq:
    for _ in range(4):              # 8192 / 2048 = 4 帧
        frame = daq.read_frame()
    # 硬件已自动停止
```

`read()` / `read_frame()` 调用方不需要感知是哪种模式，配置文件里设好即可。

---

## 数据格式

```
data.shape = (n_samples, n_channels)
data.dtype = float64
单位 = V（伏特）

data[:, 0]   → 通道 0 的完整时间序列
data[:, 1]   → 通道 1 的完整时间序列
data[0, :]   → 第 1 个采样时刻所有通道的值
```

通道顺序与 `config.channels` 列表顺序一致。

---

## 时间戳功能

开启 `timestamp_in_data=True` 后，可以获取数据流的起始时间戳。

### 硬件行为

NET2415 硬件在开启时间戳功能后，会在数据流中周期性插入时间戳值（约每 1024 个数据点插入一次）。

**原始数据流格式：**
- 单通道：`[timestamp, CH0, CH0, CH0, ...]`
- 双通道：`[timestamp, CH0, CH1, CH0, CH1, ...]`（通道数据交替排列）
- 四通道：`[timestamp, CH0, CH1, CH2, CH3, CH0, CH1, CH2, CH3, ...]`

驱动会自动过滤掉这些时间戳，将交替的通道数据重新排列为标准的 `(n_samples, n_channels)` 格式，确保返回的数据数组只包含纯通道电压值。

### 使用方式

```python
config = DaqConfig(
    timestamp_in_data=True,  # 开启时间戳
    channels=[0, 1],
    sample_rate=100000,
)

with DaqManager(config) as daq:
    # 读取数据
    frame = daq.read_frame()  # shape=(n_samples, 2)，纯通道数据

    # 获取数据流起始时间戳
    timestamp = daq.get_stream_timestamp()  # Unix 时间戳（秒）

    if timestamp:
        print(f"数据采集起始时间: {timestamp}")

        # 计算每个采样点的时间
        sample_rate = config.sample_rate
        for i in range(len(frame)):
            sample_time = timestamp + i / sample_rate
            # 处理第 i 个采样点
```

### 说明

- 时间戳是**数据流的起始时间**（Unix 时间戳，秒），不是每个采样点都有时间戳
- 第一次调用 `read()` 或 `read_frame()` 时自动提取并保存时间戳
- 通过 `get_stream_timestamp()` 获取时间戳值
- 如果未开启 `timestamp_in_data`，`get_stream_timestamp()` 返回 `None`
- 数据数组的 shape 不受影响，仍然是 `(n_samples, n_channels)`，只包含纯通道电压值
- 驱动会自动过滤掉数据流中的所有时间戳值，用户无需关心硬件的时间戳插入行为

### 算法使用示例

参见 `example_algorithm_usage.py`，展示了如何在算法中同时使用通道数据和时间戳，包括：
- 如何计算每个采样点的时间戳
- 如何将数据和时间戳传递给算法函数
- 实际的数据处理示例（RMS 计算）

---

## 预采集功能

开启外触发模式时，可以设置 `pre_trigger_samples` 保留触发前的数据。

```python
config = DaqConfig(
    trigger="RISING",           # 外触发模式
    pre_trigger_samples=1024,   # 触发前保留 1024 个采样点
    channels=[0, 1],
)

with DaqManager(config) as daq:
    frame = daq.read_frame()
    # frame 中包含触发前 1024 点 + 触发后的数据
```

**注意：** 预采集功能仅在外触发模式（`RISING`/`FALLING`/`BOTH`）下有效。

---

## RTC 时钟同步

开启 `rtc_sync=True` 后，连接时自动将采集卡的 RTC 时钟同步到本机系统时间。

```python
config = DaqConfig(
    rtc_sync=True,  # 连接时同步时钟
    channels=[0, 1],
)

with DaqManager(config) as daq:
    # 采集卡时钟已同步到本机时间
    frame = daq.read_frame()
```

**用途：** 多台采集卡同步采集时，确保时间基准一致。

---

## 移植说明

移植到新项目只需复制以下内容：

```
daq_wrapper/          ← 整个文件夹
SDK/dll64/net2415.dll ← DLL（路径在 dll_path 里配）
```

`dll_path` 填 DLL 的实际位置，放哪都行。

---

## 扩展新厂家驱动

**步骤 1**：新建 `daq_wrapper/drivers/acme.py`

```python
from ..base import BaseDaqDriver
from ..config import DaqConfig
import numpy as np

class AcmeDriver(BaseDaqDriver):
    def connect(self, config: DaqConfig) -> None: ...
    def disconnect(self) -> None: ...
    def start(self) -> None: ...
    def stop(self) -> None: ...
    def read(self, n_samples: int) -> np.ndarray: ...
    def get_device_info(self) -> dict: ...
```

**步骤 2**：在 `manager.py` 的 `_build_driver_map()` 注册

```python
from .drivers.acme import AcmeDriver
return {
    "net2415": Net2415Driver,
    "acme":    AcmeDriver,      # 加这一行
}
```

**步骤 3**：使用时只改 `driver` 字段，其余接口完全一致

```python
config = DaqConfig(driver="acme", dll_path="acme.dll", ...)
with DaqManager(config) as daq:
    frame = daq.read_frame()    # 接口不变
```

---

## NET2415 驱动说明

`drivers/net2415.py` 内部处理了以下细节，上层无感知：

- **采样率自动换算**：用户填 Hz，内部反推硬件参数 `256000 × mul / div1 / div2`，偏差 > 1% 时发出 warning
- **设备自动发现**：`device_ip=""` 时自动扫描并连接第一台
- **TCP 自动重连**：遇到通信异常（错误码 1103）时自动重建连接并续采
- **IP 编码转换**：DLL 使用 double 编码 IP 地址，驱动内部自动处理转换
