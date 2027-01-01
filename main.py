import json
from pathlib import Path

from ATP_parser import extract_fat_distances, parse_kmz
from logical_mapping import generate_logical_mapping
from otdr_simulator import generate_synthetic_trace
from sor_writer import write_sor_file


def run_atp_sync(
    kmz_path: str,
    cable_id: str = "KBL-001",
    cable_type: str = "ADSS",
    cores_per_tube: int = 12,
    wavelength_nm: int = 1550,
    output_dir: str = "output_sor",
):
    """
    Menjalankan alur lengkap OTDR ABD Acceptance Test Sync.:
    1. Membaca file KMZ
    2. Membuat Logical Mapping (TIA/EIA-598, kapasitas tube, ADSS/Figure Eight)
    3. Membuat trace & event OTDR sintesis untuk tiap FAT/core
    4. Menyimpan file .sor dan laporan logical_mapping.json
    """
    print(f"[1/4] Membaca file KMZ: {kmz_path}")
    parsed = parse_kmz(kmz_path)
    fat_list = extract_fat_distances(parsed)

    if not fat_list:
        print("[PERINGATAN] Tidak ditemukan titik bernama 'FAT' di dalam KMZ.")
        return

    print(f"[2/4] Membuat Logical Mapping ({cable_type}, {cores_per_tube} core/tube)...")
    mapping = generate_logical_mapping(
        cable_id=cable_id,
        cable_type=cable_type,
        cores_per_tube=cores_per_tube,
        fat_list=fat_list,
    )

    out_folder = Path(output_dir)
    out_folder.mkdir(parents=True, exist_ok=True)

    # Simpan ringkasan logical mapping ke file JSON
    mapping_file = out_folder / f"{cable_id}_logical_mapping.json"
    with open(mapping_file, "w", encoding="utf-8") as f:
        json.dump(mapping, f, indent=2)

    print(f"[3/4] Menghasilkan {len(mapping)} file .sor sintesis...")
    for item in mapping:
        trace_data = generate_synthetic_trace(
            target_distance_m=max(50.0, item["design_distance_m"]),
            wavelength_nm=wavelength_nm,
            design_loss_db=item["design_loss_db"],
            seed=item["core_number"],
        )

        # Bersihkan nama file agar aman di Windows/Linux
        safe_color = item["color"].replace(" ", "_").replace("/", "-")
        safe_fat = item["target_fat"].replace(" ", "_")
        sor_filename = f"{cable_id}_T{item['tube_number']}_C{item['core_number']:02d}_{safe_color}_{safe_fat}.sor"
        sor_path = out_folder / sor_filename

        write_sor_file(
            output_path=str(sor_path),
            trace_data=trace_data,
            cable_id=cable_id,
            fiber_id=item["target_fat"],
        )
        print(f"   -> Tersimpan: {sor_path.name}")

    print(f"[4/4] Selesai! Semua file tersimpan di folder: {out_folder.resolve()}")


if __name__ == "__main__":
    # Ganti pengaturan di bawah ini sesuai file KMZ yang ingin diproses
    run_atp_sync(
        kmz_path="contoh_abd.kmz",
        cable_id="KBL-ADSS-001",
        cable_type="ADSS",          # Pilih: "ADSS" atau "Figure Eight"
        cores_per_tube=12,          # Pilih: 6, 12, atau 24
        wavelength_nm=1550,         # Pilih: 1310 atau 1550
        output_dir="output_sor",
    )
