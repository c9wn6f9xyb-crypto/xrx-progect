"""
采集卡驱动抽象基类
所有厂家驱动必须继承此类并实现全部抽象方法
"""
from abc import ABC, abstractmethod
from typing import Dict, Any
import numpy as np

from .config import DaqConfig


class BaseDaqDriver(ABC):
    """
    采集卡驱动抽象基类

    新增厂家驱动示例：
        class MyVendorDriver(BaseDaqDriver):
            def connect(self, config): ...
            def disconnect(self): ...
            def start(self): ...
            def stop(self): ...
            def read(self, n_samples): ...
            def get_device_info(self): ...
    """

    # ── 生命周期 ─────────────────────────────────────────────────────────────────

    @abstractmethod
    def connect(self, config: DaqConfig) -> None:
        """
        根据 config 完成设备初始化和连接，但不启动采集。
        成功后设备处于"已连接、未采集"状态。
        失败时抛出异常。
        """

    @abstractmethod
    def disconnect(self) -> None:
        """
        停止采集（若正在运行）并关闭与设备的所有连接，释放资源。
        允许在未连接状态下调用（忽略即可）。
        """

    @abstractmethod
    def start(self) -> None:
        """
        启动 AD 采集流。connect() 之后、read() 之前调用。
        DaqManager 的 connect() 会在内部自动调用此方法，通常不需要手动调用。
        """

    @abstractmethod
    def stop(self) -> None:
        """
        停止 AD 采集流，但保持设备连接。
        DaqManager 的 disconnect() 会在内部自动调用此方法。
        """

    # ── 数据读取 ─────────────────────────────────────────────────────────────────

    @abstractmethod
    def read(self, n_samples: int) -> np.ndarray:
        """
        同步阻塞读取 n_samples 个采样点。

        Returns:
            np.ndarray，shape = (n_samples, n_channels)，dtype = float64，单位 V
            行为时间轴，列为通道，通道顺序与 config.channels 一致

        Raises:
            TimeoutError: 超过 config.timeout_ms 未收到足够数据
            RuntimeError: 设备通信异常
        """

    # ── 信息查询 ─────────────────────────────────────────────────────────────────

    @abstractmethod
    def get_device_info(self) -> Dict[str, Any]:
        """
        返回设备基本信息字典，建议包含以下键（有则填，没有可省略）：
            serial_number, ip_address, mac_address,
            hardware_version, firmware_version, port
        """

    # ── 预留接口（本期不强制实现）────────────────────────────────────────────────

    def read_di(self) -> Dict[int, int]:
        """
        读取所有 DI 通道状态。
        Returns: {通道号: 电平(0/1), ...}
        """
        raise NotImplementedError(f"{type(self).__name__} 暂未实现 DI 功能")

    def write_do(self, states: Dict[int, int]) -> None:
        """
        写 DO 通道。
        Args: states = {通道号: 电平(0/1), ...}
        """
        raise NotImplementedError(f"{type(self).__name__} 暂未实现 DO 功能")

    def read_counter(self, channel: int) -> int:
        """读取计数器当前值"""
        raise NotImplementedError(f"{type(self).__name__} 暂未实现计数器功能")

    def read_frequency(self, channel: int) -> Dict[str, float]:
        """
        读取测频结果。
        Returns: {"frequency_hz": float, "duty_cycle_pct": float}
        """
        raise NotImplementedError(f"{type(self).__name__} 暂未实现测频功能")
