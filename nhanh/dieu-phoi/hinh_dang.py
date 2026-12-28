"""Đường bao của các hình vẽ sẵn trong PowerPoint, theo toạ độ 0..1 của khung. Dùng để biết chữ nằm trên phần tô hay phần trống của hình."""
import math

DAY = {"", "rect", "roundRect", "snip1Rect", "snip2SameRect", "snip2DiagRect", "snipRoundRect", "round1Rect", "round2SameRect", "round2DiagRect", "plaque", "bevel", "foldedCorner", "can", "cube",
       "flowChartProcess", "flowChartAlternateProcess", "flowChartPredefinedProcess", "flowChartInternalStorage", "flowChartDocument", "flowChartMultidocument", "flowChartTerminator", "flowChartManualInput",
       "wedgeRectCallout", "wedgeRoundRectCallout"}
DUONG = {"line", "straightConnector1", "bentConnector2", "bentConnector3", "bentConnector4", "bentConnector5", "curvedConnector2", "curvedConnector3", "curvedConnector4", "curvedConnector5"}


def _cung(dau, cuoi, rx=0.5, ry=0.5, n=48):
    """Các điểm trên cung, quay theo chiều kim đồng hồ, góc tính bằng độ."""
    quet = (cuoi - dau) % 360 or 360
    return [(0.5 + rx * math.cos(math.radians(dau + quet * i / n)), 0.5 + ry * math.sin(math.radians(dau + quet * i / n))) for i in range(n + 1)]


def duong_bao(ten, w, h, chinh):
    """[đường khép kín] của hình ten, khung w x h; chỗ hai đường chồng nhau là lỗ. None: hình phủ kín khung. False: máy không biết hình này. chinh: các số chỉnh ghi trong tệp."""
    if ten in DAY or ten.startswith("actionButton"):
        return None
    ng = min(w, h)
    so = lambda k, macdinh: chinh.get(k, chinh.get("adj", macdinh) if k == "adj1" else macdinh) / 100000  # noqa: E731
    x, y = (lambda k, m: min(1, so(k, m) * ng / w)), (lambda k, m: min(1, so(k, m) * ng / h))
    if ten in DUONG:
        return [[(0, 0), (0.5, 0), (0.5, 1), (1, 1)] if ten == "bentConnector3" else [(0, 0), (1, 0), (1, 1)] if ten == "bentConnector2" else [(0, 0), (1, 1)]]
    if ten in ("ellipse", "flowChartConnector", "wedgeEllipseCallout"):
        return [_cung(0, 360)]
    if ten == "donut":
        return [_cung(0, 360), _cung(0, 360, 0.5 - x("adj1", 25000), 0.5 - y("adj1", 25000))]
    if ten in ("triangle", "flowChartExtract"):
        return [[(so("adj1", 50000), 0), (1, 1), (0, 1)]]
    if ten == "flowChartMerge":
        return [[(0, 0), (1, 0), (0.5, 1)]]
    if ten == "rtTriangle":
        return [[(0, 0), (1, 1), (0, 1)]]
    if ten in ("diamond", "flowChartDecision"):
        return [[(0.5, 0), (1, 0.5), (0.5, 1), (0, 0.5)]]
    if ten in ("parallelogram", "flowChartInputOutput"):
        a = 0.2 if ten.startswith("flow") else x("adj1", 25000)
        return [[(a, 0), (1, 0), (1 - a, 1), (0, 1)]]
    if ten == "trapezoid":
        a = min(0.5, x("adj1", 25000))
        return [[(a, 0), (1 - a, 0), (1, 1), (0, 1)]]
    if ten in ("hexagon", "flowChartPreparation"):
        a = 0.2 if ten.startswith("flow") else min(0.5, x("adj1", 25000))
        return [[(a, 0), (1 - a, 0), (1, 0.5), (1 - a, 1), (a, 1), (0, 0.5)]]
    if ten == "octagon":
        a, b = min(0.5, x("adj1", 29289)), min(0.5, y("adj1", 29289))
        return [[(a, 0), (1 - a, 0), (1, b), (1, 1 - b), (1 - a, 1), (a, 1), (0, 1 - b), (0, b)]]
    if ten == "pentagon":
        return [[(0.5, 0), (1, 0.382), (0.809, 1), (0.191, 1), (0, 0.382)]]
    if ten in ("homePlate", "flowChartOffpageConnector"):
        a = x("adj1", 50000)
        return [[(0, 0), (1, 0), (1, 0.8), (0.5, 1), (0, 0.8)]] if ten.startswith("flow") else [[(0, 0), (1 - a, 0), (1, 0.5), (1 - a, 1), (0, 1)]]
    if ten == "chevron":
        a = x("adj1", 50000)
        return [[(0, 0), (1 - a, 0), (1, 0.5), (1 - a, 1), (0, 1), (a, 0.5)]]
    if ten in ("rightArrow", "leftArrow", "upArrow", "downArrow"):
        d, m = so("adj1", 50000) / 2, 1 - (x if ten in ("rightArrow", "leftArrow") else y)("adj2", 50000)
        ds = [(0, 0.5 - d), (m, 0.5 - d), (m, 0), (1, 0.5), (m, 1), (m, 0.5 + d), (0, 0.5 + d)]
        return [[{"rightArrow": (p, q), "leftArrow": (1 - p, q), "downArrow": (q, p), "upArrow": (q, 1 - p)}[ten] for p, q in ds]]
    if ten in ("plus", "flowChartSummingJunction") and ten == "plus":
        a, b = min(0.5, x("adj1", 25000)), min(0.5, y("adj1", 25000))
        return [[(a, 0), (1 - a, 0), (1 - a, b), (1, b), (1, 1 - b), (1 - a, 1 - b), (1 - a, 1), (a, 1), (a, 1 - b), (0, 1 - b), (0, b), (a, b)]]
    if ten == "frame":
        a, b = min(0.5, x("adj1", 12500)), min(0.5, y("adj1", 12500))
        return [[(0, 0), (1, 0), (1, 1), (0, 1)], [(a, b), (1 - a, b), (1 - a, 1 - b), (a, 1 - b)]]
    if ten == "halfFrame":
        a = x("adj2", 33333)                      # bề dày cạnh trái
        b = min(1 - a, y("adj1", 33333))          # bề dày cạnh trên
        return [[(0, 0), (1, 0), (1 - b, b), (a, b), (a, 1 - a), (0, 1)]]
    if ten == "corner":
        a, b = x("adj2", 50000), 1 - y("adj1", 50000)
        return [[(0, 0), (a, 0), (a, b), (1, b), (1, 1), (0, 1)]]
    if ten == "diagStripe":
        a = so("adj1", 50000)
        return [[(0, a), (a, 0), (1, 0), (0, 1)]]
    do = lambda k, macdinh: chinh.get(k, macdinh) / 60000  # noqa: E731
    if ten == "blockArc":
        dau, cuoi, a, b = do("adj1", 10800000), do("adj2", 0), so("adj3", 25000) * ng / w, so("adj3", 25000) * ng / h
        return [[*_cung(dau, cuoi), *_cung(dau, cuoi, max(0, 0.5 - a), max(0, 0.5 - b))[::-1]]]
    if ten in ("pie", "arc", "chord"):
        dau, cuoi = {"pie": (do("adj1", 0), do("adj2", 16200000)), "arc": (do("adj1", 16200000), do("adj2", 0)), "chord": (do("adj1", 2700000), do("adj2", 16200000))}[ten]
        return [[*_cung(dau, cuoi), *([(0.5, 0.5)] if ten != "chord" else [])]]
    return False
