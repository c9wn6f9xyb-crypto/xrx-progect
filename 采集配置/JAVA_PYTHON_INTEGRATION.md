# Java-Python 采集服务集成方案

## 文档版本

- **版本**: v1.0
- **日期**: 2026-04-07
- **适用系统**: 调相机监测系统
- **Java 接口文档**: 调相机监测系统接口文档 - 第一二阶段0320.docx

---

## 一、系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        Java 管控平台                              │
│  - 用户界面                                                       │
│  - 配置管理（采集器、通道、采集参数）                              │
│  - 数据存储与展示                                                 │
│  - 报警管理                                                       │
└────────────┬────────────────────────────────────┬─────────────────┘
             │                                    │
             │ ① 下发配置                          │ ③ 查询状态
             │ (HTTP POST)                        │ (HTTP GET)
             ↓                                    ↓
┌─────────────────────────────────────────────────────────────────┐
│                     Python 采集服务                               │
│  - FastAPI HTTP 服务                                             │
│  - 配置转换层 (Java 字段 → DaqConfig)                            │
│  - 后台采集线程 (daq_wrapper)                                    │
│  - 算法处理模块                                                   │
└────────────┬────────────────────────────────────────────────────┘
             │
             │ ② 上报数据
             │ (HTTP POST)
             ↓
┌─────────────────────────────────────────────────────────────────┐
│                    Java 数据接收接口                              │
│  - saveWaveform (波形数据)                                       │
│  - saveSpectrum (频谱数据)                                       │
│  - saveFeature (特征数据)                                        │
└─────────────────────────────────────────────────────────────────┘
```

---

## 二、接口定义

### 2.1 Python 提供的接口（Java → Python）

#### 2.1.1 启动/更新采集

**接口**: `POST /api/collector/start`

**请求体**:
```json
{
  "collectorId": "123",
  "collectorIp": "192.168.1.63",
  "localIp": "192.168.1.37",
  "samplingFrequency": "100000",
  "channels": [
    {
      "num": "0",
      "enable": "0",
      "pointId": "19",
      "pointType": "0",
      "coupling": "0",
      "powerSupply": "0",
      "sensitivity": "100.0"
    },
    {
      "num": "1",
      "enable": "0",
      "pointId": "20",
      "pointType": "1",
      "coupling": "1",
      "powerSupply": "1",
      "sensitivity": "50.0"
    }
  ]
}
```

**字段说明**:
| 字段 | 类型 | 说明 |
|------|------|------|
| collectorId | String | 采集器ID |
| collectorIp | String | 采集器IP地址 |
| localIp | String | 本机IP地址 |
| samplingFrequency | String | 采样频率（Hz） |
| channels | Array | 通道配置列表 |
| channels[].num | String | 通道号（0-15） |
| channels[].enable | String | 是否开启：0=开启，1=禁用 |
| channels[].pointId | String | 测点ID（用于数据上报） |
| channels[].pointType | String | 测点类型：0=加速度，1=声压计 |
| channels[].coupling | String | 耦合方式：0=AC，1=DC |
| channels[].powerSupply | String | 供电：0=ON，1=OFF |
| channels[].sensitivity | String | 灵敏度（mV/单位） |

**响应**:
```json
{
  "code": 200,
  "msg": "采集已启动",
  "data": {
    "collectorId": "123",
    "status": "running",
    "startTime": "2026-04-07 10:30:00"
  }
}
```

---

#### 2.1.2 停止采集

**接口**: `POST /api/collector/stop`

**请求体**:
```json
{
  "collectorId": "123"
}
```

**响应**:
```json
{
  "code": 200,
  "msg": "采集已停止",
  "data": {
    "collectorId": "123",
    "status": "stopped"
  }
}
```

---

#### 2.1.3 查询采集状态

**接口**: `GET /api/collector/status?collectorId=123`

**响应**:
```json
{
  "code": 200,
  "msg": "查询成功",
  "data": {
    "collectorId": "123",
    "status": "running",
    "startTime": "2026-04-07 10:30:00",
    "samplingFrequency": "100000",
    "activeChannels": [0, 1],
    "dataCount": 1500000
  }
}
```

**status 状态值**:
- `idle`: 空闲
- `running`: 采集中
- `stopped`: 已停止
- `error`: 错误

---

### 2.2 Python 调用的 Java 接口（Python → Java）

#### 2.2.1 上报波形数据

**接口**: `POST http://localhost/dev-api/system/monitor/saveWaveform`

**请求体**:
```json
{
  "pointId": "19",
  "type": "0",
  "samplingType": "0",
  "samplingRate": "100000",
  "date": "2026-04-07",
  "time": "10:30:45 123",
  "amplitude": "0.123"
}
```

**字段说明**:
| 字段 | 类型 | 说明 |
|------|------|------|
| pointId | String | 测点ID |
| type | String | 测点类型：0=振动，1=声纹 |
| samplingType | String | 采样类型：0=不降采样，1=降采样 |
| samplingRate | String | 采样率（Hz） |
| date | String | 日期（YYYY-MM-DD） |
| time | String | 时间（HH:MM:SS mmm） |
| amplitude | String | 幅值（单位：g 或 Pa） |

