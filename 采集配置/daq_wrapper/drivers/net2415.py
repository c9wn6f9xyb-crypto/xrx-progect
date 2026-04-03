"""
NET2415 采集卡驱动实现
封装厂家 DLL 的所有 ctypes 调用细节
"""
import sys
import time
import socket
import platform
import struct
import warnings
from ctypes import CDLL, c_int, c_double, c_long, byref
from pathlib import Path
from typing import Dict, Any, Tuple, Optional

import numpy as np

from ..base import BaseDaqDriver
from ..config import DaqConfig


# ── 错误码 ──────────────────────────────────────────────────────────────────────
_ERRORS = {
    0:    "成功",
    17:   "请求未处理",
    18:   "全部数据已读取",
    20:   "数据缓冲溢出",
    55:   "设备复位失败",
    58:   "流等待超时",
    75:   "Socket 通讯失败",
    1001: "未知错误",
    1003: "无效句柄",
    1004: "设备未打开",
    1007: "未找到设备",
    1008: "通讯失败",
    1011: "通讯超时",
    1013: "当前模式不支持此操作",
    1016: "TCP 未创建",
    1018: "采集异常",
    1101: "TCP 本地返回错误",
    1102: "TCP 卡端返回错误",
    1103: "采集时 TCP 通信异常",
}

# ── 常量映射 ─────────────────────────────────────────────────────────────────────
_COUPLING_MAP = {
    # (coupling, constant_current) -> 恒流源寄存器值
    ("DC", False): 1,   # XC_DC
    ("AC", False): 2,   # XC_AC
    ("DC", True):  0,   # XC_CVS
    ("AC", True):  3,   # XC_CVSAC
}

_TRIGGER_MAP = {
    "SOFTWARE": 0,
    "RISING":   1,
    "FALLING":  2,
    "BOTH":     3,
}

_CLOCK_MAP = {
    "INTERNAL": 0,
    "EXTERNAL": 1,
}

_GAIN_MAP = {
    "BIP10V": 2,
    "BIP5V":  3,
    "BIP2V":  6,
    "BIP1V":  8,
}


# ── 工具函数 ─────────────────────────────────────────────────────────────────────

def _check(result: int, op: str = "") -> None:
    """统一检查 DLL 返回值，非 0 时抛出异常"""
    if result != 0:
        msg = _ERRORS.get(result, f"错误码 {result}")
        raise RuntimeError(f"NET2415 {op} 失败：{msg}（code={result}）")


def _ip_str_to_double(ip: str) -> float:
    """将 '192.168.1.200' 格式的 IP 编码为 DLL 所需的 double 值"""
    parts = [int(x) for x in ip.split(".")]
    return float(parts[3] << 24 | parts[2] << 16 | parts[1] << 8 | parts[0])


def _double_to_ip_str(val: float) -> str:
    """将 DLL 返回的 double 值解码为 IP 字符串"""
    v = int(val)
    return f"{v & 0xFF}.{(v >> 8) & 0xFF}.{(v >> 16) & 0xFF}.{(v >> 24) & 0xFF}"


def _double_to_mac_str(val: float) -> str:
    v = int(val)
    return "-".join(f"{(v >> (i * 8)) & 0xFF:02X}" for i in reversed(range(6)))


def _calc_freq_params(target_hz: float) -> Tuple[float, float, int]:
    """
    将目标采样率（Hz）反推为 NET2415 硬件参数：
        实际采样率 = 256000 × mul / div1 / div2

    mul  ∈ {1..128}（浮点）
    div1 ∈ {1..128}
    div2 ∈ {1, 2, 4}

    返回最接近的 (mul, div1, div2)
    """
    best: Optional[Tuple[float, float, int]] = None
    best_err = float("inf")
    for div2 in (1, 2, 4):
        for div1 in range(1, 129):
            mul = target_hz * div1 * div2 / 256000.0
            mul_clamped = max(1.0, min(128.0, round(mul)))
            actual = 256000.0 * mul_clamped / div1 / div2
            err = abs(actual - target_hz)
            if err < best_err:
                best_err = err
                best = (mul_clamped, float(div1), div2)
    assert best is not None
    return best


