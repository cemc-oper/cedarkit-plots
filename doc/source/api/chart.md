---
mystnb:
  execution_mode: 'off'
---

# `cedarkit.plots.chart`

## 单图数据绑定

```python
Panel.plot(self, data, v=None, *, style=None, subplots="all",
           data_crs="auto", vector_basis="auto", id=None, zorder=None)
```

一次调用登记一个 `PlotLayer`。传一个二维 `DataArray` 绘制标量场，按 U、V 次序传两个同网格场绘制风羽。第二个位置参数留给 V，样式用 `style=` 传入。省略样式或传 `"auto"` 时按注册表匹配，填色、等值线、风羽分别沿用叠放顺序 1、2、3。`id` 和 `zorder` 可以显式覆盖。

空的单图布局在第一次成功绑定时创建 Chart。已有唯一 Chart 时，图层追加到该 Chart。有多个 Chart 或空的多图布局时，在目标 Chart 上调用 `contourf`、`contour` 或 `barbs`。`subplots="all"` 表示这个 Chart 每次渲染时启用的全部绘图区。只画主图传 `"main"`，固定多个目标可传名称列表或元组。

| 传入的二维场与目标 | `data_crs="auto"` | `vector_basis="auto"` |
| --- | --- | --- |
| XY 子图 | `None` | 风分量沿 x、y 轴绘制 |
| 地图，纬度和经度依次为一维维度坐标，身份与南北、东西方向单位明确 | `PlateCarree()` | 标量无需方向 |
| 地图，U/V 的 `standard_name` 为 `eastward_wind`、`northward_wind` | 按两场维度坐标识别 | `"earth"` |
| 地图，U/V 分别为 `x_wind`、`y_wind`（含各自的 `grid_eastward_wind`、`grid_northward_wind` 别名） | 投影网格需传输入 CRS | `"grid"` |
| 地图，两个分量均有整数属性 `GRIB_uvRelativeToGrid` | 按两场维度坐标识别 | 两者均为 0 取 `"earth"`，均为 1 取 `"grid"` |
| 地图，方向标记缺失、顺序颠倒或彼此矛盾 | 按两场维度坐标识别 | 提示检查 U、V 并显式传入已知的 `vector_basis` |

地球相对风使用 `PlateCarree()` 输入坐标。地图和 XY 混合时，先用 `subplots` 选定同类目标。经纬度识别使用维度坐标名或 `standard_name` 以及方向单位。风向识别使用调用者传入的属性。[CF 标准名表](https://cfconventions.org/Data/cf-standard-names/current/build/cf-standard-name-table.html)

以 IFS 样本 `ifs_eastasia_2026090712_f024.grib2` 为例，`reki.from_source(...).sel(parameter=...).one().to_xarray()` 取出的三个场均为 241 × 361 的纬度、经度网格，坐标单位分别为 `degrees_north`、`degrees_east`。气温以 K 给出，须先用 `prepare_field(..., units="degC", temperature_kind="absolute")` 准备业务样式所需的单位。两个风分量有 `cedarkit_parameter_id` 和 `m/s` 单位，缺少风向属性。该文件的原始 GRIB 两个分量均为地球相对风，因此绑定时可写 `vector_basis="earth"`。用 cfgrib 显式读取 `uvRelativeToGrid` 得到的两个字段则同时带有方向标记，可以自动识别。

### 气温填色与主图风羽

将旧写法 `panel.plot(t2m, "t2m:cn_summer")` 的第二个参数改为关键字 `style="t2m:cn_summer"`。原来依赖 `Chart.barbs()` 默认主图的代码，迁移到 `Panel.plot()` 时写上 `subplots="main"`。下面的示例可以直接运行。

```{literalinclude} ../examples/panel_plot.py
:language: python
```

```{eval-rst}
.. automodule:: cedarkit.plots.chart
   :members:
   :undoc-members:
   :show-inheritance:
```

## 内容与渲染类型

```{eval-rst}
.. automodule:: cedarkit.plots.chart.core
   :members:
   :undoc-members:
   :show-inheritance:
```
