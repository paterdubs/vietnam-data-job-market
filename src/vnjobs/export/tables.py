"""What is published: the files, their columns and what each column means."""

from dataclasses import dataclass

import pyarrow as pa

from vnjobs.salary_model import settings

POSTINGS_FILE = "roadmap_postings.parquet"
CATALOG_FILE = "skill_catalog.csv"
MANIFEST_FILE = "manifest.json"
README_FILE = "README.md"
LICENSE_FILE = "LICENSE.md"

POSTINGS_SCHEMA = pa.schema(
    [
        ("posting_no", pa.int32()),
        ("role", pa.string()),
        ("is_entry_level", pa.bool_()),
        ("skills", pa.list_(pa.string())),
    ]
)


@dataclass(frozen=True)
class Table:
    """Rows and columns of one result file.

    ``columns`` is a list of ``name`` (a number or boolean) or ``name=kind`` (text of a known
    vocabulary). ``keep`` filters rows on source columns, which need not be published.
    """

    name: str
    source: str
    pages: str
    period: str
    row: str
    columns: str
    keep: tuple[tuple[str, tuple[str, ...]], ...] = ()

    @property
    def kinds(self) -> dict[str, str | None]:
        pairs = (item.partition("=") for item in self.columns.split())
        return {name: kind or None for name, _, kind in pairs}


_ALL = (("scenario", ("all",)),)
MAIN_MEASURES = ("median_geometric", "median_arithmetic", "trimmed_mean_geometric")
TREND = "2022-2025, nhóm nguồn A"
CURRENT = "2025-2026, mọi nhóm nguồn"

