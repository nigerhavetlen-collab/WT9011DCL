import asyncio
import time
import os
from collections import deque


import vtk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

VTK_LOG_FILE = os.path.join(BASE_DIR, "vtk_errors.log")

vtk_log = vtk.vtkFileOutputWindow()

# Путь к файлу
vtk_log.SetFileName(VTK_LOG_FILE)

# Перезаписывать лог при каждом запуске
vtk_log.SetAppend(0)

# Записывать сообщения сразу на диск
vtk_log.SetFlush(1)

# Перенаправить сообщения VTK в файл
vtk.vtkOutputWindow.SetInstance(vtk_log)

print("VTK logging enabled")
print("VTK log:", VTK_LOG_FILE)
print("VTK version:", vtk.vtkVersion.GetVTKVersion())

from imu_bridge import BluetoothIMUBridge, G
from charts import make_chart, update_chart_table
from scene import build_cube_actors, build_window, make_direction_transform

HISTORY_LEN = 1000  


def main():
    imu = BluetoothIMUBridge()

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    bt_task = loop.create_task(imu.run_bluetooth())

    start_time = time.monotonic()

    # --- Буферы истории для графиков (скользящее окно по времени) ---
    time_history = deque(maxlen=HISTORY_LEN)
    accel_x_history = deque(maxlen=HISTORY_LEN)
    accel_y_history = deque(maxlen=HISTORY_LEN)
    accel_z_history = deque(maxlen=HISTORY_LEN)
    roll_history = deque(maxlen=HISTORY_LEN)
    pitch_history = deque(maxlen=HISTORY_LEN)
    yaw_history = deque(maxlen=HISTORY_LEN)

    # --- 3D-сцена и окно (один renderWin, один interactor) ---
    actor, axes, intensity_actor, text_actor = build_cube_actors()
    render_win, interactor, renderer, accel_renderer, angle_renderer = build_window()

    renderer.AddActor(actor)
    renderer.AddActor(axes)
    renderer.AddActor(intensity_actor)
    renderer.AddActor(text_actor)

# ============================================================
# График ускорений
# ============================================================

    accel_chart = make_chart(
        accel_renderer,
        "Acceleration",
        "Acceleration, g",
        [
            ("AccX", (220, 20, 20)),
            ("AccY", (20, 160, 20)),
            ("AccZ", (20, 90, 220))
        ],
        (-20.0, 20.0)
    )

# ============================================================
# График углов
# ============================================================

    angle_chart = make_chart(
        angle_renderer,
        "Angles",
        "Angle, deg",
        [
            ("Roll", (220, 20, 20)),
            ("Pitch", (20, 160, 20)),
            ("Yaw", (20, 90, 220))
        ],
        (-200.0, 200.0)
    )

    def update_scene(obj, event):
        loop.run_until_complete(asyncio.sleep(0))

        q = imu.quaternion
        vtk_q = vtk.vtkQuaterniond(q[0], q[1], q[2], q[3])
        rot_matrix = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
        vtk_q.ToMatrix3x3(rot_matrix)

        transform = vtk.vtkTransform()
        matrix4x4 = vtk.vtkMatrix4x4()
        for i in range(3):
            for j in range(3):
                matrix4x4.SetElement(i, j, rot_matrix[i][j])
        transform.SetMatrix(matrix4x4)

        actor.SetUserTransform(transform)
        axes.SetUserTransform(transform)

        if imu.calibrating:
            text_actor.SetInput("Calibrating... keep sensor still")
            arrow_scale = 0.0001
            direction = [0.0, 0.0, 0.0]
        else:
            intensity = imu.motion_intensity
            text_actor.SetInput(
                f"Motion intensity: {intensity:.2f} m/s^2  ({intensity / G:.2f} g)\n[R] - recalibrate"
            )
            arrow_scale = max(0.3, min(intensity * 0.5, 3.0))
            direction = imu.dynamic_accel

        intensity_actor.SetUserTransform(make_direction_transform(direction, arrow_scale))

           # ============================================================
    # Обновление истории
    # ============================================================

        now = time.monotonic() - start_time

        time_history.append(now)

        ax, ay, az = imu.accel_g

        accel_x_history.append(ax)
        accel_y_history.append(ay)
        accel_z_history.append(az)

        roll, pitch, yaw = imu.angles

        roll_history.append(roll)
        pitch_history.append(pitch)
        yaw_history.append(yaw)

        # ============================================================
        # Обновление графика ускорений
        # ============================================================

        update_chart_table(
            accel_chart,
            time_history,
            [
                accel_x_history,
                accel_y_history,
                accel_z_history
            ]
        )

        # ============================================================
        # Обновление графика углов
        # ============================================================

        update_chart_table(
            angle_chart,
            time_history,
            [
                roll_history,
                pitch_history,
                yaw_history
            ]
        )

        # ============================================================
        # Отрисовка общего окна
        # ============================================================

        render_win.Render()

    def on_key_press(obj, event):
        key = interactor.GetKeySym()
        if key in ("r", "R"):
            imu.recalibrate()
            print("Recalibrating...")

    interactor.Initialize()
    interactor.AddObserver('TimerEvent', update_scene)
    interactor.AddObserver('KeyPressEvent', on_key_press)
    interactor.CreateRepeatingTimer(20)

    print("Ожидание Bluetooth-данных...")
    render_win.Render()
    interactor.Start()


if __name__ == "__main__":
    main()
