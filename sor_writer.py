import struct
import time
from pathlib import Path
from typing import Dict


def _cstr(text: str) -> bytes:
    """Mengubah teks menjadi bytes yang diakhiri karakter null (\\x00)."""
    return text.encode("ascii", errors="ignore") + b"\x00"


def _build_gen_params(wavelength_nm: int, cable_id: str, fiber_id: str) -> bytes:
    """Blok informasi umum (General Parameters)."""
    lang = b"EN"
    cable_type = _cstr("SM")
    wavelength = struct.pack("<H", wavelength_nm)
    location_a = _cstr("OLT")
    location_b = _cstr(fiber_id)
    cable_code = _cstr("ABD")
    build_cond = b"BC"
    user_offset = struct.pack("<i", 0)
    operator = _cstr("OTDR ABD ATP Sync")
    comments = _cstr("Synthetic OTDR generated from KMZ")

    return (
        lang
        + _cstr(cable_id)
        + _cstr(fiber_id)
        + cable_type
        + wavelength
        + location_a
        + location_b
        + cable_code
        + build_cond
        + user_offset
        + operator
        + comments
    )


def _build_sup_params() -> bytes:
    """Blok informasi pembuat (Supplier Parameters)."""
    return (
        _cstr("Dynatrix-Sync")
        + _cstr("ATP-Simulator")
        + _cstr("0001")
        + _cstr("OTDR-V1")
        + _cstr("0001")
        + _cstr("1.0")
        + _cstr("")
    )


def _build_fxd_params(wavelength_nm: int, sample_spacing_m: float, num_points: int) -> bytes:
    """Blok parameter tetap pengukuran (Fixed Parameters)."""
    timestamp = struct.pack("<I", int(time.time()))
    dist_units = b"km"
    actual_wl = struct.pack("<H", wavelength_nm * 10)  # Dalam satuan 0.1 nm
    ao = struct.pack("<i", 0)
    num_pw = struct.pack("<H", 1)
    pulse_width = struct.pack("<H", 100)  # 100 ns

    # Konversi jarak antar titik (meter) ke waktu tempuh cahaya (satuan 100 ps)
    # Kecepatan cahaya di fiber optik (IOR ~1.468) ~2.042e8 m/s
    c_fiber = 299792458.0 / 1.468
    sample_spacing_sec = sample_spacing_m / c_fiber
    data_spacing = struct.pack("<I", max(1, int(sample_spacing_sec * 1e10)))

    num_data_pts = struct.pack("<I", num_points)
    group_index = struct.pack("<I", 146800)  # IOR 1.46800 * 100000
    bc_coeff = struct.pack("<H", 800)        # -80.0 dB
    num_avg = struct.pack("<I", 1000)
    acq_range = struct.pack("<I", int(num_points * sample_spacing_m * 10))
    front_panel_offset = struct.pack("<i", 0)
    noise_floor_level = struct.pack("<H", 35000)
    noise_floor_sf = struct.pack("<h", 1000)
    power_offset = struct.pack("<H", 0)
    loss_thr = struct.pack("<H", 200)        # 0.20 dB
    refl_thr = struct.pack("<H", 40000)      # -40.0 dB
    eot_thr = struct.pack("<H", 3000)        # 3.00 dB
    trace_type = b"ST"
    x1, y1, x2, y2 = struct.pack("<iiii", 0, 0, 0, 0)

    return (
        timestamp
        + dist_units
        + actual_wl
        + ao
        + num_pw
        + pulse_width
        + data_spacing
        + num_data_pts
        + group_index
        + bc_coeff
        + num_avg
        + acq_range
        + front_panel_offset
        + noise_floor_level
        + noise_floor_sf
        + power_offset
        + loss_thr
        + refl_thr
        + eot_thr
        + trace_type
        + x1 + y1 + x2 + y2
    )


def _build_data_pts(trace_db: list) -> bytes:
    """Blok titik data grafik (DataPts) dalam format integer 16-bit."""
    num_pts = len(trace_db)
    header = (
        struct.pack("<I", num_pts)
        + struct.pack("<H", 1)       # 1 trace
        + struct.pack("<I", num_pts)
        + struct.pack("<H", 1000)    # Scaling factor (0.001 dB per unit)
    )

    # Geser nilai dB supaya selalu positif (offset +50 dB) agar muat di unsigned int 16-bit
    pts_bytes = bytearray()
    for val in trace_db:
        shifted = int((val + 50.0) * 1000.0)
        clamped = max(0, min(65535, shifted))
        pts_bytes.extend(struct.pack("<H", clamped))

    return header + bytes(pts_bytes)


def write_sor_file(
    output_path: str,
    trace_data: Dict,
    cable_id: str = "KBL-001",
    fiber_id: str = "FAT-1",
) -> str:
    """
    Menyimpan dictionary hasil otdr_simulator.py menjadi file biner .sor.
    """
    blocks = [
        ("GenParams", _build_gen_params(trace_data["wavelength_nm"], cable_id, fiber_id)),
        ("SupParams", _build_sup_params()),
        (
            "FxdParams",
            _build_fxd_params(
                trace_data["wavelength_nm"],
                trace_data["sample_spacing_m"],
                trace_data["num_points"],
            ),
        ),
        ("DataPts", _build_data_pts(trace_data["trace_db"])),
    ]

    # Hitung ukuran Map block (daftar isi file .sor)
    num_blocks = len(blocks) + 1  # Termasuk blok Map itu sendiri
    map_header = _cstr("Map") + struct.pack("<H", 200)  # Revisi 2.00

    # Placeholder sementara untuk menghitung panjang byte map_block
    map_entries_size = sum(len(_cstr(name)) + 2 + 4 for name, _ in blocks)
    map_total_size = len(map_header) + 4 + 2 + map_entries_size

    map_body = struct.pack("<I", map_total_size) + struct.pack("<H", num_blocks)
    for name, payload in blocks:
        # Format tiap entri: nama blok + revisi (200) + ukuran byte blok
        map_body += _cstr(name) + struct.pack("<H", 200) + struct.pack("<I", len(payload))

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "wb") as f:
        f.write(map_header + map_body)
        for _, payload in blocks:
            f.write(payload)

    return str(out.resolve())


# --- CONTOH UJI COBA LANGSUNG ---
if __name__ == "__main__":
    from otdr_simulator import generate_synthetic_trace

    sim = generate_synthetic_trace(target_distance_m=520.0, wavelength_nm=1550)
    saved_file = write_sor_file("output_sor/test_fat1.sor", sim, cable_id="KBL-ADSS-001", fiber_id="FAT-1")
    print(f"File .sor sintesis berhasil dibuat di: {saved_file}")
