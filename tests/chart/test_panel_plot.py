import cartopy.crs as ccrs
import pytest
import xarray as xr

from cedarkit.plots import Panel
from cedarkit.plots.config import Cell, ChartSpec, LayoutSpec, Rect, SlotSpec, SubplotSpec
from cedarkit.plots.errors import ClosedError, ContentError
from cedarkit.plots.style import BarbStyle, ContourStyle
from cedarkit.plots.templates import east_asia


@pytest.fixture
def field():
    return xr.DataArray([[0., 1.], [2., 3.]], dims=("y", "x"),
                        coords={"y": [0, 1], "x": [1, 2]})


@pytest.mark.parametrize("bad", [
    {"style": ContourStyle(expected_units="m")},
    {"style": ContourStyle(), "zorder": float("nan")},
    {"style": ContourStyle(), "id": "bad id"},
    {"style": ContourStyle(), "subplots": ["missing"]},
    {"style": BarbStyle()},
])
def test_first_binding_is_atomic_and_retry_keeps_ids(field, bad):
    with Panel() as panel:
        revision = panel.revision
        with pytest.raises(ContentError):
            panel.plot(field, **bad)
        assert panel.revision == revision and not panel.charts and panel.fig is None
        layer = panel.plot(field, style=ContourStyle(fill=True))
        assert list(panel.charts) == ["chart_1"]
        assert list(layer.chart.layers) == ["plot_1"]
        assert layer.method == "contourf" and layer.zorder == 1 and layer.data is field
        assert layer.subplots == "all" and layer.chart is panel.charts["chart_1"] and panel.fig is None
    with pytest.raises(ClosedError):
        panel.plot(field)


def test_append_to_only_chart_and_fail_without_touching_existing_render(field):
    with Panel(columns=2) as panel:
        chart = panel.add_chart(id="forecast")
        line = panel.plot(field, style=ContourStyle(levels=[.5, 1.5]))
        assert line.method == "contour" and line.zorder == 2
        original = panel.render()
        with pytest.raises(ContentError, match="zorder"):
            panel.plot(field, style=ContourStyle(), zorder=float("inf"))
        assert not panel.dirty and panel.fig is original
        wind = panel.plot(field, field, style=BarbStyle(), subplots=["main"])
        assert wind.chart is chart and wind.id == "plot_2" and wind.zorder == 3
        assert wind.subplots == ("main",) and wind.vector_basis == "grid"
        named = panel.plot(field, style=ContourStyle(), id="height", zorder=7.5)
        assert named.id == "height" and named.zorder == 7.5
        panel.add_chart(id="other")
        with pytest.raises(ContentError, match="forecast.*other"):
            panel.plot(field, style=ContourStyle())
        assert list(chart.layers) == ["plot_1", "plot_2", "height"]


@pytest.mark.parametrize("layout", [LayoutSpec(columns=2), LayoutSpec(rows="auto"),
                                    LayoutSpec(expected_charts=2)])
def test_empty_multi_chart_layout_requires_explicit_chart(field, layout):
    with Panel(layout=layout) as panel:
        with pytest.raises(ContentError, match="add_chart"):
            panel.plot(field, style=ContourStyle())
        assert not panel.charts


@pytest.mark.parametrize("layout, expected_id", [
    (LayoutSpec(mode="absolute", placements={"weather": Rect(space="figure", bounds=(0, 0, 1, 1))}), "weather"),
    (LayoutSpec(columns=2, slots={"reserved": SlotSpec(kind="empty", position=Cell(row=0, column=1))}), "chart_1"),
])
def test_single_available_chart_in_custom_layout(field, layout, expected_id):
    with Panel(layout=layout) as panel:
        assert panel.plot(field, style=ContourStyle()).chart.id == expected_id


def test_mixed_targets_and_explicit_map_direction(field):
    with Panel(template=east_asia(with_inset=False), chart_defaults=ChartSpec(
        subplots={"profile": SubplotSpec(kind="xy", position=Rect(space="chart", bounds=(0, 0, .1, .1)))}
    )) as panel:
        with pytest.raises(ContentError, match="subplots"):
            panel.plot(field, style=ContourStyle())
        with pytest.raises(ContentError, match="PlateCarree"):
            panel.plot(field, field, subplots="main", data_crs=ccrs.Mercator(),
                       vector_basis="earth", style=BarbStyle())
        assert not panel.charts
        wind = panel.plot(field, field, subplots="main", data_crs=ccrs.Mercator(),
                          vector_basis="grid", style=BarbStyle())
        assert wind.data_crs == ccrs.Mercator() and wind.vector_basis == "grid"
        xy = panel.plot(field, subplots="profile", style=ContourStyle())
        assert xy.data_crs is None


def test_positional_style_and_legacy_nested_vectors_report_input(field):
    with Panel() as panel:
        with pytest.raises(ContentError, match="style="):
            panel.plot(field, "t2m:cn_summer")
        with pytest.raises(ContentError, match="data"):
            panel.plot([[field, field]], style="wind:cn")
        assert not panel.charts
