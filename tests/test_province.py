import runpy
from pathlib import Path

differences = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts/confronto_province.py")
)["differences"]
ISTAT = {
    "AO": "Valle d'Aosta/Vallée d'Aoste",
    "TN": "Trentino-Alto Adige/Südtirol",
    "SU": "Sardegna",
}


def test_same_map_has_no_differences():
    seed = {"AO": "Valle d'Aosta", "TN": "Provincia autonoma di Trento", "SU": "Sardegna"}
    assert differences(seed, ISTAT) == []


def test_missing_extra_and_wrong_region_are_reported():
    seed = {"AO": "Piemonte", "TN": "Provincia autonoma di Trento", "XX": "Lazio"}
    assert [d.split(":")[0] for d in differences(seed, ISTAT)] == [
        "missing in seed",
        "not in ISTAT",
        "region differs",
    ]
