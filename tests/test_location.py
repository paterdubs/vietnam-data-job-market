import csv
import json
import unicodedata
from collections import defaultdict
from pathlib import Path

import pytest

from vnjobs import config
from vnjobs.normalize.location import UNKNOWN, ProvinceShare, parse_location

FIXTURES = Path(__file__).parent / "fixtures"
HCM = "TP. Hồ Chí Minh"
HN = "Hà Nội"
BRVT = "Bà Rịa–Vũng Tàu"

# Resolution 202/2025/QH15, Article 1: new unit -> merged old units.
MERGED = {
    "Tuyên Quang": "Hà Giang, Tuyên Quang",
    "Lào Cai": "Yên Bái, Lào Cai",
    "Thái Nguyên": "Bắc Kạn, Thái Nguyên",
    "Phú Thọ": "Vĩnh Phúc, Hòa Bình, Phú Thọ",
    "Bắc Ninh": "Bắc Giang, Bắc Ninh",
    "Hưng Yên": "Thái Bình, Hưng Yên",
    "Hải Phòng": "Hải Dương, Hải Phòng",
    "Ninh Bình": "Hà Nam, Nam Định, Ninh Bình",
    "Quảng Trị": "Quảng Bình, Quảng Trị",
    "Đà Nẵng": "Quảng Nam, Đà Nẵng",
    "Quảng Ngãi": "Kon Tum, Quảng Ngãi",
    "Gia Lai": "Bình Định, Gia Lai",
    "Khánh Hòa": "Ninh Thuận, Khánh Hòa",
    "Lâm Đồng": "Đắk Nông, Bình Thuận, Lâm Đồng",
    "Đắk Lắk": "Phú Yên, Đắk Lắk",
    HCM: f"{BRVT}, Bình Dương, {HCM}",
    "Đồng Nai": "Bình Phước, Đồng Nai",
    "Tây Ninh": "Long An, Tây Ninh",
    "Cần Thơ": "Sóc Trăng, Hậu Giang, Cần Thơ",
    "Vĩnh Long": "Bến Tre, Trà Vinh, Vĩnh Long",
    "Đồng Tháp": "Tiền Giang, Đồng Tháp",
    "Cà Mau": "Bạc Liêu, Cà Mau",
    "An Giang": "Kiên Giang, An Giang",
}
UNCHANGED = (
    "Hà Nội, Huế, Quảng Ninh, Cao Bằng, Điện Biên, Lai Châu, Lạng Sơn, Sơn La, "
    "Thanh Hóa, Nghệ An, Hà Tĩnh"
)


