"""Tests for KML bbox parsing — pure function, no network."""
from ingestion.opencity.boundary_downloader import _parse_kml_bbox

SAMPLE_KML = """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <Placemark>
      <Polygon>
        <outerBoundaryIs>
          <LinearRing>
            <coordinates>
              78.30,17.30,0 78.40,17.30,0 78.40,17.45,0 78.30,17.45,0 78.30,17.30,0
            </coordinates>
          </LinearRing>
        </outerBoundaryIs>
      </Polygon>
    </Placemark>
  </Document>
</kml>
"""


def test_parse_kml_bbox_extracts_correct_extent(tmp_path):
    kml_path = tmp_path / "boundary.kml"
    kml_path.write_text(SAMPLE_KML)
    bbox = _parse_kml_bbox(kml_path)
    assert bbox == {"min_lon": 78.30, "max_lon": 78.40, "min_lat": 17.30, "max_lat": 17.45}


def test_parse_kml_bbox_raises_on_no_coordinates(tmp_path):
    kml_path = tmp_path / "empty.kml"
    kml_path.write_text("<kml><Document></Document></kml>")
    import pytest
    with pytest.raises(ValueError):
        _parse_kml_bbox(kml_path)