# fmt: off
TABLES: tuple[Table, ...] = (
    # Page 1
    Table("market_salary_year.csv", "b_b1_salary_year.csv", "1", TREND,
          "một cách đo lương × một năm",
          "measure=salary_measure year n nominal nominal_low nominal_high real real_low real_high",
          (*_ALL, ("measure", MAIN_MEASURES))),
    Table("market_salary_change.csv", "b_b1_changes.csv", "1", TREND,
          "một cách đo lương, thay đổi 2025 so với 2022",
          "measure=salary_measure value_2022 value_2025 n_2022 n_2025 nominal_change_pct "
          "nominal_low nominal_high real_change_pct real_low real_high real_reading=verdict",
          (*_ALL, ("measure", MAIN_MEASURES))),
    Table("market_price_index.csv", "b_b1_price_index.csv", "1", "2022-2025",
          "một năm",
          "year inflation_rate_pct price_index"),
    Table("market_salary_experience.csv", "b_b2_salary_groups.csv", "1", TREND,
          "một nhóm kinh nghiệm × một năm",
          "group=experience_band year n p25 median p75 ci_low ci_high",
          (*_ALL, ("dimension", ("experience",)))),
    Table("market_entry_share.csv", "b_b3_entry_year.csv", "1", TREND,
          "một cách xác định người mới × một thời kỳ",
          "measure=entry_measure period=period count n share ci_low ci_high",
          _ALL),
    Table("market_entry_change.csv", "b_b3_entry_changes.csv", "1", TREND,
          "một kịch bản đếm × một cách xác định người mới",
          "scenario=count_scenario measure=entry_measure value_2022 value_2025 difference ci_low "
          "ci_high n_2022 n_2025 verdict=verdict"),
    Table("market_entry_by_source.csv", "b_b3_entry_by_source.csv", "1",
          "2022-2025; dòng cuối gồm mọi năm",
          "một nhóm nguồn (gồm tỷ lệ tin ghi '1 năm' nhưng nhận người mới)",
          "source_group=source_row n experience_field_share full_share n_one_year one_year_open "
          "one_year_open_share"),
    Table("market_entry_one_year.csv", "c_entry_one_year_by_source.csv", "1",
          "2022-2025 (nhóm nguồn A); 2025-2026 (nhóm nguồn C)",
          "một phạm vi × một nhóm nguồn × một cách đếm: tin ghi đúng '1 năm' mà nhận người mới",
          "scope=posting_scope source_group=source period=period counting=entry_counting count n "
          "share wilson_low wilson_high company_low company_high"),
    Table("market_entry_salary.csv", "b_b3_entry_salary.csv", "1", TREND,
          "một năm: lương tin cho người mới so với tin khác, mọi ngành",
          "year n_entry median_entry n_other median_other difference ci_low ci_high "
          "verdict=verdict trimmed_mean_difference trimmed_low trimmed_high",
          (*_ALL, ("industry_group", ("Tất cả",)))),
    Table("market_province_share.csv", "b_b4_province_shares.csv", "1", TREND,
          "một mẫu số × một thời kỳ × một tỉnh",
          "denominator=denominator period=period province=province count n share ci_low ci_high",
          _ALL),
    Table("market_province_change.csv", "b_b4_province_changes.csv", "1", TREND,
          "một kịch bản đếm × một mẫu số × một tỉnh",
          "scenario=count_scenario denominator=denominator province=province value_2022 "
          "value_2025 difference ci_low ci_high n_2022 n_2025 verdict=verdict"),
    Table("market_province_salary.csv", "b_b4_province_salary.csv", "1", TREND,
          "một thời kỳ × một tỉnh",
          "period=period province=province n p25 median p75 ci_low ci_high",
          _ALL),
    # Page 2
    Table("roles_structure.csv", "c_structure_shares.csv", "2", CURRENT,
          "một nhóm vị trí × một chiều × một giá trị",
          "group=role dimension=dimension item=structure_item count n share wilson_low "
          "wilson_high company_low company_high",
          _ALL),
    Table("roles_totals.csv", "c_structure_scenarios.csv", "2, 3", CURRENT,
          "tổng số tin Data/AI (một dòng)",
          "n n_companies n_with_requirements n_with_salary n_entry_level largest_company_share "
          "top10_company_share",
          _ALL),
    Table("roles_salary.csv", "c_salary_cells.csv", "2, 5", CURRENT,
          "một ô lương theo cách chia ghi ở cột breakdown",
          "breakdown=breakdown role=role experience_band=experience_band source_group=source n "
          "n_companies p25 median p75 ci_low ci_high",
          _ALL),
    Table("roles_salary_contrast.csv", "c_salary_contrast.csv", "2", CURRENT,
          "một cặp so sánh lương",
          "breakdown=breakdown item_a=role_or_source item_b=role_or_source median_a n_a median_b "
          "n_b difference ci_low ci_high verdict=verdict",
          _ALL),
    Table("roles_salary_disclosure.csv", "c_salary_disclosure.csv", "2", CURRENT,
          "tỷ lệ tin có lương so được, theo cách chia ghi ở cột breakdown",
          "breakdown=breakdown role=role source_group=source count n share wilson_low wilson_high "
          "company_low company_high readable_count readable_share",
          _ALL),
    Table("roles_entry.csv", "c_entry_by_role.csv", "2", CURRENT,
          "một nhóm vị trí",
          "group=role count n share wilson_low wilson_high company_low company_high "
          "role_share_of_entry role_share_of_all",
          _ALL),
    Table("roles_entry_one_year.csv", "c_entry_one_year.csv", "2", CURRENT,
          "một nhóm vị trí: tin ghi đúng '1 năm' nhưng nhận người mới (tính mọi tín hiệu)",
          "group=role count n share wilson_low wilson_high company_low company_high",
          _ALL),
    # Page 3
    Table("skills_by_role.csv", "c_skills_by_role.csv", "3, 2", CURRENT,
          "một nhóm vị trí × một kỹ năng",
          "group=role skill=skill skill_group=skill_group is_generic rank count n share "
          "wilson_low wilson_high company_low company_high wider_interval=interval_kind",
          _ALL),
    Table("skills_contrast.csv", "c_skills_contrast.csv", "3, 2", CURRENT,
          "một cặp vị trí × một kỹ năng",
          "role_a=role role_b=role skill=skill is_generic share_a n_a share_b n_b difference "
          "ci_low ci_high mentions verdict=verdict",
          _ALL),
    Table("skills_pairs.csv", "c_pairs_all.csv", "3", CURRENT,
          "một cặp kỹ năng, mọi vị trí",
          "skill_a=skill skill_b=skill shared n_a n_b n lift ci_low ci_high role_lift role_ci_low "
          "role_ci_high verdict=pair_verdict",
          _ALL),
    Table("skills_pairs_by_role.csv", "c_pairs_by_role.csv", "3", CURRENT,
          "một vị trí × một cặp kỹ năng",
          "role=role skill_a=skill skill_b=skill shared n_a n_b n lift ci_low ci_high",
          _ALL),
    Table("skills_premium.csv", "c5_skills.csv", "3",
          "Tin Data/AI 2025-2026 có lương so được và có nội dung yêu cầu",
          "một kỹ năng: chênh lương đi kèm",
          "skill=skill is_generic n_with n_without companies_with raw_difference raw_ci_low "
          "raw_ci_high role_only_difference difference ci_low ci_high p_adjusted reading=verdict"),
    Table("skills_premium_stability.csv", "c5_stability.csv", "3", "Như skills_premium.csv",
          "một kỹ năng: kết quả giữ dấu qua bao nhiêu cách tính",
          "skill=skill scenarios same_sign same_sign_excluding_zero"),
    Table("skills_entry.csv", "c_entry_skills.csv", "3", CURRENT,
          "một nhóm vị trí × một kỹ năng: tin cho người mới so với mọi tin",
          "group=role skill=skill is_generic rank_entry count_entry n_entry share_entry "
          "entry_company_low entry_company_high count_all n_all share_all difference ci_low "
          "ci_high verdict=verdict",
          _ALL),
    # Page 4
    Table("roadmap_stability.csv", "roadmap_stability.csv", "4", CURRENT,
          "một vị trí × một hồ sơ mẫu",
          "role=role profile=profile n_postings replicates skill_1=skill share_same_first "
          "share_same_set"),
    # Page 5
    Table("model_errors.csv", "model_errors.csv", "5, 6", "Tập kiểm tra của mô hình lương",
          "một nhóm tin × một mô hình",
          "dimension=error_dimension value=error_value model=model_name n mae mae_ci_low "
          "mae_ci_high within_25pct coverage median_salary mean_error conclusive",
          (("model", ("form", "role_experience_median",)),)),
    # Page 6
    Table("trust_source_mix.csv", "a_a1_composition.csv", "6", "2022-2026",
          "một cách đếm × một năm × một nhóm nguồn",
          "basis=basis year source_group=source n n_year share ci_low ci_high"),
    Table("trust_rates.csv", "a_a2_rates.csv", "6", "2022-2026",
          "một năm × một nhóm nguồn: số tin Data/AI trên 10.000 tin",
          "year source_group=source n data_ai data_ai_companies per_10k ci_low ci_high reportable "
          "few_data_ai"),
    Table("trust_changes.csv", "a_a2_changes.csv", "6", "So hai năm ghi ở start_year và end_year",
          "một nhóm nguồn × một cặp năm",
          "source_group=source start_year end_year start_per_10k end_per_10k change_per_10k "
          "ci_low ci_high ratio start_n end_n start_data_ai end_data_ai"),
    Table("trust_decomposition.csv", "a_a2_decomposition.csv", "6",
          "So hai năm ghi ở start_year và end_year",
          "một thành phần của mức tăng số tin Data/AI",
          "grouping=grouping start_year end_year method=method component=component "
          "source_group=source per_10k ci_low ci_high share_of_total"),
    Table("trust_trend_by_source.csv", "a_a3_trend.csv", "6", "2022 so với 2025",
          "một kết quả × một kịch bản bỏ nhóm nguồn",
          "result=result_name scenario=source_scenario value_2022 value_2025 difference ci_low "
          "ci_high n_2022 n_2025 verdict=verdict"),
    Table("trust_entry_gap.csv", "a_a3_entry_gap.csv", "6", CURRENT,
          "một kịch bản: tỷ lệ tin người mới, Data/AI so với mọi tin",
          "scenario=source_scenario data_ai_share all_share difference ci_low ci_high n_data_ai "
          "n_all verdict=verdict"),
    Table("trust_orderings.csv", "a_a3_orderings.csv", "6",
          "Xu hướng: 2022-2025; hiện trạng: 2025-2026",
          "một vị trí trong một bảng xếp hạng × một kịch bản bỏ nhóm nguồn",
          "part=part result=result_name scenario=source_scenario rank item=ordering_item value "
          "ci_low ci_high n verdict=ordering_verdict"),
    Table("accuracy_errors.csv", "eval_test_error_categories.csv", "6", "Tập kiểm tra",
          "một loại lỗi của một bộ trích xuất",
          "task=task kind=error_kind category=error_category errors analysed"),
)
# fmt: on


