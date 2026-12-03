"""用同一组气温和风羽图层保存两种东亚版式。"""

import numpy as np

from cedarkit.plots import Panel
from cedarkit.plots.templates import east_asia
from cedarkit.plots.testing import east_asia_temperature_field, east_asia_wind_fields

# 合成场的坐标覆盖主图和南海附图，风场使用较疏的网格。
lon, lat = np.arange(60., 151.), np.arange(0., 66.)
t2m = east_asia_temperature_field(coords=(lon, lat)).assign_attrs(temperature_kind="absolute")
u, v = east_asia_wind_fields(coords=(lon[::3], lat[::3]))
for field in (t2m, u, v):
    field.latitude.attrs["units"] = "degrees_north"
    field.longitude.attrs["units"] = "degrees_east"

with Panel(template=east_asia()) as panel:
    temperature = panel.plot(t2m, style="t2m:cn_summer")
    panel.plot(u, v, style="wind:cn_mps", subplots="main", vector_basis="earth")
    temperature.chart.colorbar(temperature, label="°C")
    panel.save("east-asia-main-inset.png")

    panel.apply_template(east_asia(with_inset=False))
    panel.save("east-asia-main.png")
