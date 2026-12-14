import asyncio
import math
import struct

from bleak import BleakClient, BleakScanner
from bleak.backends.winrt.util import allow_sta

# WinRT (Bluetooth на Windows) требует этого при работе с GUI-окнами VTK.
allow_sta()

NOTIFY_UUID = "0000ffe4-0000-1000-8000-00805f9a34fb"
G = 9.80665
SMOOTHING = 0.25


def euler_to_quaternion(roll_deg, pitch_deg, yaw_deg):
    roll = math.radians(roll_deg)
    pitch = math.radians(pitch_deg)
    yaw = math.radians(yaw_deg)

    cr = math.cos(roll * 0.5)
    sr = math.sin(roll * 0.5)
    cp = math.cos(pitch * 0.5)
    sp = math.sin(pitch * 0.5)
    cy = math.cos(yaw * 0.5)
    sy = math.sin(yaw * 0.5)

    w = cr * cp * cy + sr * sp * sy
    x = sr * cp * cy - cr * sp * sy
    y = cr * sp * cy + sr * cp * sy
    z = cr * cp * sy - sr * sp * cy
    return [w, x, y, z]


def quat_to_matrix(q):
    w, x, y, z = q
    return [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]


def mat_vec_mul(m, v):
    return [sum(m[i][j] * v[j] for j in range(3)) for i in range(3)]


def vec_length(v):
    return math.sqrt(sum(c * c for c in v))


class BluetoothIMUBridge:
    """Подключается к датчику WitMotion WT9011DCL по BLE и хранит
    текущую ориентацию (кватернион), интенсивность движения и сырые
    данные (ускорение, углы) для графиков."""

    def __init__(self):
        self.quaternion = [1.0, 0.0, 0.0, 0.0]
        self.device_address = None

        self.calibrating = True
        self.calib_samples = []
        self.calib_target = 60
        self.gravity_bias = [0.0, 0.0, G]

        self.motion_intensity = 0.0
        self.dynamic_accel = [0.0, 0.0, 0.0]

        # Сырые значения для графиков (всегда актуальны, не зависят от калибровки)
        self.accel_g = [0.0, 0.0, 0.0]
        self.angles = [0.0, 0.0, 0.0]  # roll, pitch, yaw

    def notification_handler(self, sender, data):
        if len(data) >= 20 and data[0] == 0x55 and data[1] == 0x61:
            vals = struct.unpack('<9h', data[2:20])
            accx_raw, accy_raw, accz_raw = vals[0], vals[1], vals[2]
            angx_raw, angy_raw, angz_raw = vals[6], vals[7], vals[8]

            roll = angx_raw / 32768.0 * 180.0
            pitch = angy_raw / 32768.0 * 180.0
            yaw = angz_raw / 32768.0 * 180.0
            self.quaternion = euler_to_quaternion(roll, pitch, yaw)
            self.angles = [roll, pitch, yaw]

            accel_g = [accx_raw / 32768.0 * 16.0,
                       accy_raw / 32768.0 * 16.0,
                       accz_raw / 32768.0 * 16.0]
            self.accel_g = accel_g

            accel_mag_g = vec_length(accel_g)
            raw_intensity = abs(accel_mag_g - 1.0) * G
            self.motion_intensity += SMOOTHING * (raw_intensity - self.motion_intensity)

            accel_ms2 = [a * G for a in accel_g]
            rot = quat_to_matrix(self.quaternion)
            world_accel = mat_vec_mul(rot, accel_ms2)

            if self.calibrating:
                self.calib_samples.append(world_accel)
                if len(self.calib_samples) >= self.calib_target:
                    n = len(self.calib_samples)
                    self.gravity_bias = [
                        sum(s[0] for s in self.calib_samples) / n,
                        sum(s[1] for s in self.calib_samples) / n,
                        sum(s[2] for s in self.calib_samples) / n,
                    ]
                    self.calibrating = False
                    print("Калибровка завершена, bias:", self.gravity_bias)
                return

            corrected = [world_accel[i] - self.gravity_bias[i] for i in range(3)]
            for i in range(3):
                self.dynamic_accel[i] += SMOOTHING * (corrected[i] - self.dynamic_accel[i])

    def recalibrate(self):
        self.calibrating = True
        self.calib_samples = []

    async def run_bluetooth(self):
        print("Поиск WT9011DCL...")
        try:
            devices = await BleakScanner.discover(timeout=10.0)
        except Exception as e:
            print("Ошибка сканирования:", e)
            return

        for d in devices:
            if d.name and "WT" in d.name:
                self.device_address = d.address
                break

        if not self.device_address:
            print("Датчик не найден!")
            return

        try:
            async with BleakClient(self.device_address) as client:
                print(f"Подключено к {self.device_address}")
                await client.start_notify(NOTIFY_UUID, self.notification_handler)
                while True:
                    await asyncio.sleep(1.0)
        except Exception as e:
            print("Ошибка подключения:", e)
