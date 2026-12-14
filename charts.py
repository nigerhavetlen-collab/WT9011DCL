import vtk


def make_chart(renderer, title, y_label, series_defs, y_range):

    # ========================================================
    # Таблица данных
    # ========================================================

    table = vtk.vtkTable()

    time_arr = vtk.vtkDoubleArray()
    time_arr.SetName("Time")

    table.AddColumn(time_arr)

    value_arrays = []

    for name, _ in series_defs:

        arr = vtk.vtkDoubleArray()
        arr.SetName(name)

        table.AddColumn(arr)

        value_arrays.append(arr)

    # ========================================================
    # Создание графика
    # ========================================================

    chart = vtk.vtkChartXY()

    chart.SetTitle(title)
    chart.SetShowLegend(True)

    # Не рисовать график без данных
    chart.SetVisible(False)

    # ========================================================
    # Настройка осей
    # ========================================================

    axis_x = chart.GetAxis(vtk.vtkAxis.BOTTOM)
    axis_y = chart.GetAxis(vtk.vtkAxis.LEFT)

    axis_x.SetTitle("Time, s")
    axis_y.SetTitle(y_label)

    axis_x.SetBehavior(vtk.vtkAxis.FIXED)
    axis_x.SetRange(0.0, 10.0)

    axis_y.SetBehavior(vtk.vtkAxis.FIXED)
    axis_y.SetRange(y_range[0], y_range[1])

    # ========================================================
    # Создание линий
    # ========================================================

    plots = []

    for name, color in series_defs:

        plot = chart.AddPlot(vtk.vtkChart.LINE)

        plot.SetInputData(table, "Time", name)

        plot.SetColor(
            color[0],
            color[1],
            color[2],
            255
        )

        plot.SetWidth(2.0)

        # НЕ рисовать пустую линию
        plot.SetVisible(False)

        plots.append(plot)

    # ========================================================
    # Создание контекстной сцены
    # ========================================================

    scene = vtk.vtkContextScene()

    scene.SetRenderer(renderer)
    scene.AddItem(chart)

    context_actor = vtk.vtkContextActor()

    context_actor.SetScene(scene)

    renderer.AddActor(context_actor)

    # ========================================================
    # Возврат объектов графика
    # ========================================================

    return {
        "title": title,
        "actor": context_actor,
        "scene": scene,
        "chart": chart,
        "table": table,
        "time_arr": time_arr,
        "value_arrays": value_arrays,
        "plots": plots,
        "axis_x": axis_x,
        "axis_y": axis_y,
        "initialized": False,
        "update_count": 0
    }


def update_chart_table(chart_data, t_deque, value_deques):

    n = len(t_deque)

    table = chart_data["table"]
    chart = chart_data["chart"]
    scene = chart_data["scene"]

    time_arr = chart_data["time_arr"]
    value_arrays = chart_data["value_arrays"]

    plots = chart_data["plots"]

    # ========================================================
    # Защита от рисования линии с количеством точек < 2
    # ========================================================

    if n < 2:

        chart.SetVisible(False)

        for plot in plots:
            plot.SetVisible(False)

        chart_data["initialized"] = False

        return

    # ========================================================
    # Проверка согласованности массивов
    # ========================================================

    if len(value_arrays) != len(value_deques):

        raise ValueError(
            "Количество массивов данных не совпадает"
        )

    for dq in value_deques:

        if len(dq) != n:

            raise ValueError(
                f"Длина массива данных {len(dq)} "
                f"не совпадает с длиной времени {n}"
            )

    # ========================================================
    # Изменение количества строк через vtkTable
    # ========================================================

    if table.GetNumberOfRows() != n:

        table.SetNumberOfRows(n)

    # ========================================================
    # Заполнение массива времени
    # ========================================================

    for i, t in enumerate(t_deque):

        time_arr.SetValue(i, float(t))

    time_arr.Modified()

    # ========================================================
    # Заполнение массивов значений
    # ========================================================

    for arr, dq in zip(value_arrays, value_deques):

        for i, value in enumerate(dq):

            arr.SetValue(i, float(value))

        arr.Modified()

    # ========================================================
    # Явное обновление таблицы
    # ========================================================

    table.Modified()

    # ========================================================
    # Контроль количества строк
    # ========================================================

    rows = table.GetNumberOfRows()

    if rows < 2:

        chart.SetVisible(False)

        print(
            f"[ERROR] {chart_data['title']}: "
            f"Недостаточно строк: {rows}"
        )

        return

    # ========================================================
    # Скользящее окно времени
    # ========================================================

    t_max = float(t_deque[-1])

    x_min = max(0.0, t_max - 10.0)
    x_max = max(10.0, t_max)

    chart_data["axis_x"].SetRange(x_min, x_max)

    # ========================================================
    # Разрешаем отрисовку только после заполнения таблицы
    # ========================================================

    if not chart_data["initialized"]:

        for plot in plots:

            plot.SetVisible(True)

        chart.SetVisible(True)

        chart_data["initialized"] = True

        print(
            f"[OK] {chart_data['title']} initialized. "
            f"Rows: {rows}"
        )

    # ========================================================
    # Обновление линий
    # ========================================================

    for plot in plots:

        plot.Modified()

    # ========================================================
    # Обновление графика
    # ========================================================

    chart.Update()

    chart.RecalculateBounds()

    scene.SetDirty(True)

    # ========================================================
    # Диагностика — каждые 50 обновлений
    # ========================================================

    chart_data["update_count"] += 1

    if chart_data["update_count"] % 50 == 0:

        print(
            f"\n[CHART] {chart_data['title']}"
        )

        print(
            f"History length: {n}"
        )

        print(
            f"Table rows: {table.GetNumberOfRows()}"
        )

        print(
            f"Table columns: {table.GetNumberOfColumns()}"
        )

        print(
            f"Time tuples: {time_arr.GetNumberOfTuples()}"
        )

        print(
            f"Time range: "
            f"{t_deque[0]:.2f} ... {t_deque[-1]:.2f}"
        )

        for arr in value_arrays:

            print(
                f"{arr.GetName()}: "
                f"tuples={arr.GetNumberOfTuples()}, "
                f"last={arr.GetValue(n - 1):.4f}"
            )

        for i, plot in enumerate(plots):

            input_table = plot.GetInput()

            if input_table is not None:

                print(
                    f"Plot {i}: "
                    f"rows={input_table.GetNumberOfRows()}, "
                    f"visible={plot.GetVisible()}"
                )
            else:

                print(
                    f"Plot {i}: INPUT IS NONE"
                )
