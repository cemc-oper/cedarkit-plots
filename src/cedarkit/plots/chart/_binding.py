"""Resolve a single-chart binding from the style registry and field metadata."""

from collections.abc import Sequence
from numbers import Integral

import cartopy.crs as ccrs
import xarray as xr

from cedarkit.plots.errors import ContentError
from cedarkit.plots.style import BarbStyle, ContourStyle, Style, resolve_style


def plot_method(data: xr.DataArray, v: xr.DataArray | None, style: Style | str | None) -> tuple[str, Style]:
    fields = (data,) if v is None else (data, v)
    for name, field in zip(("data", "v"), fields):
        if not isinstance(field, xr.DataArray) or field.ndim != 2:
            hint = " Pass the style with the style= keyword." if name == "v" and isinstance(field, (str, Style)) else ""
            raise ContentError(f"{name} must be a two-dimensional DataArray.{hint}", code="invalid_data")
    if v is not None:
        same_grid = data.shape == v.shape and all(
            data.get_index(u_dim).equals(v.get_index(v_dim)) for u_dim, v_dim in zip(data.dims, v.dims)
        )
        if not same_grid:
            raise ContentError("U and V must have matching grid shapes and coordinates", code="invalid_data")

    resolved = resolve_style(style, data)
    if isinstance(resolved, ContourStyle) and v is None:
        return ("contourf" if resolved.fill else "contour"), resolved
    if isinstance(resolved, BarbStyle) and v is not None:
        return "barbs", resolved
    raise ContentError("use a ContourStyle for one field or a BarbStyle for U and V", code="invalid_style")


_GEO_AXES = (
    ("latitude", "lat", {"degrees_north", "degree_north", "degrees_N", "degree_N", "degreesN", "degreeN"}),
    ("longitude", "lon", {"degrees_east", "degree_east", "degrees_E", "degree_E", "degreesE", "degreeE"}),
)


def _has_geographic_axes(field: xr.DataArray) -> bool:
    for dim, (standard, short, units) in zip(field.dims, _GEO_AXES):
        if dim not in field.coords:
            return False
        coord = field.coords[dim]
        name = coord.attrs.get("standard_name", dim)
        if coord.dims != (dim,) or name not in (standard, short) or coord.attrs.get("units") not in units:
            return False
    return True


def plot_crs(fields: Sequence[xr.DataArray], kind: str, data_crs: ccrs.CRS | str | None) -> ccrs.CRS | None:
    if isinstance(data_crs, str) and data_crs == "auto":
        if kind == "xy":
            return None
        for field in fields:
            if not _has_geographic_axes(field):
                raise ContentError(
                    f"cannot infer data_crs from {field.name!r} dimensions {field.dims!r}; "
                    "supply data_crs for a grid with one-dimensional spatial axes",
                    code="invalid_crs",
                )
        return ccrs.PlateCarree()
    if kind == "xy" and data_crs is None:
        return None
    if kind == "map" and isinstance(data_crs, ccrs.CRS):
        for field in fields:
            if any(dim not in field.coords or field[dim].dims != (dim,) for dim in field.dims):
                raise ContentError("map data_crs requires one-dimensional spatial coordinate axes", code="invalid_crs")
        return data_crs
    raise ContentError(f"data_crs must be a Cartopy CRS for map targets or None for XY, got {kind!r} target",
                       code="invalid_crs")


_WIND_NAMES = {
    "eastward_wind": ("u", "earth"), "northward_wind": ("v", "earth"),
    "x_wind": ("u", "grid"), "y_wind": ("v", "grid"),
    "grid_eastward_wind": ("u", "grid"), "grid_northward_wind": ("v", "grid"),
}


def _component_basis(field: xr.DataArray, component: str) -> str | None:
    marker = _WIND_NAMES.get(field.attrs.get("standard_name"))
    flag = field.attrs.get("GRIB_uvRelativeToGrid")
    if flag is None:
        return marker[1] if marker and marker[0] == component else None
    if isinstance(flag, bool) or not isinstance(flag, Integral) or flag not in (0, 1):
        return None
    basis = "grid" if flag else "earth"
    return basis if marker in (None, (component, basis)) else None


def plot_vector_basis(data: xr.DataArray, v: xr.DataArray | None, kind: str, vector_basis: str) -> str | None:
    if v is None:
        if vector_basis != "auto":
            raise ContentError("vector_basis only applies to U and V", code="invalid_vector_basis")
        return None
    if vector_basis == "auto":
        if kind == "xy":
            return "grid"
        u_basis = _component_basis(data, "u")
        if u_basis and u_basis == _component_basis(v, "v"):
            return u_basis
        raise ContentError(
            f"cannot infer vector_basis for U {data.name!r} and V {v.name!r}; "
            "check both direction markers or supply vector_basis='earth' or 'grid'",
            code="invalid_vector_basis",
        )
    if vector_basis == "grid" or (vector_basis == "earth" and kind == "map"):
        return vector_basis
    raise ContentError("vector_basis must be 'auto', 'grid', or 'earth' (map only)", code="invalid_vector_basis")
