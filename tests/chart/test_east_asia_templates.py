"""D09 EastAsia value presets and direct-configuration equivalence."""

import matplotlib

matplotlib.use("Agg")

import cartopy.crs as ccrs
import matplotlib.image as mpimg
import numpy as np
import pytest
import xarray as xr

from cedarkit.plots import Panel
from cedarkit.plots.config import (
    AxisSpec,
    BasemapSpec,
    ChartSpec,
    DecorationSpec,
    GridlineSpec,
    LayoutSpec,
    MapInfo,
    MapFeatureSpec,
    Rect,
    SubplotSpec,
    TextPosition,
    Theme,
    TitleSpec,
)
from cedarkit.plots.domains import (
    EAST_ASIA_DOMAIN,
    SOUTH_CHINA_SEA_DOMAIN,
)
from cedarkit.plots.errors import ConfigError
from cedarkit.plots.map import MapLoader, MapType
from cedarkit.plots.style import ContourStyle
from cedarkit.plots.templates import east_asia, east_asia_chart


class EmptyLoader(MapLoader):
    calls: list[tuple[str, dict]] = []

    def get_feature(self, name: str, **kwargs):
        self.calls.append((name, dict(kwargs)))
        return []


def field() -> xr.DataArray:
    longitude = np.linspace(60, 150, 5)
    latitude = np.linspace(0, 65, 4)
    return xr.DataArray(
        np.add.outer(latitude, longitude),
        dims=("latitude", "longitude"),
        coords={"longitude": longitude, "latitude": latitude},
        attrs={"units": "K", "standard_name": "air_temperature"},
    )


def custom_basemaps() -> tuple[BasemapSpec, BasemapSpec]:
    main = BasemapSpec(
        loader=EmptyLoader,
        map_type=MapType.Portrait,
        features=(MapFeatureSpec(name="main_feature"),),
        map_info=MapInfo(text="main", x=.98, y=.02),
    )
    sub = BasemapSpec(
        loader=EmptyLoader,
        map_type=MapType.SouthChinaSea,
        features=(MapFeatureSpec(name="sub_feature"),),
        map_info=MapInfo(text="sub", x=.97, y=.03),
    )
    return main, sub


def direct_chart_spec(main: BasemapSpec, sub: BasemapSpec) -> ChartSpec:
    main_ticks = tuple(range(70, 141, 10))
    main_latitudes = tuple(range(15, 56, 5))
    return ChartSpec(
        subplots={
            "main": SubplotSpec(
                kind="map",
                domain=EAST_ASIA_DOMAIN,
                map_crs=ccrs.PlateCarree(),
                position=Rect(space="chart", bounds=(.025, .025, .91, .95)),
                aspect=1.25,
                axis=AxisSpec(
                    xticks=main_ticks,
                    yticks=main_latitudes,
                    xformatter="longitude",
                    yformatter="latitude",
                    gridlines=GridlineSpec(
                        xlocators=main_ticks,
                        ylocators=main_latitudes,
                        color="#4f5964",
                        linewidth=.35,
                        alpha=.5,
                    ),
                ),
                basemap=main,
            ),
            "south_china_sea": SubplotSpec(
                kind="map",
                domain=SOUTH_CHINA_SEA_DOMAIN,
                map_crs=ccrs.PlateCarree(),
                position=Rect(
                    space="subplot",
                    subplot="main",
                    bounds=(0.0, 0.0, .135, .235),
                ),
                aspect="equal",
                anchor="SW",
                axis=AxisSpec(
                    xticks=(),
                    yticks=(),
                    gridlines=GridlineSpec(
                        xlocators=(110, 120),
                        ylocators=(10, 20),
                        linewidth=.2,
                    ),
                ),
                basemap=sub,
            ),
        },
        decorations=DecorationSpec(
            titles={
                name: TitleSpec(
                    position=TextPosition(space="subplot", subplot="main", xy=xy, ha=ha, va=va),
                    fontsize=size,
                )
                for name, xy, ha, va, size in (
                    ("heading", (0, 1.018), "left", "bottom", 13),
                    ("model", (1, 1.018), "right", "bottom", 11),
                    ("init", (0, -.065), "left", "top", 9),
                    ("lead", (.5, -.065), "center", "top", 9),
                    ("valid", (1, -.065), "right", "top", 9),
                )
            },
        ),
    )