@dataclass(frozen=True)
class Document:
    """A JSON file holding some keys of one result file."""

    name: str
    source: str
    pages: str
    what: str
    keys: tuple[str, ...]


DOCUMENTS: tuple[Document, ...] = (
    Document(
        "skills_premium_summary.json",
        "c5_summary.json",
        "3",
        "Cỡ mẫu và số kỹ năng còn ý nghĩa của phân tích lương theo kỹ năng",
        (
            "postings_data_ai",
            "postings_comparable_salary",
            "postings_in_sample",
            "companies_in_sample",
            "raw_interval_excludes_zero",
            "controlled_interval_excludes_zero",
            "significant_after_adjustment",
        ),
    ),
    Document(
        "model_metrics.json",
        "model_metrics.json",
        "5, 6",
        "Chỉ số của mô hình lương trên tập kiểm tra và điều kiện đưa lên web (web_gate)",
        ("seed", "scikit_learn", "data", "best_baseline", "test", "web_gate"),
    ),
    Document(
        "accuracy.json",
        "eval_test.json",
        "6",
        "Độ chính xác của bốn bộ trích xuất trên tập kiểm tra và cách duyệt nhãn",
        ("split", "date", "verdicts", "tasks", "review", "error_counts"),
    ),
)

MODEL_FILES = (settings.MODEL_FILE, settings.MODEL_META_FILE)