def _auto_lib_path() -> str:
    """
    根据当前平台和架构自动选择对应的库文件。
    查找路径：daq_wrapper 同级的 lib/ 目录。

    平台映射：
        Windows  64bit         → lib/net2415.dll
        Windows  32bit         → lib/net2415_x86.dll
        Linux    x86  64bit    → lib/libnet2415_64.so
        Linux    x86  32bit    → lib/libnet2415_32.so
        Linux    ARM  64bit    → lib/libnet2415_arm_64.so
        Linux    ARM  32bit    → lib/libnet2415_arm_32.so
        Linux    ARM  64bit BE → lib/libnet2415_arm_be_64.so
    """
    # __file__ = .../daq_wrapper/drivers/net2415.py
    # parent       = .../daq_wrapper/drivers/
    # parent.parent= .../daq_wrapper/
    # parent.parent.parent = 项目根目录（lib/ 在这里）
    lib_dir = Path(__file__).resolve().parent.parent.parent / "lib"

    system = platform.system()
    machine = platform.machine().lower()
    is_64bit = struct.calcsize("P") == 8
    is_big_endian = sys.byteorder == "big"

    if system == "Windows":
        name = "net2415.dll" if is_64bit else "net2415_x86.dll"
    elif system == "Linux":
        is_arm = "arm" in machine or "aarch" in machine
        if is_arm:
            if is_64bit and is_big_endian:
                name = "libnet2415_arm_be_64.so"
            elif is_64bit:
                name = "libnet2415_arm_64.so"
            else:
                name = "libnet2415_arm_32.so"
        else:
            name = "libnet2415_64.so" if is_64bit else "libnet2415_32.so"
    else:
        raise RuntimeError(f"不支持的操作系统：{system}")

    path = lib_dir / name
    if not path.exists():
        raise FileNotFoundError(
            f"未找到库文件：{path}\n"
            f"请将厂家提供的库文件放入 lib/ 目录，文件名应为：{name}"
        )
    return str(path)


# ── 驱动实现 ─────────────────────────────────────────────────────────────────────

