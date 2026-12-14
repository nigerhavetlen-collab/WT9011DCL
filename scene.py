import math

import vtk

from imu_bridge import vec_length


def make_direction_transform(direction, scale):
    """Строит трансформацию для стрелки, направленной вдоль вектора direction,
    с длиной, заданной scale."""
    transform = vtk.vtkTransform()
    length = vec_length(direction)
    if length < 1e-6:
        transform.Scale(0.0001, 0.0001, 0.0001)
        return transform

    d = [c / length for c in direction]
    x_axis = [1.0, 0.0, 0.0]
    dot = max(-1.0, min(1.0, sum(a * b for a, b in zip(x_axis, d))))
    angle = math.degrees(math.acos(dot))

    axis = [x_axis[1] * d[2] - x_axis[2] * d[1],
            x_axis[2] * d[0] - x_axis[0] * d[2],
            x_axis[0] * d[1] - x_axis[1] * d[0]]
    axis_len = vec_length(axis)
    if axis_len < 1e-6:
        axis = [0.0, 1.0, 0.0] if dot > 0 else [0.0, 0.0, 1.0]
    else:
        axis = [c / axis_len for c in axis]

    transform.RotateWXYZ(angle, axis[0], axis[1], axis[2])
    transform.Scale(scale, scale, scale)
    return transform


def build_cube_actors():
    """Создаёт куб, триаду осей (вращаются вместе с датчиком),
    жёлтую стрелку интенсивности движения и текстовую подпись."""
    cube = vtk.vtkCubeSource()
    cube.SetXLength(2.0)
    cube.SetYLength(1.0)
    cube.SetZLength(0.5)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputConnection(cube.GetOutputPort())
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    actor.GetProperty().SetOpacity(0.3)

    axes = vtk.vtkAxesActor()
    axes.SetTotalLength(1.6, 1.6, 1.6)
    axes.SetShaftTypeToCylinder()
    axes.SetCylinderRadius(0.02)

    arrow_source = vtk.vtkArrowSource()
    arrow_mapper = vtk.vtkPolyDataMapper()
    arrow_mapper.SetInputConnection(arrow_source.GetOutputPort())
    intensity_actor = vtk.vtkActor()
    intensity_actor.SetMapper(arrow_mapper)
    intensity_actor.GetProperty().SetColor(1.0, 1.0, 0.0)

    text_actor = vtk.vtkTextActor()
    text_actor.SetInput("Motion intensity: 0.00 m/s^2")
    text_actor.GetTextProperty().SetFontSize(20)
    text_actor.GetTextProperty().SetColor(1.0, 1.0, 1.0)
    text_actor.SetPosition(10, 10)

    return actor, axes, intensity_actor, text_actor


def build_window():
    """Создаёт ОДНО окно с тремя выводами:
    слева - 3D-сцена с кубом, справа сверху - график ускорений,
    справа снизу - график углов. Один интерактор на всё окно -
    это важно для стабильной работы Bluetooth (Bleak/WinRT) на Windows."""
    renderer = vtk.vtkRenderer()
    renderer.SetViewport(0.0, 0.0, 0.55, 1.0)
    renderer.SetBackground(0.1, 0.1, 0.2)

    accel_renderer = vtk.vtkRenderer()
    accel_renderer.SetViewport(0.55, 0.5, 1.0, 1.0)
    accel_renderer.SetBackground(1.0, 1.0, 1.0)
    accel_renderer.InteractiveOff()  #

    angle_renderer = vtk.vtkRenderer()
    angle_renderer.SetViewport(0.55, 0.0, 1.0, 0.5)
    angle_renderer.SetBackground(1.0, 1.0, 1.0)
    angle_renderer.InteractiveOff()

    render_win = vtk.vtkRenderWindow()
    render_win.SetSize(1300, 700)
    render_win.SetWindowName("WT9011DCL - ориентация, интенсивность движения, графики")
    render_win.AddRenderer(renderer)
    render_win.AddRenderer(accel_renderer)
    render_win.AddRenderer(angle_renderer)

    interactor = vtk.vtkRenderWindowInteractor()
    interactor.SetRenderWindow(render_win)

    return render_win, interactor, renderer, accel_renderer, angle_renderer
