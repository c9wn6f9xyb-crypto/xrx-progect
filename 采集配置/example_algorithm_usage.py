"""
示例：算法如何同时获取通道数据和时间戳
"""
import sys
import os
import time
sys.path.insert(0, os.path.dirname(__file__))

from daq_wrapper import DaqConfig, DaqManager
import numpy as np

def my_algorithm(data: np.ndarray, start_timestamp: float, sample_rate: float):
    """
    用户算法示例

    参数:
        data: shape=(n_samples, n_channels)，通道电压数据
        start_timestamp: 数据流起始时间戳（Unix时间戳，秒）
        sample_rate: 采样率（Hz）
    """
    n_samples, n_channels = data.shape

    print(f"\n算法收到数据:")
    print(f"  数据 shape: {data.shape}")
    print(f"  起始时间戳: {start_timestamp}")
    print(f"  采样率: {sample_rate} Hz")

    # 计算每个采样点的时间戳
    timestamps = start_timestamp + np.arange(n_samples) / sample_rate

    print(f"\n前5个采样点的时间和数据:")
    for i in range(min(5, n_samples)):
        ch_values = ", ".join([f"CH{j}={data[i,j]:+.6f}V" for j in range(n_channels)])
        print(f"  t={timestamps[i]:.6f}s: {ch_values}")

    # 算法处理...
    # 例如：计算每个通道的RMS值
    rms_values = np.sqrt(np.mean(data**2, axis=0))
    print(f"\n各通道RMS值:")
    for i, rms in enumerate(rms_values):
        print(f"  CH{i}: {rms:.6f} V")

    return timestamps, rms_values


# 主程序
config = DaqConfig(
    local_ip="",                    # 留空自动检测
    device_ip="",                   # 留空自动连接第一台设备
    channels=[0, 1],
    sample_rate=100000,
    frame_size=1000,
    timestamp_in_data=True,         # 开启时间戳
    constant_current=True,
    timeout_ms=5000,
)

print("=" * 70)
print("算法使用示例：同时获取通道数据和时间戳")
print("=" * 70)

with DaqManager(config) as daq:
    time.sleep(0.1)

    # 读取数据
    frame = daq.read_frame()

    # 获取时间戳
    start_timestamp = daq.get_stream_timestamp()

    # 传递给算法
    timestamps, rms = my_algorithm(
        data=frame,
        start_timestamp=start_timestamp,
        sample_rate=config.sample_rate
    )

print("\n" + "=" * 70)
print("完成")
print("=" * 70)
