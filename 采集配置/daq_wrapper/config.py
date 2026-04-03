"""
统一采集卡配置入口
所有厂家的采集卡共用此配置类，通过 driver 字段区分厂家驱动
"""
from dataclasses import dataclass, field
from typing import List


@dataclass
class DaqConfig:
    """
    采集卡统一配置

    基本用法：
        config = DaqConfig(
            driver="net2415",
            dll_path="SDK/dll64/net2415.dll",
            device_ip="192.168.1.63",
            channels=[0, 1, 2, 3],
            sample_rate=10000,
        )
    """

    # ── 驱动选择 ────────────────────────────────────────────────────────────────
    driver: str = "net2415"
    """驱动类型标识。目前支持 'net2415'，新增厂家时在 manager.py 的 DRIVER_MAP 里注册"""

    dll_path: str = ""
    """DLL（Windows）或 .so（Linux）的路径。留空时使用驱动内置默认路径"""

    # ── 网络连接 ────────────────────────────────────────────────────────────────
    local_ip: str = ""
    """本机网卡 IP。留空时自动选择第一块网卡"""

    device_ip: str = ""
    """目标设备 IP。留空时自动连接扫描到的第一台设备"""

    # ── 采集参数 ────────────────────────────────────────────────────────────────
    channels: List[int] = field(default_factory=lambda: [0, 1, 2, 3])
    """激活的通道号列表，例如 [0, 1, 2, 3]。通道号从 0 开始"""

    sample_rate: float = 10000.0
    """采样率，单位 Hz。NET2415 的实际采样率 = 256000 × 倍频 / 分频1 / 分频2，
    驱动会自动将此值换算为最接近的硬件参数组合"""

    # ── 信号调理 ────────────────────────────────────────────────────────────────
    coupling: str = "DC"
    """耦合模式：'DC'（直流耦合）或 'AC'（交流耦合）"""

    gain_range: str = "BIP10V"
    """量程/增益范围：'BIP10V'(±10V) | 'BIP5V'(±5V) | 'BIP2V'(±2V) | 'BIP1V'(±1V)"""

    constant_current: bool = False
    """是否开启恒流源（IEPE 传感器供电）。开启时 coupling 通常设为 'DC'"""

    # ── 触发与时钟 ──────────────────────────────────────────────────────────────
    trigger: str = "SOFTWARE"
    """触发模式：'SOFTWARE'（软触发）| 'RISING'（上升沿）| 'FALLING'（下降沿）| 'BOTH'（双边沿）"""

    clock: str = "INTERNAL"
    """时钟源：'INTERNAL'（内时钟）| 'EXTERNAL'（外时钟）"""

    # ── 高级参数 ────────────────────────────────────────────────────────────────
    timeout_ms: int = 5000
    """等待通信完成的超时时间，单位 ms"""

    use_calibration: bool = False
    """是否使用出厂校准系数对采集数据进行修正"""

    fixed_length: int = 0
    """定长采集点数（每通道）。0 表示连续采集"""

    pre_trigger_samples: int = 0
    """预采集点数：触发发生前额外保留的采样点数。0 表示关闭。仅外触发模式有效"""

    rtc_sync: bool = False
    """是否在连接时将采集卡 RTC 时钟同步到本机系统时间"""

    timestamp_in_data: bool = False
    """是否开启时间戳功能。开启后硬件会在数据流中插入时间戳，驱动会自动过滤
    这些时间戳并保存第一个时间戳值，通过 get_stream_timestamp() 获取。
    数据数组仍然只包含纯通道电压值，shape 不变"""

    frame_size: int = 1024
    """每次 read_frame() 返回的采样点数（每通道）。
    算法侧通过此参数控制每帧数据量，例如：
        1024 点 @ 10000 Hz → 每帧约 0.1 秒
        2048 点 @ 10000 Hz → 每帧约 0.2 秒
    不影响硬件采集行为，仅控制 read_frame() 的返回大小"""