def _seed(name: str) -> list[dict[str, str]]:
    with (config.DBT_DIR / "seeds" / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _old(text: str) -> list[str]:
    return [name for share in parse_location(text) for name in share.old_provinces]


@pytest.mark.parametrize(
    ("text", "old"),
    [
        # Bare names, with and without diacritics, abbreviations.
        ("Hà Nội", [HN]),
        ("ha noi", [HN]),
        ("HÀ NỘI", [HN]),
        ("Hanoi", [HN]),
        ("HN", [HN]),
        ("HCM", [HCM]),
        ("TPHCM", [HCM]),
        ("Tp.HCM", [HCM]),
        ("TP. Hồ Chí Minh", [HCM]),
        ("Ho Chi Minh City", [HCM]),
        ("Sài Gòn", [HCM]),
        ("BR-VT", [BRVT]),
        ("Bà Rịa - Vũng Tàu", [BRVT]),
        ("Thừa Thiên - Huế", ["Huế"]),
        ("Bac Giang", ["Bắc Giang"]),
        ("Thanh Hoá", ["Thanh Hóa"]),
        ("Đăk Nông", ["Đắk Nông"]),
        ("Binh Duong Province", ["Bình Dương"]),
        # Lists.
        ("HN, HCM", [HN, HCM]),
        ("HCM - Đà Nẵng", [HCM, "Đà Nẵng"]),
        ("Hà Nội | Đà Nẵng", [HN, "Đà Nẵng"]),
        ("Hải Dương và Hải Phòng", ["Hải Dương", "Hải Phòng"]),
        ("Toàn khu vực Bắc Ninh", ["Bắc Ninh"]),
        ("Cầu Giấy, Hà Nội, Đà Nẵng", [HN, "Đà Nẵng"]),
        # Full addresses: the end of the address and explicit markers win.
        ("Số 1 đường Giả Định, Phường Mẫu, TP Hồ Chí Minh, Việt Nam", [HCM]),
        ("12 đường Hòa Bình, Phường 5, Quận 11, TP. HCM", [HCM]),
        ("45 Điện Biên Phủ, Quận 3, TP. HCM", [HCM]),
        ("Số 7 Xa lộ Hà Nội, Phường Mẫu, TP. Thủ Đức", [HCM]),
        ("88 Đại lộ Bình Dương, Thủ Dầu Một, Bình Dương", ["Bình Dương"]),
        ("Lô 3 KCN Mẫu, xã An, huyện Bến Lức, tỉnh Long An", ["Long An"]),
        ("xã Mẫu huyện Giả Long An", ["Long An"]),
        ("5 phố Huế, Hà Nội", [HN]),
        ("Ngõ 9, phố Mẫu, Phường Nguyễn Thái Bình, Quận 1", [HCM]),
        ("Phường Hiệp Bình Phước, TP. Thủ Đức", [HCM]),
        ("Hiep Binh Phuoc, Thu Duc", [HCM]),
        ("10 Ngụy Như Kon Tum, Thanh Xuân, Hà Nội", [HN]),
        ("Tòa tháp Hòa Bình, 1 phố Mẫu, Cầu Giấy", [HN]),
        ("Phường Mẫu, TP Hồ Chí Minh (Bình Dương cũ)", [HCM, "Bình Dương"]),
        ("9 phố Mẫu, Hà Nội / 3 đường Giả, Đà Nẵng", [HN, "Đà Nẵng"]),
        ("HCM: 1 đường Mẫu, Quận 7 - HN: 2 đường Giả, Quận Đống Đa", [HCM, HN]),
        # Districts, only when no province is named.
        ("Quận 1", [HCM]),
        ("Q.7", [HCM]),
        ("Q12", [HCM]),
        ("District 03", [HCM]),
        ("Thủ Đức", [HCM]),
        ("Binh Thanh District", [HCM]),
        ("Cầu Giấy", [HN]),
        ("cau giay", [HN]),
        ("Biên Hòa", ["Đồng Nai"]),
        ("TP Vinh", ["Nghệ An"]),
        ("Huyện Cần Giuộc", ["Long An"]),
        ("Quận Tân Phú", [HCM]),
        ("Huyện Tân Phú", ["Đồng Nai"]),
        ("198 đường Mẫu Phường 9 Phú Nhuận", [HCM]),
        ("12 đường số 2 Linh Tây Thủ Đức", [HCM]),
        ("Hồng Bàng, Lê Chân | 1 đường Mẫu, TP HCM", ["Hải Phòng", HCM]),
        ("Huyện Gia Lâm | 2 đường Giả, Đà Nẵng", [HN, "Đà Nẵng"]),
        # A short repeat of the address must not add a province.
        ("Số 3, An Phú | Số 3, Phường An Phú, Thuận An, Bình Dương", ["Bình Dương"]),
        # Romanised city added by one source around the address.
        ("Ha Noi 2 phố Mẫu, Tx Giả, Bắc Giang Ha Noi", ["Bắc Giang", HN]),
        ("Tân Bình 12 đường Mẫu, Phường 13 Ho Chi Minh City", [HCM]),
        (
            "Quận 7 cửa hàng Mẫu Ho Chi Minh City Biên Hòa cửa hàng Giả Dong Nai",
            [HCM, "Đồng Nai"],
        ),
    ],
)
def test_reads_old_provinces(text: str, old: list[str]) -> None:
    assert _old(text) == old


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "   ",
        "@@@ ### 123",
        "x" * 5000,
        "Toàn quốc",
        "Remote",
        "Khác",
        "Singapore",
        "Huyện Châu Thành",
        "Tân Phú",
        "Tam Nông",
        "Đường Cầu Giấy",
        "123 Cầu Giấy",
        "Phường Thanh Xuân",
        "Xa lộ Hà Nội",
        "Hanoi Highway",
        "45 Điện Biên Phủ",
        "Đại lộ Bình Dương",
        "Quốc lộ 13",
        "Phường An Phú",
        "An Phú",
        "1 đường Lương Thế Vinh",
        "KDC Mẫu Vĩnh Lộc",
        "Lô B2, Khu công nghiệp Đại Dương",
    ],
)
def test_does_not_guess(text: str | None) -> None:
    assert parse_location(text) == (ProvinceShare(UNKNOWN, 1.0, ()),)


