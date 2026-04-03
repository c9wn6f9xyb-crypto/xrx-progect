"""
联调入口脚本
运行前修改下方两个参数：
  device_ip  → 采集卡实际 IP
  channels   → 实际接线的通道号列表
"""
import sys
import os
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))

from daq_wrapper import DaqConfig, DaqManager

# ── 修改这里 ──────────────────────────────────────────────────────────────────
config = DaqConfig(
    # ── 网络连接 ──────────────────────────────────────────────────────────────
    local_ip="192.168.1.37",        # 本机网卡 IP，留空自动选择
    device_ip="192.168.1.63",       # 采集卡 IP，留空自动扫描

    # ── 采集参数 ──────────────────────────────────────────────────────────────
    channels=[0],                   # 激活的通道号，从0开始，最多 [0,1,2,3]
    sample_rate=100000,             # 采样率 Hz，硬件会自动取最接近值
    frame_size=1000000,               # 每次 read_frame() 返回的点数

    # ── 信号调理 ──────────────────────────────────────────────────────────────
    coupling="DC",                  # 耦合模式："DC"（直流） / "AC"（交流）
    gain_range="BIP10V",            # 量程："BIP10V"(±10V) / "BIP5V" / "BIP2V" / "BIP1V"
    constant_current=True,         # 是否开启 IEPE 恒流源（接 IEPE 传感器时设 True）

    # ── 触发与时钟 ────────────────────────────────────────────────────────────
    trigger="SOFTWARE",             # 触发模式："SOFTWARE"（软触发） / "RISING"（上升沿） / "FALLING"（下降沿） / "BOTH"（双边沿）
    clock="INTERNAL",               # 时钟源："INTERNAL"（内时钟） / "EXTERNAL"（外时钟）

    # ── 高级参数 ──────────────────────────────────────────────────────────────
    timeout_ms=15000,               # 通信超时时间 ms
    use_calibration=False,          # 是否使用出厂校准系数
    fixed_length=0,                 # 定长采集点数，0 = 连续采集；填 N = 采满 N 点后停止
    pre_trigger_samples=0,          # 预采集点数：触发前额外保留的点数，0 = 关闭；仅外触发模式有效
    rtc_sync=False,                 # 是否在连接时将采集卡时钟同步到本机时间
    timestamp_in_data=False,        # 是否在数据中附带时间戳；开启后需注意数据格式变化
)
# ─────────────────────────────────────────────────────────────────────────────

with DaqManager(config) as daq:

    # 打印设备信息，确认连接正常
    info = daq.get_device_info()
    print("连接成功，设备信息：")
    for k, v in info.items():
        print(f"  {k}: {v}")
    print()

    # 读一帧数据，确认数据正常
    print(f"开始采集，每帧 {config.frame_size} 点，{len(config.channels)} 个通道...")
    frame = daq.read_frame()
    print(f"数据 shape: {frame.shape}")
    print("各通道第一个采样值（V）：")
    for i, ch in enumerate(config.channels):
        plt.subplot(len(config.channels), 1, i + 1)
        plt.plot(frame[:, i])
        print(f"  CH{ch}: {frame[0, i]:.6f} V")
    plt.show()
