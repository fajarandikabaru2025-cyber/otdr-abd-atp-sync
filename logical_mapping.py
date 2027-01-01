import json

# Standar 12 Warna Dasar TIA/EIA-598
TIA_COLORS = [
    "Biru",
    "Oranye",
    "Hijau",
    "Cokelat",
    "Abu-abu",
    "Putih",
    "Merah",
    "Hitam",
    "Kuning",
    "Ungu",
    "Merah Jambu",
    "Aqua",
]


def get_tube_and_color(core_number: int, cores_per_tube: int):
    """
    Menghitung nomor tube, posisi core dalam tube, dan warna/tracer
    berdasarkan profil kapasitas tube (6, 12, atau 24 core).
    """
    if cores_per_tube not in (6, 12, 24):
        raise ValueError("Kapasitas tube hanya mendukung 6, 12, atau 24 core.")

    tube_number = ((core_number - 1) // cores_per_tube) + 1
    core_in_tube = ((core_number - 1) % cores_per_tube) + 1

    # Warna selalu reset kembali ke Biru setiap 12 core
    color_index = (core_in_tube - 1) % 12
    color_name = TIA_COLORS[color_index]

    # Khusus 24 core: core 13-24 diberi penanda tracer thread / ring mark
    if cores_per_tube == 24 and core_in_tube > 12:
        color_label = f"{color_name} (Tracer/Ring)"
    else:
        color_label = color_name

    return tube_number, core_in_tube, color_label


def generate_logical_mapping(
    cable_id: str,
    cable_type: str,
    cores_per_tube: int,
    fat_list: list,
):
    """
    Membuat logical mapping terkunci dari daftar FAT dan jarak desainnya.
    - ADSS: Core 1 = FAT jarak terpendek
    - Figure Eight: Core 1 = FAT jarak terpanjang
    """
    cable_type_normalized = cable_type.strip().upper()
    if cable_type_normalized not in ("ADSS", "FIGURE EIGHT"):
        raise ValueError("cable_type harus 'ADSS' atau 'Figure Eight'.")

    if cable_type_normalized == "ADSS":
        sorted_fats = sorted(fat_list, key=lambda x: x["distance_m"])
    else:
        sorted_fats = sorted(fat_list, key=lambda x: x["distance_m"], reverse=True)

    mapping = []
    for idx, fat in enumerate(sorted_fats, start=1):
        tube_no, core_in_tube, color_label = get_tube_and_color(idx, cores_per_tube)

        mapping.append({
            "cable_id": cable_id,
            "cable_type": cable_type_normalized,
            "core_number": idx,
            "tube_number": tube_no,
            "core_in_tube": core_in_tube,
            "color": color_label,
            "target_fat": fat["fat_name"],
            "design_distance_m": fat["distance_m"],
            "design_loss_db": fat.get("design_loss_db", 17.2),
        })

    return mapping


if __name__ == "__main__":
    daftar_fat = [
        {"fat_name": "FAT 1", "distance_m": 250, "design_loss_db": 17.2},
        {"fat_name": "FAT 2", "distance_m": 520, "design_loss_db": 17.5},
        {"fat_name": "FAT 3", "distance_m": 810, "design_loss_db": 17.8},
    ]
    hasil = generate_logical_mapping("KBL-ADSS-001", "ADSS", 12, daftar_fat)
    print(json.dumps(hasil, indent=2))