class Net2415Driver(BaseDaqDriver):
    """NET2415 系列采集卡驱动"""

    def __init__(self) -> None:
        self._dll = None
        self._handle = c_int(0)
        self._config: Optional[DaqConfig] = None
        self._n_channels = 0
        self._connected = False
        self._streaming = False

    # ── 连接 ─────────────────────────────────────────────────────────────────────

    def connect(self, config: DaqConfig) -> None:
        self._config = config
        self._n_channels = len(config.channels)

        # 1. 加载 DLL/SO
        lib_path = config.dll_path or _auto_lib_path()
        try:
            self._dll = CDLL(lib_path)
        except OSError as e:
            raise RuntimeError(
                f"NET2415：无法加载库文件 {lib_path}，"
                f"请确认文件存在且有执行权限。原错误：{e}"
            )

        # 2. 设置本地 IP
        local_ip = config.local_ip or self._detect_local_ip()
        val = c_double(_ip_str_to_double(local_ip))
        _check(self._dll.ePut(0, 1000, 1800, byref(val), 0), "设置本地 IP")

        # 3. 扫描设备
        num_found = c_long(0)
        ids = (c_long * 16)()
        addrs = (c_double * 16)()
        _check(self._dll.ListAll(byref(num_found), ids, addrs), "扫描设备")
        if num_found.value == 0:
            raise RuntimeError("NET2415：未扫描到任何设备，请检查网络连接")

        # 4. 选择目标设备 IP
        target_ip = config.device_ip
        if not target_ip:
            target_ip = _double_to_ip_str(addrs[0])
        else:
            found_ips = [_double_to_ip_str(addrs[i]) for i in range(num_found.value)]
            if target_ip not in found_ips:
                raise RuntimeError(
                    f"NET2415：未找到 IP={target_ip} 的设备，"
                    f"已发现：{found_ips}"
                )

        # 5. 打开设备
        handle = c_int(0)
        _check(
            self._dll.OpenDAQDevice(target_ip.encode("utf-8"), 0, byref(handle)),
            f"打开设备 {target_ip}"
        )
        self._handle = handle

        # 6. 建立 TCP 连接（重试 3 次）
        ret = 0
        for _ in range(3):
            ret = self._dll.CreateTCP(self._handle, 0)
            if ret == 0:
                break
            time.sleep(0.1)
        else:
            raise RuntimeError(f"NET2415：TCP 连接失败（重试 3 次），code={ret}")

        self._connected = True

        # 7. 写 AD 配置
        self._apply_ad_config(config)

        # 8. 启动采集
        self.start()

    def disconnect(self) -> None:
        if not self._connected:
            return
        if self._streaming:
            self.stop()
        time.sleep(2)  # 官方示例要求 stop 后等待 2s 再关 TCP
        if self._dll:
            self._dll.CloseTCP(self._handle)
            self._dll.CloseDAQDevice(self._handle)
        self._connected = False

    # ── 采集控制 ─────────────────────────────────────────────────────────────────

    def start(self) -> None:
        # 先发一次 STOP，防止上次未正常结束留下的状态
        self._dll.ePut(self._handle, 203, 0, 0, 0)
        _check(self._dll.ePut(self._handle, 202, 0, 0, 0), "启动 AD 流")
        self._streaming = True

    def stop(self) -> None:
        if self._dll and self._streaming:
            self._dll.ePut(self._handle, 203, 0, 0, 0)
        self._streaming = False

    # ── 数据读取 ─────────────────────────────────────────────────────────────────

    def read(self, n_samples: int) -> np.ndarray:
        """
        阻塞读取 n_samples 个采样点（每通道）。
        返回 shape=(n_samples, n_channels)，单位 V。
        """
        assert self._config is not None
        ch = self._n_channels
        total_needed = n_samples * ch

        buf_list = []
        collected = 0
        deadline = time.time() + self._config.timeout_ms / 1000.0

        while collected < total_needed:
            if time.time() > deadline:
                raise TimeoutError(
                    f"NET2415 read() 超时：已采集 {collected}/{total_needed} 个点"
                )

            # 查询缓冲区可用长度
            avail = c_double(0)
            dummy = c_long(0)
            ret = self._dll.eGet(self._handle, 205, 0, byref(avail), byref(dummy))
            if ret != 0 or avail.value == 0:
                time.sleep(0.001)
                continue

            # 限制单次读取量，对齐到通道数
            want = min(int(avail.value), total_needed - collected)
            want = (want // ch) * ch
            if want == 0:
                time.sleep(0.001)
                continue

            raw = (c_double * want)()
            read_len = c_long(want)
            ret = self._dll.eGet(self._handle, 204, 0, raw, byref(read_len))
            if ret == 1103:  # DAQE_AD_TCPERROR：TCP 断了，尝试重建
                self._reconnect_tcp()
                continue
            _check(ret, "读取 AD 数据")

            buf_list.append(np.ctypeslib.as_array(raw).copy())
            collected += want

        flat = np.concatenate(buf_list)[:total_needed]
        return flat.reshape(n_samples, ch)

    # ── 设备信息 ─────────────────────────────────────────────────────────────────

    def get_device_info(self) -> Dict[str, Any]:
        val = c_double(0)
        dummy = c_long(0)

        def _get(ch: int) -> float:
            self._dll.eGet(self._handle, 1001, ch, byref(val), byref(dummy))
            return val.value

        return {
            "serial_number":    f"{int(_get(15)):08X}",
            "ip_address":       _double_to_ip_str(_get(0)),
            "netmask":          _double_to_ip_str(_get(1)),
            "gateway":          _double_to_ip_str(_get(2)),
            "mac_address":      _double_to_mac_str(_get(3)),
            "hardware_version": f"{_get(10):.2f}",
            "firmware_version": f"{_get(11):.2f}",
            "port":             int(_get(13)),
        }

    # ── 内部方法 ─────────────────────────────────────────────────────────────────

    def _apply_ad_config(self, cfg: DaqConfig) -> None:
        h = self._handle
        dll = self._dll

        def put(ch: int, val_f: float, x1: int = 0) -> None:
            v = c_double(val_f)
            _check(dll.ePut(h, 1000, ch, byref(v), x1), f"配置 channel={ch}")

        # 通道选择（16 个槽位，选中置 1）
        ch_sel = (c_double * 16)(*([0.0] * 16))
        for idx in cfg.channels:
            if 0 <= idx <= 15:
                ch_sel[idx] = 1.0
        _check(dll.ePut(h, 1000, 4008, ch_sel, 0), "配置通道选择")

        # 采样率
        mul, div1, div2 = _calc_freq_params(cfg.sample_rate)
        actual_rate = 256000.0 * mul / div1 / div2
        if abs(actual_rate - cfg.sample_rate) / cfg.sample_rate > 0.01:
            warnings.warn(
                f"NET2415：目标采样率 {cfg.sample_rate} Hz，"
                f"实际设置为 {actual_rate:.1f} Hz"
            )
        put(4001, div1)
        v_mul = c_double(mul)
        v_div2 = c_long(div2)
        _check(dll.ePut(h, 1000, 4002, byref(v_mul), byref(v_div2)), "配置倍频")

        # 增益/量程
        gain_val = float(_GAIN_MAP.get(cfg.gain_range.upper(), 2))  # 默认 BIP10V
        gain_arr = (c_double * 16)(*([gain_val] * 16))
        _check(dll.ePut(h, 1000, 2000, gain_arr, 0), "配置增益")

        # 耦合 / 恒流源
        cvs_val = float(_COUPLING_MAP.get(
            (cfg.coupling.upper(), cfg.constant_current), 1  # 默认 DC
        ))
        cvs_arr = (c_double * 16)(*([cvs_val] * 16))
        _check(dll.ePut(h, 1000, 4106, cvs_arr, 0), "配置耦合/恒流源")

        # 触发模式
        put(4107, float(_TRIGGER_MAP.get(cfg.trigger.upper(), 0)))

        # 时钟
        put(4110, float(_CLOCK_MAP.get(cfg.clock.upper(), 0)))

        # 定长采集
        put(4003, float(cfg.fixed_length))

        # 校准
        put(4200, 1.0 if cfg.use_calibration else 0.0)

        # 通信超时
        put(21, float(cfg.timeout_ms))

    def _reconnect_tcp(self) -> None:
        """TCP 异常时重建连接并重启采集"""
        self._dll.CloseTCP(self._handle)
        time.sleep(0.5)
        ret = 0
        for _ in range(3):
            ret = self._dll.CreateTCP(self._handle, 0)
            if ret == 0:
                break
            time.sleep(0.2)
        else:
            raise RuntimeError("NET2415：TCP 重连失败")
        self.start()

    @staticmethod
    def _detect_local_ip() -> str:
        """自动获取本机第一个非回环 IP"""
        hostname = socket.gethostname()
        try:
            _, _, ip_list = socket.gethostbyname_ex(hostname)
            for ip in ip_list:
                if not ip.startswith("127."):
                    return ip
        except Exception:
            pass
        return "127.0.0.1"