def add_layer(panel: Panel, *, layer_id: str = "temperature"):
    chart = panel.add_chart(id="weather")
    layer = chart.contourf(
        field(),
        id=layer_id,
        style=ContourStyle(levels=(120, 130, 140, 150, 160), colors="viridis"),
        subplots="all",
        data_crs=ccrs.PlateCarree(),
    )
    return chart, layer


def test_panel_plot_matches_chart_in_both_saved_layouts(tmp_path):
    raw = field()
    t = (raw / 5 - 8).assign_attrs(units="degC", temperature_kind="absolute")
    t.latitude.attrs["units"] = "degrees_north"
    t.longitude.attrs["units"] = "degrees_east"
    u = xr.full_like(t, 4.).assign_attrs(units="m/s", standard_name="eastward_wind")
    v = xr.zeros_like(u).assign_attrs(standard_name="northward_wind")
    u.attrs.pop("temperature_kind")
    v.attrs.pop("temperature_kind")
    main, inset = custom_basemaps()
    template = east_asia(main_basemap=main, sub_basemap=inset)
    with Panel(template=template) as panel, Panel(template=template) as reference:
        temp = panel.plot(t, style="t2m:cn_summer")
        wind = panel.plot(u, v, style="wind:cn_mps", subplots="main")
        chart = temp.chart
        assert wind.chart is chart and len(panel.charts) == 1 and len(chart.layers) == 2
        assert panel.fig is None
        ref = reference.add_chart()
        temp_ref = ref.contourf(t, style="cemc.t2m:cn_summer", data_crs=ccrs.PlateCarree(), subplots="all")
        wind_ref = ref.barbs(u, v, style="cemc.wind:cn_mps", data_crs=ccrs.PlateCarree(), vector_basis="earth")
        for targets in (("main", "south_china_sea"), ("main",)):
            if len(targets) == 1:
                no_inset = east_asia(with_inset=False, main_basemap=main)
                panel.apply_template(no_inset)
                reference.apply_template(no_inset)
            png = tmp_path / f"panel-{len(targets)}.png"
            ref_png = tmp_path / f"chart-{len(targets)}.png"
            panel.save(png)
            reference.save(ref_png)
            np.testing.assert_array_equal(mpimg.imread(png), mpimg.imread(ref_png))
            assert panel.charts[chart.id] is chart
            assert chart.layers[temp.id] is temp and chart.layers[wind.id] is wind
            assert temp.data is t and wind.data[0] is u and wind.data[1] is v
            assert tuple(temp.results) == targets and tuple(wind.results) == ("main",)
            assert (temp.zorder, wind.zorder) == (temp_ref.zorder, wind_ref.zorder) == (1, 3)
            for target in targets:
                np.testing.assert_array_equal(temp.results[target].mappable.levels, temp_ref.results[target].mappable.levels)
            artist = wind.results["main"].artists[0]
            ref_artist = wind_ref.results["main"].artists[0]
            np.testing.assert_array_equal(artist.u, ref_artist.u)
            np.testing.assert_array_equal(artist.v, ref_artist.v)
            assert artist.barb_increments == ref_artist.barb_increments
            if "south_china_sea" in targets:
                fixed = panel.plot(t, style="t2m:cn_summer", subplots="south_china_sea")
                with pytest.raises(ConfigError, match="south_china_sea"):
                    panel.apply_template(east_asia(with_inset=False, main_basemap=main))
                fixed.remove()


def test_east_asia_factory_preserves_shared_regions_features_and_map_info():
    preset = east_asia_chart()
    assert tuple(preset.subplots) == ("main", "south_china_sea")
    assert preset.subplots["main"].domain == EAST_ASIA_DOMAIN
    assert preset.subplots["south_china_sea"].domain == SOUTH_CHINA_SEA_DOMAIN

    main = preset.subplots["main"].basemap
    sub = preset.subplots["south_china_sea"].basemap
    assert main.map_type is MapType.Portrait
    assert sub.map_type is MapType.SouthChinaSea
    assert tuple(item.name for item in main.features) == (
        "coastline", "lakes", "china_coastline", "china_borders",
        "china_provinces", "china_rivers", "china_nine_lines",
    )
    assert tuple(item.name for item in sub.features) == (
        "coastline", "china_coastline", "china_borders",
        "china_provinces", "china_rivers", "china_nine_lines",
    )
    assert main.map_info.text == "Scale 1:20000000 No:GS (2019) 1786"
    assert sub.map_info.text == "Scale 1:40000000"
    assert east_asia(with_inset=False).layout.expected_charts == 1
    assert tuple(east_asia(with_inset=False).chart_defaults.subplots) == ("main",)


