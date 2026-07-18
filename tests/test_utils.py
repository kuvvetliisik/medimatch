from app.utils import normalize_atc, normalize_text, stable_id


def test_normalize_text_handles_turkish_characters():
    assert normalize_text("  İLAÇ Çözeltisi  ") == "ilac cozeltisi"
    assert normalize_text("IĞDIR") == "igdir"


def test_normalize_atc_removes_separators():
    assert normalize_atc("n02 aa-01") == "N02AA01"


def test_stable_id_is_deterministic():
    assert stable_id("Aspirin", "100 mg") == stable_id("aspirin", "100 MG")

