import cartopy.crs as ccrs
import numpy as np
import pytest
import xarray as xr

from cedarkit.plots.chart._binding import plot_crs, plot_method, plot_vector_basis
from cedarkit.plots.errors import ContentError
from cedarkit.plots.style import BarbStyle, ContourStyle


@pytest.fixture
def field():
    return xr.DataArray(
        np.ones((2, 3)), dims=("latitude", "longitude"),
        coords={"latitude": ("latitude", [30., 40.], {"units": "degrees_north"}),
                "longitude": ("longitude", [90., 100., 110.], {"units": "degrees_east"})},
        name="t2m", attrs={"units": "degC", "temperature_kind": "absolute",
                           "cedarkit_parameter_id": "cedarkit.t2m"},
    )


@pytest.mark.parametrize("style", [None, "auto", "t2m:cn_summer"])
def test_temperature_style_and_crs_use_only_metadata(field, style, monkeypatch):
    def deny_values(self):
        pytest.fail("binding materialized the field")

    monkeypatch.setattr(xr.DataArray, "values", property(deny_values))
    method, resolved = plot_method(field, None, style)
    assert method == "contourf" and resolved.expected_units == "degC"
    assert plot_crs([field], "map", "auto") == ccrs.PlateCarree()
    assert plot_vector_basis(field, None, "map", "auto") is None


def test_style_type_arity_and_prepared_units(field):
    style = ContourStyle(fill=False)
    assert plot_method(field, None, style) == ("contour", style)
    for v, style in [(None, BarbStyle()), (field, ContourStyle())]:
        with pytest.raises(ContentError, match="ContourStyle.*BarbStyle"):
            plot_method(field, v, style)
    for attrs, key in [({"units": "K"}, "units"), ({"temperature_kind": "difference"}, "temperature_kind")]:
        with pytest.raises(ValueError, match=key):
            plot_method(field.assign_attrs(attrs), None, "t2m:cn_summer")
    field.attrs = {}
    with pytest.raises(ValueError, match="no style matched"):
        plot_method(field, None, "auto")
    u = field.assign_attrs(cedarkit_parameter_id="cedarkit.u10m", units="m/s")
    assert plot_method(u, u, None)[0] == "barbs"
    with pytest.raises(ContentError, match="matching grid"):
        plot_method(u, u.isel(latitude=[1, 0]), None)


def test_crs_uses_both_dimension_coordinates(field):
    yx = field.rename(latitude="y", longitude="x")
    yx.y.attrs["standard_name"] = "latitude"
    yx.x.attrs["standard_name"] = "longitude"
    assert plot_crs([yx], "map", "auto") == ccrs.PlateCarree()
    for second in (field.transpose(), field.assign_coords(latitude=[30., 40.]),
                   field.assign_coords(latitude=field.latitude.assign_attrs(standard_name="grid_latitude"))):
        with pytest.raises(ContentError, match="data_crs"):
            plot_crs([field, second], "map", "auto")
    projected = ccrs.LambertConformal()
    assert plot_crs([yx], "map", projected) is projected
    assert plot_crs([yx], "xy", None) is None
    assert plot_crs([yx], "xy", "auto") is None
    for kind, crs in [("map", None), ("xy", projected), ("map", "WGS84")]:
        with pytest.raises(ContentError, match="data_crs"):
            plot_crs([yx], kind, crs)


@pytest.mark.parametrize(("u_attrs", "v_attrs", "expected"), [
    ({"standard_name": "eastward_wind"}, {"standard_name": "northward_wind"}, "earth"),
    ({"standard_name": "x_wind"}, {"standard_name": "grid_northward_wind"}, "grid"),
    ({"GRIB_uvRelativeToGrid": 0}, {"GRIB_uvRelativeToGrid": 0}, "earth"),
    ({"GRIB_uvRelativeToGrid": 1}, {"standard_name": "unknown", "GRIB_uvRelativeToGrid": 1}, "grid"),
    ({}, {}, None),
    ({"standard_name": "eastward_wind"}, {}, None),
    ({"standard_name": "northward_wind"}, {"standard_name": "eastward_wind"}, None),
    ({"standard_name": "eastward_wind"}, {"standard_name": "y_wind"}, None),
    ({"standard_name": "x_wind", "GRIB_uvRelativeToGrid": 0}, {"standard_name": "y_wind"}, None),
    ({"GRIB_uvRelativeToGrid": 1}, {"GRIB_uvRelativeToGrid": 0}, None),
])
def test_vector_direction_markers(field, u_attrs, v_attrs, expected):
    u = field.rename("u10m").assign_attrs(u_attrs)
    v = field.rename("v10m").assign_attrs(v_attrs)
    if expected is None:
        with pytest.raises(ContentError, match="vector_basis.*u10m.*v10m"):
            plot_vector_basis(u, v, "map", "auto")
    else:
        assert plot_vector_basis(u, v, "map", "auto") == expected
    assert plot_vector_basis(u, v, "map", "earth") == "earth"
    assert plot_vector_basis(u, v, "xy", "auto") == "grid"