def published_files() -> tuple[str, ...]:
    """Every file of a published folder."""
    return (
        *(table.name for table in TABLES),
        *(document.name for document in DOCUMENTS),
        POSTINGS_FILE,
        CATALOG_FILE,
        *MODEL_FILES,
        MANIFEST_FILE,
        README_FILE,
        LICENSE_FILE,
    )


CATALOG_KINDS = {"skill": "skill", "skill_group": "skill_group", "is_generic": None}

COLUMN_HELP = {
    "analysed": "số lỗi đã xem từng cái",
    "basis": "raw: tin gốc; deduplicated: đã bỏ tin đăng lại",
    "breakdown": "cách chia nhóm của dòng",
    "category": "loại lỗi",
    "ci_high": "cận trên khoảng tin cậy 95% (lấy mẫu lại theo công ty)",
    "ci_low": "cận dưới khoảng tin cậy 95% (lấy mẫu lại theo công ty)",
    "companies_with": "số công ty có tin nhắc kỹ năng",
    "company_high": "cận trên khoảng 95% lấy mẫu lại theo công ty",
    "company_low": "cận dưới khoảng 95% lấy mẫu lại theo công ty",
    "component": "thành phần: total, composition (cơ cấu nguồn), within (trong nguồn), interaction",
    "conclusive": "đủ tin để kết luận",
    "count": "số tin thỏa điều kiện (tin nhiều tỉnh tính theo trọng số)",
    "count_all": "số tin có kỹ năng, mọi tin",
    "counting": "cách đếm người mới: text: chỉ câu trong nội dung; all_signals: thêm tiêu đề "
    "và loại việc",
    "count_entry": "số tin người mới có kỹ năng",
    "coverage": "tỷ lệ lương thật nằm trong khoảng 80% dự đoán (0-1)",
    "data_ai": "số tin Data/AI",
    "data_ai_companies": "số công ty có tin Data/AI",
    "data_ai_share": "tỷ lệ người mới trong tin Data/AI (0-1)",
    "all_share": "tỷ lệ người mới trong mọi tin (0-1)",
    "denominator": "all_postings: mọi tin; known_place: chỉ tin đọc được tỉnh",
    "difference": "chênh lệch (đơn vị như cột được so; với tỷ lệ là 0-1)",
    "dimension": "chiều được chia",
    "end_data_ai": "số tin Data/AI năm cuối",
    "end_n": "số tin năm cuối",
    "end_per_10k": "tin Data/AI trên 10.000 tin, năm cuối",
    "end_year": "năm cuối",
    "errors": "số lỗi",
    "experience_band": "nhóm số năm kinh nghiệm yêu cầu",
    "experience_field_share": "tỷ lệ người mới theo riêng ô kinh nghiệm (0-1)",
    "few_data_ai": "ít tin Data/AI",
    "full_share": "tỷ lệ người mới sau khi đọc cả tiêu đề và nội dung (0-1)",
    "group": "nhóm của dòng (vị trí; với bảng kinh nghiệm là nhóm số năm)",
    "grouping": "abc: ba nhóm nguồn; ab_merged: gộp A và B",
    "inflation_rate_pct": "lạm phát cả năm, % (World Bank)",
    "is_generic": "kỹ năng quá rộng, không dùng để gợi ý học",
    "item": "giá trị được xếp hạng hoặc đếm",
    "item_a": "nhóm thứ nhất",
    "item_b": "nhóm thứ hai",
    "kind": "fn: bỏ sót; fp: bắt thừa; wrong: đọc sai",
    "largest_company_share": "phần tin của công ty đăng nhiều nhất (0-1)",
    "lift": "số lần đi cùng so với ngẫu nhiên (1 là ngẫu nhiên)",
    "mae": "sai số tuyệt đối trung bình, triệu VND/tháng",
    "mae_ci_high": "cận trên khoảng 95% của MAE",
    "mae_ci_low": "cận dưới khoảng 95% của MAE",
    "mean_error": "sai lệch trung bình (dự đoán trừ thực tế), triệu VND/tháng",
    "measure": "cách đo",
    "median": "trung vị lương, triệu VND/tháng",
    "median_a": "trung vị lương nhóm thứ nhất, triệu VND/tháng",
    "median_b": "trung vị lương nhóm thứ hai, triệu VND/tháng",
    "median_entry": "trung vị lương tin cho người mới, triệu VND/tháng",
    "median_other": "trung vị lương tin khác, triệu VND/tháng",
    "median_salary": "trung vị lương thật của nhóm, triệu VND/tháng",
    "mentions": "số tin của hai nhóm nhắc kỹ năng",
    "method": "cách tách mức tăng",
    "model": "form: mô hình trên web; role_experience_median: mốc trung vị",
    "n": "cỡ mẫu (mẫu số) của dòng",
    "n_2022": "cỡ mẫu 2022",
    "n_2025": "cỡ mẫu 2025",
    "n_a": "cỡ mẫu của nhóm a (hoặc số tin có kỹ năng a)",
    "n_all": "cỡ mẫu mọi tin",
    "n_b": "cỡ mẫu của nhóm b (hoặc số tin có kỹ năng b)",
    "n_companies": "số công ty",
    "n_data_ai": "số tin Data/AI",
    "n_entry": "số tin cho người mới",
    "n_entry_level": "số tin nhận người mới",
    "n_one_year": "số tin ghi '1 năm' đã đọc nội dung (mẫu số của one_year_open_share)",
    "n_other": "số tin khác",
    "n_postings": "số tin được xét",
    "n_with": "số tin có kỹ năng",
    "n_with_requirements": "số tin có nội dung yêu cầu",
    "n_with_salary": "số tin có lương so được",
    "n_without": "số tin không có kỹ năng",
    "n_year": "số tin của cả năm",
    "nominal": "lương danh nghĩa, triệu VND/tháng",
    "nominal_change_pct": "thay đổi danh nghĩa, %",
    "nominal_high": "cận trên khoảng 95% (danh nghĩa)",
    "nominal_low": "cận dưới khoảng 95% (danh nghĩa)",
    "one_year_open": "số tin ghi '1 năm' nhưng nhận người mới",
    "one_year_open_share": "tỷ lệ tin ghi '1 năm' nhưng nhận người mới (0-1)",
    "p25": "phân vị 25, triệu VND/tháng",
    "p75": "phân vị 75, triệu VND/tháng",
    "p_adjusted": "p sau hiệu chỉnh Benjamini-Hochberg",
    "part": "trend: xu hướng; current: hiện trạng",
    "per_10k": "tin Data/AI trên 10.000 tin (hoặc phần đóng góp, cùng đơn vị)",
    "change_per_10k": "mức đổi của tin Data/AI trên 10.000 tin",
    "period": "năm hoặc khoảng năm",
    "price_index": "chỉ số giá, 2022 = 100",
    "profile": "hồ sơ kỹ năng mẫu đã có",
    "province": "tỉnh sau sáp nhập (34 tỉnh); unknown: không rõ",
    "rank": "thứ hạng",
    "rank_entry": "thứ hạng trong tin cho người mới",
    "ratio": "năm cuối chia năm đầu",
    "raw_ci_high": "cận trên khoảng 95%, chưa kiểm soát",
    "raw_ci_low": "cận dưới khoảng 95%, chưa kiểm soát",
    "raw_difference": "chênh lương chưa kiểm soát yếu tố nào (0-1)",
    "readable_count": "số tin đọc được lương",
    "readable_share": "tỷ lệ tin đọc được lương (0-1)",
    "reading": "kết luận",
    "real": "lương thực theo giá 2022, triệu VND/tháng",
    "real_change_pct": "thay đổi lương thực, %",
    "real_high": "cận trên khoảng 95% (lương thực)",
    "real_low": "cận dưới khoảng 95% (lương thực)",
    "real_reading": "kết luận về lương thực",
    "replicates": "số lần lấy mẫu lại",
    "reportable": "đủ tin để báo",
    "result": "kết quả được kiểm tra",
    "role": "vị trí Data/AI (trống nếu dòng không chia theo vị trí)",
    "role_a": "vị trí thứ nhất",
    "role_b": "vị trí thứ hai",
    "role_ci_high": "cận trên khoảng 95% của role_lift",
    "role_ci_low": "cận dưới khoảng 95% của role_lift",
    "role_lift": "lift khi đã tính đến vị trí",
    "role_only_difference": "chênh lương khi chỉ giữ vị trí như nhau (0-1)",
    "role_share_of_all": "phần của vị trí trong mọi tin Data/AI (0-1)",
    "role_share_of_entry": "phần của vị trí trong tin Data/AI cho người mới (0-1)",
    "same_sign": "số cách tính giữ nguyên dấu",
    "same_sign_excluding_zero": "số cách tính giữ dấu và khoảng không chứa 0",
    "scenario": "kịch bản đếm hoặc bỏ nhóm nguồn",
    "scenarios": "số cách tính được thử",
    "scope": "all: mọi ngành; data_ai: chỉ tin Data/AI",
    "share": "tỷ lệ (0-1)",
    "share_a": "tỷ lệ tin có kỹ năng ở vị trí a (0-1)",
    "share_all": "tỷ lệ kỹ năng trong mọi tin (0-1)",
    "share_b": "tỷ lệ tin có kỹ năng ở vị trí b (0-1)",
    "share_entry": "tỷ lệ kỹ năng trong tin cho người mới (0-1)",
    "entry_company_low": "cận dưới khoảng 95% của share_entry (theo công ty)",
    "entry_company_high": "cận trên khoảng 95% của share_entry (theo công ty)",
    "share_of_total": "phần trong tổng mức tăng",
    "share_same_first": "tỷ lệ lần lấy mẫu lại giữ nguyên kỹ năng đầu tiên (0-1)",
    "share_same_set": "tỷ lệ lần lấy mẫu lại giữ nguyên cả ba kỹ năng (0-1)",
    "shared": "số tin nhắc cả hai kỹ năng",
    "skill": "tên chuẩn của kỹ năng",
    "skill_1": "kỹ năng được gợi ý đầu tiên",
    "skill_a": "kỹ năng thứ nhất",
    "skill_b": "kỹ năng thứ hai",
    "skill_group": "nhóm kỹ năng",
    "source_group": "nhóm nguồn suy đoán A, B, C (all: gộp; AB: A và B)",
    "start_data_ai": "số tin Data/AI năm đầu",
    "start_n": "số tin năm đầu",
    "start_per_10k": "tin Data/AI trên 10.000 tin, năm đầu",
    "start_year": "năm đầu",
    "task": "bộ trích xuất",
    "top10_company_share": "phần tin của 10 công ty đăng nhiều nhất (0-1)",
    "trimmed_high": "cận trên khoảng 95% của chênh trung bình cắt",
    "trimmed_low": "cận dưới khoảng 95% của chênh trung bình cắt",
    "trimmed_mean_difference": "chênh theo trung bình cắt, triệu VND/tháng",
    "value": "giá trị của dòng; với model_errors.csv là tên nhóm tin",
    "value_2022": "giá trị năm 2022",
    "value_2025": "giá trị năm 2025",
    "verdict": "kết luận",
    "wider_interval": "khoảng rộng hơn trong hai cách tính",
    "wilson_high": "cận trên khoảng Wilson 95%",
    "wilson_low": "cận dưới khoảng Wilson 95%",
    "within_25pct": "tỷ lệ dự đoán sai dưới 25% (0-1)",
    "year": "năm",
    "posting_no": "số thứ tự đã xáo trộn, không phải mã tin của bộ dữ liệu gốc",
    "is_entry_level": "tin nhận người chưa có kinh nghiệm",
    "skills": "danh sách kỹ năng tin nhắc tới",
}
