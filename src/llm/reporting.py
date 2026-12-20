"""Format and verify the deterministic area table in M3 reports."""

from typing import Any, Dict, List, Optional


def format_area_km2(value: Any) -> str:
    number = float(value)
    text = ("%.6f" % number).rstrip("0").rstrip(".")
    if "." not in text:
        return text + ".00"
    decimals = text.split(".", 1)[1]
    if len(decimals) == 1:
        return text + "0"
    return text


def format_ratio(value: Any) -> str:
    return "%.4f%%" % float(value)


def build_area_table_lines(area_result: Dict[str, Any]) -> List[str]:
    lines = [
        "| 类别 | 像元数 | 面积（km²） | 有效像元占比 |",
        "|---|---:|---:|---:|",
    ]
    for item in area_result["classes"]:
        lines.append(
            "| %s | %s | %s | %s |"
            % (
                item["name"],
                format(int(item["pixels"]), ","),
                format_area_km2(item["area_km2"]),
                format_ratio(item["ratio_percent"]),
            )
        )
    lines.append(
        "| 有效合计 | %s | %s | 100.0000%% |"
        % (
            format(int(area_result["valid_pixels"]), ","),
            format_area_km2(area_result["valid_area_km2"]),
        )
    )
    lines.append(
        "| 忽略/不确定 | %s | %s | - |"
        % (
            format(int(area_result["ignore_pixels"]), ","),
            format_area_km2(area_result["ignore_area_km2"]),
        )
    )
    return lines


def parse_area_table(report_content: str) -> Dict[str, Dict[str, Any]]:
    lines = str(report_content).splitlines()
    in_section = False
    rows: List[List[str]] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("## "):
            if in_section and rows:
                break
            in_section = stripped == "## 面积统计"
            continue
        if not in_section:
            continue
        if stripped.startswith("|"):
            cells = [cell.strip() for cell in stripped.strip("|").split("|")]
            if len(cells) == 4:
                rows.append(cells)
        elif rows:
            break

    parsed: Dict[str, Dict[str, Any]] = {}
    for cells in rows:
        name = cells[0]
        pixels_cell = cells[1]
        area_cell = cells[2]
        ratio_cell = cells[3]
        if "像元数" in pixels_cell or set(pixels_cell) <= {"-", ":", " "}:
            continue
        try:
            pixels = int(pixels_cell.replace(",", ""))
            area_km2 = float(area_cell)
        except ValueError:
            parsed[name] = {"error": "unparseable numeric cell", "raw": cells}
            continue
        if ratio_cell == "-":
            ratio_percent: Optional[float] = None
        else:
            try:
                ratio_percent = float(ratio_cell.rstrip("%"))
            except ValueError:
                parsed[name] = {"error": "unparseable ratio cell", "raw": cells}
                continue
        parsed[name] = {
            "pixels": pixels,
            "area_km2": area_km2,
            "ratio_percent": ratio_percent,
        }
    return parsed


def check_report_consistency(report_content: str, area_result: Dict[str, Any]) -> Dict[str, Any]:
    actual = parse_area_table(report_content)
    expected: Dict[str, Dict[str, Any]] = {}
    for item in area_result.get("classes", []):
        expected[str(item["name"])] = {
            "pixels": int(item["pixels"]),
            "area_km2": float(item["area_km2"]),
            "ratio_percent": float(item["ratio_percent"]),
        }
    expected["有效合计"] = {
        "pixels": int(area_result["valid_pixels"]),
        "area_km2": float(area_result["valid_area_km2"]),
        "ratio_percent": 100.0,
    }
    expected["忽略/不确定"] = {
        "pixels": int(area_result["ignore_pixels"]),
        "area_km2": float(area_result["ignore_area_km2"]),
        "ratio_percent": None,
    }

    mismatches: List[str] = []
    if not actual:
        mismatches.append("报告缺少面积统计表")
    for name, exp in expected.items():
        got = actual.get(name)
        if got is None:
            mismatches.append("缺少面积行: %s" % name)
            continue
        if "error" in got:
            mismatches.append("面积行无法解析: %s (%s)" % (name, got["error"]))
            continue
        if int(got["pixels"]) != int(exp["pixels"]):
            mismatches.append(
                "%s 像元数不一致: expected %d, got %d"
                % (name, int(exp["pixels"]), int(got["pixels"]))
            )
        if abs(float(got["area_km2"]) - float(exp["area_km2"])) > 1e-6:
            mismatches.append(
                "%s 面积不一致: expected %s, got %s"
                % (name, format_area_km2(exp["area_km2"]), got["area_km2"])
            )
        exp_ratio = exp["ratio_percent"]
        got_ratio = got["ratio_percent"]
        if exp_ratio is None:
            if got_ratio is not None:
                mismatches.append("%s 占比应为空，got %s" % (name, got_ratio))
        elif got_ratio is None or abs(float(got_ratio) - float(exp_ratio)) > 1e-4:
            mismatches.append(
                "%s 占比不一致: expected %s, got %s"
                % (name, format_ratio(exp_ratio), got_ratio)
            )
    for name in actual:
        if name not in expected:
            mismatches.append("面积表出现未预期行: %s" % name)
    return {"consistent": len(mismatches) == 0, "mismatches": mismatches}