@pytest.mark.parametrize(
    ("text", "old"),
    [
        ("Ha Noi 1 phố Mẫu, quận Đống Đa, Hà Nội Ha Noi", [HN]),
        ("Ho Chi Minh City 2 phường Mẫu, quận Hoàng Mai, Hà Nội Ho Chi Minh City", [HN, HCM]),
        ("Ha Noi 3 Nguyen Van Mau, Ward 8, Phu Nhuan District HCM, Viet Nam Ha Noi", [HCM, HN]),
        ("Can Tho tầng 2, 4 đường Giả, P2, Tân Bình, Tp. Hồ Chí Minh. Can Tho", [HCM, "Cần Thơ"]),
        ("Long An 5 đường Mẫu, Quận 1, TP.HCM Long An", [HCM, "Long An"]),
        ("Ha Noi 6 đường Giả, huyện Yên Phong Ha Noi", [HN, "Bắc Ninh"]),
        # Not a tag: part of a road name, or written only once at the end.
        ("7 Ha Noi Highway, phường Mẫu, TP Thủ Đức", [HCM]),
        ("8 đường Giả, Quận 1, TP.HCM Long An", [HCM]),
    ],
)
def test_city_tags_are_work_locations(text: str, old: list[str]) -> None:
    assert _old(text) == old


@pytest.mark.parametrize(
    ("text", "old"),
    [
        ("12 đường số 6, P.An Mẫu, Bình Tân", [HCM]),
        ("Phường Mẫu, Bình Tân", [HCM]),
        ("9 đường Giả Phường 9 Tân Phú", [HCM]),
        ("Huyện Bình Tân, phường Mẫu", ["Vĩnh Long"]),
        # "Bình Tân" at the end of a longer ward name is not the district.
        ("Phường Long Bình Tân", []),
        ("12 đường Mẫu, Phường Long Bình Tân, Biên Hòa", ["Đồng Nai"]),
        ("Phường Mẫu, khu phố 1 Long Bình Tân", []),
        ("Bạc Liêu | Phường Long Bình Tân", ["Bạc Liêu"]),
        # A room is not a ward, and without a ward the name stays shared.
        ("P. 901 tòa nhà Mẫu, Bình Tân", []),
        ("12 đường số 6, Bình Tân", []),
        ("Thị trấn Mẫu, Huyện Châu Thành, Phường Giả", []),
    ],
)
def test_a_ward_rules_out_a_rural_namesake(text: str, old: list[str]) -> None:
    assert _old(text) == old


def test_a_list_of_work_areas_keeps_its_districts_beside_a_shared_name() -> None:
    assert _old("Cầu Giấy, Hoàng Mai, Lê Chân | 1 đường Mẫu, TP HCM") == [HN, "Hải Phòng", HCM]


@pytest.mark.parametrize(
    ("text", "old"),
    [
        ("Bạc Liêu | Giá Rai | Hòa Bình", ["Bạc Liêu"]),
        ("Quảng Bình, Quảng Ninh", ["Quảng Bình"]),
        ("Bạc Liêu | Tỉnh Hòa Bình", ["Bạc Liêu", "Hòa Bình"]),
        ("Bạc Liêu | TP Hòa Bình", ["Bạc Liêu", "Hòa Bình"]),
        ("Hà Nội | Hòa Bình", [HN, "Hòa Bình"]),
    ],
)
def test_province_name_that_is_a_district_of_a_named_province(text: str, old: list[str]) -> None:
    assert _old(text) == old