**响应**:
```json
{
  "code": 200,
  "msg": "请求成功"
}
```

---

#### 2.2.2 上报频谱数据

**接口**: `POST http://localhost/dev-api/system/monitor/saveSpectrum`

**请求体**:
```json
{
  "pointId": "19",
  "type": "0",
  "date": "2026-04-07",
  "time": "10:30:45 123",
  "frequency": "50.0",
  "amplitude": "0.456"
}
```

**字段说明**:
| 字段 | 类型 | 说明 |
|------|------|------|
| pointId | String | 测点ID |
| type | String | 测点类型：0=振动，1=声纹 |
| date | String | 日期（YYYY-MM-DD） |
| time | String | 时间（HH:MM:SS mmm） |
| frequency | String | 频率（Hz） |
| amplitude | String | 幅值 |

---

#### 2.2.3 上报特征数据

**接口**: `POST http://localhost/dev-api/system/monitor/saveFeature`

**请求体**:
```json
{
  "pointId": "19",
  "type": "0",
  "date": "2026-04-07",
  "time": "10:30:45 123",
  "soundLevel": "85.8",
  "rootValue": "2.34",
  "peakValue": "12.8"
}
```

**字段说明**:
| 字段 | 类型 | 说明 |
|------|------|------|
| pointId | String | 测点ID |
| type | String | 测点类型：0=振动，1=声纹 |
| date | String | 日期（YYYY-MM-DD） |
| time | String | 时间（HH:MM:SS mmm） |
| soundLevel | String | 声压级 |
| rootValue | String | 均方根值 |
| peakValue | String | 峰峰值 |

---

## 三、字段映射关系

### 3.1 Java → Python (DaqConfig)

| Java 字段 | Python DaqConfig 字段 | 转换规则 |
|-----------|----------------------|----------|
| collectorIp | device_ip | 直接映射 |
| localIp | local_ip | 直接映射 |
| samplingFrequency | sample_rate | String → int |
| channels[].num (enable=0) | channels | 只保留 enable=0 的通道号，转为 int 列表 |
| channels[].coupling | coupling | 0 → "AC"；1 → "DC" |
| channels[].powerSupply | constant_current | 0 → True；1 → False |
| channels[].sensitivity | sensitivity | **新增字段**，String → float |

**示例转换**:

Java 输入:
```json
{
  "collectorIp": "192.168.1.63",
  "localIp": "192.168.1.37",
  "samplingFrequency": "100000",
  "channels": [
    {"num": "0", "enable": "0", "coupling": "0", "powerSupply": "0", "sensitivity": "100.0"},
    {"num": "1", "enable": "0", "coupling": "1", "powerSupply": "1", "sensitivity": "50.0"},
    {"num": "2", "enable": "1", "coupling": "0", "powerSupply": "0", "sensitivity": "75.0"}
  ]
}
```

Python DaqConfig:
```python
DaqConfig(
    device_ip="192.168.1.63",
    local_ip="192.168.1.37",
    sample_rate=100000,
    channels=[0, 1],  # 只保留 enable=0 的通道
    coupling="AC",    # 取第一个通道的配置（或按通道分别配置）
    constant_current=True,
    sensitivity=[100.0, 50.0]  # 按通道顺序
)
```

**注意事项**:
1. `coupling` 和 `constant_current` 当前是全局配置，如果不同通道配置不同，需要扩展 `DaqConfig` 支持按通道配置
2. `sensitivity` 字段需要新增到 `DaqConfig`

---

### 3.2 Python → Java (数据上报)

| Python 数据源 | Java 字段 | 转换规则 |
|--------------|----------|----------|
| pointId (配置传入) | pointId | 直接使用 |
| pointType (配置传入) | type | 直接使用 |
| sample_rate | samplingRate | int → String |
| get_stream_timestamp() | date, time | Unix 时间戳 → "YYYY-MM-DD" + "HH:MM:SS mmm" |
| read_frame()[i, ch] | amplitude | float → String，保留3位小数 |
| FFT 结果 | frequency, amplitude | 算法输出 → String |
| 特征提取结果 | soundLevel, rootValue, peakValue | 算法输出 → String |

**时间戳转换示例**:
```python
import datetime

timestamp = 1737548089.000989  # get_stream_timestamp()
dt = datetime.datetime.fromtimestamp(timestamp)
date = dt.strftime("%Y-%m-%d")           # "2025-01-22"
time = dt.strftime("%H:%M:%S %f")[:-3]   # "20:14:49 000"
```

---

## 四、配置扩展需求

### 4.1 DaqConfig 需要新增的字段

```python
@dataclass
class DaqConfig:
    # ... 现有字段 ...
    
    # 新增字段
    sensitivity: List[float] = None
    """各通道灵敏度（mV/单位），按 channels 顺序，None 表示不使用"""
```

### 4.2 通道级配置支持（可选）

如果不同通道需要不同的 `coupling` 和 `constant_current`，需要扩展为：

