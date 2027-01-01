import math
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Tuple


def haversine_distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Menghitung jarak antara dua titik koordinat (latitude, longitude)
    dalam satuan meter menggunakan rumus Haversine.
    """
    r_earth = 6371000.0  # Radius bumi rata-rata dalam meter

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))

    return r_earth * c


def _parse_coordinates(coord_text: str) -> List[Tuple[float, float]]:
    """
    Mengubah string koordinat KML ('lon,lat,alt lon,lat,alt ...')
    menjadi list tuple [(lat, lon), ...].
    """
    coords = []
    if not coord_text:
        return coords

    for token in coord_text.strip().split():
        parts = token.split(",")
        if len(parts) >= 2:
            lon = float(parts[0])
            lat = float(parts[1])
            coords.append((lat, lon))
    return coords


def _calculate_polyline_length_m(coords: List[Tuple[float, float]]) -> float:
    """Menghitung total panjang jalur kabel dari sekumpulan titik koordinat."""
    total_m = 0.0
    for i in range(len(coords) - 1):
        lat1, lon1 = coords[i]
        lat2, lon2 = coords[i + 1]
        total_m += haversine_distance_m(lat1, lon1, lat2, lon2)
    return round(total_m, 2)


def _strip_ns(tag: str) -> str:
    """Menghapus namespace XML dari tag KML agar mudah dibaca."""
    return tag.split("}", 1)[-1] if "}" in tag else tag


def parse_kmz(kmz_path: str) -> Dict:
    """
    Membaca file .kmz (ABD/ATP), mengekstrak:
    - Daftar segmen jalur kabel (LineString) beserta panjangnya dalam meter
    - Daftar titik lokasi/FAT/Splitter (Point) beserta koordinatnya
    """
    path = Path(kmz_path)
    if not path.exists():
        raise FileNotFoundError(f"File KMZ tidak ditemukan: {kmz_path}")

    with zipfile.ZipFile(path, "r") as zf:
        kml_files = [name for name in zf.namelist() if name.lower().endswith(".kml")]
        if not kml_files:
            raise ValueError("Tidak ditemukan file .kml di dalam arsip .kmz tersebut.")
        kml_data = zf.read(kml_files[0])

    root = ET.fromstring(kml_data)
    cables = []
    points = []

    for elem in root.iter():
        if _strip_ns(elem.tag) != "Placemark":
            continue

        name = "Unnamed"
        description = ""
        line_coords = []
        point_coords = []

        for child in elem.iter():
            tag = _strip_ns(child.tag)
            if tag == "name" and child.text and name == "Unnamed":
                name = child.text.strip()
            elif tag == "description" and child.text:
                description = child.text.strip()
            elif tag == "LineString":
                for sub in child.iter():
                    if _strip_ns(sub.tag) == "coordinates" and sub.text:
                        line_coords = _parse_coordinates(sub.text)
            elif tag == "Point":
                for sub in child.iter():
                    if _strip_ns(sub.tag) == "coordinates" and sub.text:
                        point_coords = _parse_coordinates(sub.text)

        if line_coords:
            cables.append({
                "cable_name": name,
                "description": description,
                "length_m": _calculate_polyline_length_m(line_coords),
                "coordinates": line_coords,
            })

        if point_coords:
            lat, lon = point_coords[0]
            points.append({
                "point_name": name,
                "description": description,
                "lat": lat,
                "lon": lon,
            })

    return {
        "source_file": path.name,
        "cables": cables,
        "points": points,
    }


def extract_fat_distances(
    parsed_kmz: Dict,
    origin_point: Tuple[float, float] = None,
    fat_keyword: str = "FAT",
    default_loss_db: float = 17.2,
) -> List[Dict]:
    """
    Memfilter titik FAT dari hasil parse KMZ dan menghitung jarak lurus
    dari titik awal (OLT/ODC/origin_point) agar siap masuk ke logical_mapping.py.
    """
    points = parsed_kmz.get("points", [])
    if not points:
        return []

    # Jika titik awal tidak ditentukan, gunakan titik pertama sebagai acuan
    if origin_point is None:
        origin_point = (points[0]["lat"], points[0]["lon"])

    fat_list = []
    for pt in points:
        if fat_keyword.upper() in pt["point_name"].upper():
            dist_m = haversine_distance_m(
                origin_point[0], origin_point[1], pt["lat"], pt["lon"]
            )
            fat_list.append({
                "fat_name": pt["point_name"],
                "distance_m": round(dist_m, 2),
                "design_loss_db": default_loss_db,
                "lat": pt["lat"],
                "lon": pt["lon"],
            })

    return fat_list


# --- CONTOH PENGGUNAAN ---
if __name__ == "__main__":
    import json

    # Ganti dengan path file KMZ aktual saat sudah diunggah
    sample_kmz = "contoh_abd.kmz"
    try:
        hasil = parse_kmz(sample_kmz)
        print("Jumlah kabel terbaca:", len(hasil["cables"]))
        print("Jumlah titik terbaca:", len(hasil["points"]))

        daftar_fat = extract_fat_distances(hasil)
        print(json.dumps(daftar_fat, indent=2))
    except FileNotFoundError as err:
        print(f"[INFO] {err}")
        print("Siapkan file .kmz untuk menguji ATP_parser.py secara langsung.")