def test_direct_and_panel_preset_entries_have_equal_effective_map_configuration():
    EmptyLoader.calls.clear()
    main, sub = custom_basemaps()
    preset_panel = Panel(
        template=east_asia(
            main_basemap=main,
            sub_basemap=sub,
        )
    )
    direct_panel = Panel(
        layout=LayoutSpec(rows=1, columns=1, figsize=(8, 6.1), dpi=160,
                          margins=(.055, .115, .125, .09), expected_charts=1),
        theme=Theme(title_fontsize=14, tick_fontsize=9),
        chart_defaults=direct_chart_spec(main, sub),
        decorations=DecorationSpec(),
    )
    preset_chart, preset_layer = add_layer(preset_panel)
    direct_chart, direct_layer = add_layer(direct_panel)

    preset_figure = preset_panel.render()
    direct_figure = direct_panel.render()
    assert preset_panel.effective_config.layout == direct_panel.effective_config.layout
    assert preset_panel.effective_config.charts["weather"] == direct_panel.effective_config.charts["weather"]
    assert len(preset_figure.axes) == len(direct_figure.axes) == 2
    assert set(preset_layer.results) == set(direct_layer.results) == {"main", "south_china_sea"}
    assert {text.get_text() for text in preset_chart.main.ax.texts} == {"main"}
    assert {text.get_text() for text in direct_chart.main.ax.texts} == {"main"}
    assert EmptyLoader.calls == [("main_feature", {}), ("sub_feature", {})] * 2
    preset_panel.close()
    direct_panel.close()


def test_inset_switch_keeps_layer_identity_and_rejects_fixed_target():
    main, sub = custom_basemaps()
    panel = Panel(template=east_asia(main_basemap=main, sub_basemap=sub))
    chart, layer = add_layer(panel)
    panel.render()
    assert len(layer.results) == 2
    data_ref = layer.data
    fixed = chart.contour(
        field(),
        id="fixed_inset",
        style=ContourStyle(levels=(120, 130, 140), colors=("black",)),
        subplots=("south_china_sea",),
        data_crs=ccrs.PlateCarree(),
    )
    old_figure = panel.render()
    old_revision = panel.revision
    with pytest.raises(ConfigError) as caught:
        panel.apply_template(east_asia(with_inset=False, main_basemap=main, sub_basemap=sub))
    assert caught.value.code == "missing_target"
    assert panel.fig is old_figure
    assert panel.revision == old_revision
    assert layer.data is data_ref
    assert fixed.chart is chart

    fixed.remove()
    panel.apply_template(east_asia(with_inset=False, main_basemap=main, sub_basemap=sub))
    panel.render()
    assert len(layer.results) == 1
    assert panel.charts["weather"] is chart
    panel.close()


def test_one_chart_preset_is_reusable_across_multiple_charts():
    main, sub = custom_basemaps()
    region = east_asia_chart(main_basemap=main, sub_basemap=sub)
    panel = Panel(layout=LayoutSpec(rows=1, columns=2), chart_defaults=region)
    first = panel.add_chart(id="first")
    second = panel.add_chart(id="second")
    assert tuple(panel.effective_config.charts[first.id].subplots) == (
        "main", "south_china_sea",
    )
    assert tuple(panel.effective_config.charts[second.id].subplots) == (
        "main", "south_china_sea",
    )
    assert len(panel.charts) == 2
    panel.close()


def test_basemap_info_overrides_factory_info_and_explicit_none_disables_it():
    custom = BasemapSpec(loader=EmptyLoader, map_info=MapInfo(text="from basemap", x=.9, y=.1))
    preset = east_asia_chart(
        main_basemap=custom,
        main_map_info=MapInfo(text="from argument", x=.8, y=.2),
    )
    assert preset.subplots["main"].basemap.map_info.text == "from basemap"

    disabled = BasemapSpec(loader=EmptyLoader, map_info=None)
    preset = east_asia_chart(main_basemap=disabled)
    assert preset.subplots["main"].basemap.map_info is None