```python
@dataclass
class ChannelConfig:
    """单个通道的配置"""
    num: int                    # 通道号
    coupling: str = "DC"        # 耦合方式
    constant_current: bool = True
    sensitivity: float = None   # 灵敏度

@dataclass
class DaqConfig:
    # ... 其他字段 ...
    channel_configs: List[ChannelConfig] = None
    """按通道的详细配置，如果为 None 则使用全局 coupling/constant_current"""
```

---

## 五、数据流设计

### 5.1 采集流程

```
1. Java 调用 /api/collector/start 下发配置
   ↓
2. Python 转换配置 → DaqConfig
   ↓
3. 启动后台采集线程
   ↓
4. 循环采集数据：
   - read_frame() 获取原始数据
   - 算法处理（FFT、特征提取）
   - 调用 Java 接口上报数据
   ↓
5. Java 调用 /api/collector/stop 停止采集
```

### 5.2 数据上报策略

**波形数据（saveWaveform）**:
- 上报频率：根据存储配置的 `num`（原始数据存储间隔，单位：分钟）
- 数据量：根据存储配置的 `length`（原始数据存储长度）
- 降采样：如果原始采样率过高，可以降采样后上报

**频谱数据（saveSpectrum）**:
- 上报频率：与波形数据同步
- 数据量：FFT 后的频谱点

**特征数据（saveFeature）**:
- 上报频率：根据存储配置的 `featureNum`（特征存储间隔）
- 数据内容：声压级、均方根值、峰峰值

---

## 六、错误处理

### 6.1 Python 服务错误码

| code | msg | 说明 |
|------|-----|------|
| 200 | 成功 | 操作成功 |
| 400 | 参数错误 | 请求参数不合法 |
| 404 | 采集器不存在 | collectorId 不存在 |
| 500 | 内部错误 | 采集服务异常 |
| 503 | 设备连接失败 | 无法连接到采集器硬件 |

### 6.2 异常情况处理

**采集器连接失败**:
- Python 返回 503 错误
- Java 记录日志，标记采集器离线

**数据上报失败**:
- Python 本地缓存数据
- 定时重试上报
- 超过重试次数后丢弃或告警

**配置冲突**:
- 同一采集器不能同时启动多个采集任务
- Python 返回 400 错误，提示"采集器正在使用中"

---

## 七、部署配置

### 7.1 Python 服务配置

**配置文件**: `config.yaml`

```yaml
server:
  host: "0.0.0.0"
  port: 8000

java:
  base_url: "http://localhost/dev-api"
  timeout: 5000  # 请求超时（毫秒）

collector:
  max_concurrent: 4  # 最大并发采集器数量
  buffer_size: 10000  # 数据缓冲区大小

logging:
  level: "INFO"
  file: "/var/log/daq_service.log"
```

### 7.2 Java 配置

**application.yml**:

```yaml
daq:
  python-service:
    url: "http://localhost:8000"
    timeout: 10000  # 请求超时（毫秒）
```

---

## 八、开发任务清单

### 阶段一：基础功能

- [ ] 扩展 `DaqConfig` 添加 `sensitivity` 字段
- [ ] 实现 Python FastAPI 服务框架
- [ ] 实现配置转换层（Java → DaqConfig）
- [ ] 实现采集启动/停止接口
- [ ] 实现状态查询接口
- [ ] 实现数据上报到 Java（saveWaveform）

### 阶段二：算法集成

- [ ] 集成 FFT 算法
- [ ] 实现频谱数据上报（saveSpectrum）
- [ ] 实现特征提取算法
- [ ] 实现特征数据上报（saveFeature）

### 阶段三：优化与测试

- [ ] 实现数据缓存与重试机制
- [ ] 实现多采集器并发管理
- [ ] 性能测试与优化
- [ ] 异常处理与日志完善
- [ ] 编写单元测试

---

## 九、测试用例

### 9.1 功能测试

**测试1：启动采集**
```bash
curl -X POST http://localhost:8000/api/collector/start \
  -H "Content-Type: application/json" \
  -d '{
    "collectorId": "123",
    "collectorIp": "192.168.1.63",
    "localIp": "192.168.1.37",
    "samplingFrequency": "100000",
    "channels": [
      {"num": "0", "enable": "0", "pointId": "19", "pointType": "0", 
       "coupling": "0", "powerSupply": "0", "sensitivity": "100.0"}
    ]
  }'
```

**测试2：查询状态**
```bash
curl http://localhost:8000/api/collector/status?collectorId=123
```

**测试3：停止采集**
```bash
curl -X POST http://localhost:8000/api/collector/stop \
  -H "Content-Type: application/json" \
  -d '{"collectorId": "123"}'
```

### 9.2 压力测试

- 单采集器长时间运行（24小时）
- 多采集器并发（4个采集器同时运行）
- 高采样率测试（100kHz，16通道）

---

## 十、附录

### 10.1 相关文档

- `README.md` - daq_wrapper 使用文档
- `example_algorithm_usage.py` - 算法使用示例
- `调相机监测系统接口文档 - 第一二阶段0320.docx` - Java 接口文档

### 10.2 联系方式

- Python 采集服务开发：[待填写]
- Java 管控平台开发：[待填写]

---

**文档结束**