def test_old_names_of_one_new_province_share_one_row() -> None:
    assert parse_location("Bình Dương | Hồ Chí Minh") == (
        ProvinceShare(HCM, 1.0, ("Bình Dương", HCM)),
    )


def test_weights_split_over_new_provinces() -> None:
    shares = parse_location("Hà Nội, Đà Nẵng, Quảng Nam, HCM")
    assert [s.province for s in shares] == [HN, "Đà Nẵng", HCM]
    assert [s.weight for s in shares] == pytest.approx([1 / 3] * 3)


@pytest.mark.parametrize("text", ["Thừa Thiên Huế", "Quận Bình Thạnh", "Đắk Lắk"])
def test_decomposed_unicode_reads_the_same(text: str) -> None:
    assert parse_location(unicodedata.normalize("NFD", text)) == parse_location(text)
    assert parse_location(text)[0].province != UNKNOWN


def test_matches_every_fixture_posting() -> None:
    expected = json.loads((FIXTURES / "expected.json").read_text(encoding="utf-8"))
    lines = (FIXTURES / "tinix.jsonl").read_text(encoding="utf-8").splitlines()
    postings = {row["id"]: row for row in map(json.loads, lines)}
    checked = 0
    for posting in expected["postings"]:
        if not posting["kept"]:
            continue
        shares = [
            {
                "province": s.province,
                "weight": round(s.weight, 6),
                "old_provinces": list(s.old_provinces),
            }
            for s in parse_location(postings[posting["id"]]["location"])
        ]
        assert shares == posting["provinces"], posting["id"]
        checked += 1
    assert checked > 40


def test_province_seed_follows_the_resolution() -> None:
    expected = {old: new for new, olds in MERGED.items() for old in olds.split(", ")}
    expected |= {name: name for name in UNCHANGED.split(", ")}
    rows = _seed("province_map.csv")
    assert len(rows) == len(expected) == 63
    assert {r["old_province"]: r["new_province"] for r in rows} == expected
    assert len({r["new_province"] for r in rows}) == 34


def test_each_new_province_has_one_region() -> None:
    regions = defaultdict(set)
    for row in _seed("province_map.csv"):
        regions[row["new_province"]].add(row["region"])
    assert all(len(found) == 1 for found in regions.values())
    assert len(set.union(*regions.values())) == 6


def test_district_seed_points_at_real_provinces_without_duplicates() -> None:
    old = {r["old_province"] for r in _seed("province_map.csv")}
    rows = _seed("district_map.csv")
    assert {r["old_province"] for r in rows} == old
    keys = [(r["old_province"], r["district_type"], r["district"].casefold()) for r in rows]
    assert len(keys) == len(set(keys))
    assert {r["district_type"] for r in rows} == {"quận", "huyện", "thị xã", "thành phố"}
    assert {r["old_province"] for r in rows if r["district"].isdigit()} == {HCM}


def _spelling(name: str) -> str:
    """Compare "Hoà Bình" with "Hòa Bình": same letters and tones, wherever the tone sits."""
    decomposed = [unicodedata.normalize("NFD", t) for t in name.casefold().split()]
    return " ".join("".join(sorted(t)) for t in decomposed)


def test_names_in_several_provinces_are_flagged_and_never_guessed() -> None:
    rows = _seed("district_map.csv")
    provinces = defaultdict(set)
    for row in rows:
        provinces[_spelling(row["district"])].add(row["old_province"])
    flagged = {r["district"] for r in rows if r["is_shared_name"] == "true"}
    assert flagged == {r["district"] for r in rows if len(provinces[_spelling(r["district"])]) > 1}
    assert {"Châu Thành", "Phú Tân", "Tam Nông", "Tân Phú"} <= flagged
    # A province name wins over a district that borrows it, whichever tone placement is used.
    province_names = {_spelling(r["old_province"]) for r in _seed("province_map.csv")}
    for name in sorted(flagged):
        if _spelling(name) not in province_names:
            assert parse_location(name)[0].province == UNKNOWN, name


def test_seed_files_are_stored_precomposed() -> None:
    for path in (config.DBT_DIR / "seeds").glob("*.csv"):
        text = path.read_text(encoding="utf-8")
        assert text == unicodedata.normalize("NFC", text), path.name
