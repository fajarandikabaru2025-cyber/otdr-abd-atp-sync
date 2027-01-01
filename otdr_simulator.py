import random
from typing import Dict, List


def generate_synthetic_trace(
    target_distance_m: float,
    wavelength_nm: int = 1310,
    design_loss_db: float = 17.2,
    macro_bend_events: List[Dict] = None,
    sample_spacing_m: float = 5.0,
    seed: int = 42,
) -> Dict:
    """
    Membuat data kurva (trace) dan daftar event OTDR sintesis.

    Analogi awam:
    - Sumbu X = Jarak (meter)
    - Sumbu Y = Kekuatan sinyal (dB), makin jauh makin turun.
    """
    rng = random.Random(seed)

    # Standar redaman normal fiber optik per km
    # 1310 nm biasanya ~0.35 dB/km, sedangkan 1550 nm ~0.22 dB/km
    attenuation_per_km = 0.35 if wavelength_nm == 1310 else 0.22

    # Tambahkan sedikit ekor di belakang FAT agar grafik terlihat natural
    total_distance_m = target_distance_m + 300.0
    num_points = int(total_distance_m / sample_spacing_m) + 1

    # Daftar event (titik penting di grafik)
    events = []

    # 1. Event Belokan Kabel (Macro-bend) jika ada
    if macro_bend_events:
        for bend in macro_bend_events:
            # Macro-bend punya ciri: loss lebih besar di 1550 nm dibanding 1310 nm
            base_loss = bend.get("loss_db_1310", 0.3)
            actual_loss = base_loss if wavelength_nm == 1310 else round(base_loss * 2.5, 2)
            events.append({
                "type": "MACRO_BEND",
                "distance_m": bend["distance_m"],
                "loss_db": actual_loss,
                "reflectance_db": 0.0,  # Tanpa pantulan balik (non-reflective)
            })

    # 2. Event Utama: Percabangan / Ujung FAT (Reflective + Loss Splitter)
    events.append({
        "type": "FAT_END",
        "distance_m": target_distance_m,
        "loss_db": design_loss_db,
        "reflectance_db": -14.0,  # Pantulan konektor / ujung serat (Fresnel)
    })

    # Urutkan event dari jarak terdekat ke terjauh
    events.sort(key=lambda e: e["distance_m"])

    # Bangun titik-titik grafik (array daya dalam dB)
    trace_points_db = []
    start_power_db = 0.0
    cumulative_loss = 0.0
    noise_floor_db = -35.0  # Lantai noise di ujung setelah kabel berakhir

    for i in range(num_points):
        dist_m = i * sample_spacing_m

        # Hitung kehilangan sinyal normal karena panjang kabel
        fiber_loss = (dist_m / 1000.0) * attenuation_per_km

        # Cek apakah melewati titik macro-bend
        bend_loss = 0.0
        for ev in events:
            if ev["type"] == "MACRO_BEND" and dist_m >= ev["distance_m"]:
                bend_loss += ev["loss_db"]

        # Tambah sedikit getaran noise kecil agar grafik tidak terlalu kaku seperti penggaris
        ripple = rng.uniform(-0.04, 0.04)

        if dist_m < target_distance_m:
            # Sinyal masih di dalam kabel utama menuju FAT
            power = start_power_db - fiber_loss - bend_loss + ripple
        elif abs(dist_m - target_distance_m) <= sample_spacing_m:
            # Tepat di titik FAT: muncul lonjakan pantulan (spike) ke atas sesaat
            power = start_power_db - fiber_loss - bend_loss + 3.0
        else:
            # Setelah melewati ujung FAT: sinyal jatuh tajam ke noise floor
            power = noise_floor_db + rng.uniform(-1.5, 1.5)

        trace_points_db.append(round(power, 3))

    return {
        "wavelength_nm": wavelength_nm,
        "sample_spacing_m": sample_spacing_m,
        "target_distance_m": target_distance_m,
        "num_points": len(trace_points_db),
        "events": events,
        "trace_db": trace_points_db,
    }


# --- CONTOH UJI COBA ---
if __name__ == "__main__":
    hasil = generate_synthetic_trace(
        target_distance_m=520.0,
        wavelength_nm=1550,
        design_loss_db=17.5,
        macro_bend_events=[{"distance_m": 200.0, "loss_db_1310": 0.4}],
    )
    print(f"Panjang gelombang : {hasil['wavelength_nm']} nm")
    print(f"Total titik grafik: {hasil['num_points']} titik")
    print(f"Daftar event      : {hasil['events']}")
