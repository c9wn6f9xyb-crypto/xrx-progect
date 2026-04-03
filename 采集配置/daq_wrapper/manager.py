"""
采集卡统一管理入口
通过 DaqConfig.driver 字段自动选择对应厂家驱动
"""
from typing import Type, Dict
import numpy as np

from .config import DaqConfig
from .base import BaseDaqDriver


# ── 驱动注册表 ──────────────────────────────────────────────────────────────────
# 新增厂家驱动：
#   1. 在 drivers/ 下新建 xxx.py 继承 BaseDaqDriver
#   2. 在下方 import 并注册
#   3. DaqConfig(driver="xxx", ...) 即可使用
def _build_driver_map() -> Dict[str, Type[BaseDaqDriver]]:
    from .drivers.net2415 import Net2415Driver
    return {
        "net2415": Net2415Driver,
    }


class DaqManager:
    """
    采集卡统一管理器

    用法一：with 语句（推荐）
        config = DaqConfig(driver="net2415", dll_path="...", ...)
        with DaqManager(config) as daq:
            data = daq.read(1000)   # shape=(1000, n_channels)，单位 V

    用法二：手动管理
        daq = DaqManager(config)
        daq.connect()
        data = daq.read(5000)
        daq.disconnect()
    """

    def __init__(self, config: DaqConfig) -> None:
        driver_map = _build_driver_map()
        driver_key = config.driver.lower()
        if driver_key not in driver_map:
            supported = ", ".join(driver_map.keys())
            raise ValueError(
                f"不支持的驱动 '{config.driver}'，"
                f"当前已注册驱动：{supported}"
            )
        self._config = config
        self._driver: BaseDaqDriver = driver_map[driver_key]()

    # ── 生命周期 ─────────────────────────────────────────────────────────────────

    def connect(self) -> None:
        """初始化设备、建立连接、启动采集流"""
        self._driver.connect(self._config)

    def disconnect(self) -> None:
        """停止采集、关闭连接、释放资源"""
        self._driver.disconnect()

    # ── 数据接口 ─────────────────────────────────────────────────────────────────

    def read(self, n_samples: int) -> np.ndarray:
        """
        同步阻塞读取 n_samples 个采样点。

        Returns:
            np.ndarray，shape=(n_samples, n_channels)，dtype=float64，单位 V
            行为时间轴，列为通道，通道顺序与 config.channels 一致
        """
        return self._driver.read(n_samples)

    def read_frame(self) -> np.ndarray:
        """
        按 config.frame_size 读取一帧数据。

        算法侧推荐使用此方法，帧大小统一在 DaqConfig.frame_size 里配置：
            config = DaqConfig(frame_size=2048, ...)
            with DaqManager(config) as daq:
                while True:
                    frame = daq.read_frame()   # shape=(2048, n_channels)
                    result = algorithm(frame)

        Returns:
            np.ndarray，shape=(frame_size, n_channels)，dtype=float64，单位 V
        """
        return self._driver.read(self._config.frame_size)

    # ── 信息查询 ─────────────────────────────────────────────────────────────────

    def get_device_info(self) -> dict:
        """返回设备基本信息（序列号、IP、固件版本等）"""
        return self._driver.get_device_info()

    def get_stream_timestamp(self) -> float:
        """
        获取当前数据流的起始时间戳（Unix 时间戳，秒）。

        仅在 config.timestamp_in_data=True 时有效。
        时间戳在第一次调用 read() 或 read_frame() 时自动读取并保存。

        Returns:
            float: 时间戳值（如果开启了 timestamp_in_data 且已读取过数据）
            None: 如果未开启时间戳功能或尚未读取数据

        Example:
            config = DaqConfig(timestamp_in_data=True, ...)
            with DaqManager(config) as daq:
                frame = daq.read_frame()
                timestamp = daq.get_stream_timestamp()
                if timestamp:
                    print(f"数据采集起始时间: {timestamp}")
        """
        return self._driver.get_stream_timestamp()

    # ── 预留 DI/DO 接口 ───────────────────────────────────────────────────────────

    def read_di(self) -> dict:
        """读取所有 DI 通道状态，返回 {通道号: 电平(0/1)}"""
        return self._driver.read_di()

    def write_do(self, states: dict) -> None:
        """写 DO 通道，states = {通道号: 电平(0/1)}"""
        self._driver.write_do(states)

    # ── with 语句支持 ─────────────────────────────────────────────────────────────

    def __enter__(self) -> "DaqManager":
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.disconnect()
        return False  # 不吞异常
