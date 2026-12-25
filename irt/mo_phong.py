"""Mô phỏng: hiệu chỉnh độ nghiêm giám khảo (many-facet Rasch, MAP) so với lấy trung bình.

Dữ liệu hoàn toàn giả lập, sinh từ chính họ mô hình Rasch nên thuận lợi cho Rasch.
Mỗi hồ sơ có 4 tiêu chí, thang 1-5, hội đồng 6 giám khảo.
"""
import sys

import numpy as np
from scipy.stats import spearmanr

from rasch import uoc_luong, xac_suat

SO_GK, SO_TC, BUOC = 6, 4, np.array([-1.5, -0.5, 0.5, 1.5])


def sinh(rng, n, lech, cham_het):
    nang_luc = rng.normal(0, 1, n)
    nghiem = rng.normal(0, lech, SO_GK) if lech else np.zeros(SO_GK)
    kho = np.array([-0.4, -0.1, 0.1, 0.4])
    hang = [(i, j, c) for i in range(n)
            for j in (range(SO_GK) if cham_het else rng.choice(SO_GK, 2, replace=False))
            for c in range(SO_TC)]
    i, j, c = np.array(hang).T
    p = xac_suat(nang_luc[i] - nghiem[j] - kho[c], BUOC)
    x = (rng.random(len(i))[:, None] > p.cumsum(axis=1)).sum(axis=1).clip(0, 4)
    return nang_luc, i, j, c, x


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    lap = 150
    print(f"{lap} lần lặp. Tương quan hạng với chất lượng thật; tỉ lệ chọn đúng nhóm 20% đầu")
    for ten, cham_het in (("2/6 giám khảo mỗi hồ sơ", False), ("cả 6 giám khảo chấm hết", True)):
        for lech in (0.0, 0.5, 1.0):
            for n in (10, 30, 100):
                rng = np.random.default_rng(2026)
                kq = []
                for _ in range(lap if n < 100 else 60):
                    that, i, j, c, x = sinh(rng, n, lech, cham_het)
                    tb = np.bincount(i, x, n) / np.bincount(i, minlength=n)
                    ra = uoc_luong(n, SO_GK, SO_TC, 5, i, j, c, x)["ho_so"]
                    k = max(1, n // 5)
                    dau = set(np.argsort(-that)[:k])
                    kq.append([spearmanr(that, tb)[0], spearmanr(that, ra)[0],
                               len(dau & set(np.argsort(-tb, kind="stable")[:k])) / k,
                               len(dau & set(np.argsort(-ra)[:k])) / k])
                a = np.array(kq)
                m, se = a.mean(axis=0), (a[:, 1] - a[:, 0]).std() / len(a) ** 0.5
                print(f"{ten:26s} lệch={lech:.1f} n={n:3d} | hạng: TB {m[0]:.3f} Rasch {m[1]:.3f} "
                      f"(chênh {m[1]-m[0]:+.3f} ± {1.96*se:.3f}) | top20%: TB {m[2]:.2f} Rasch {m[3]:.2f}")


if __name__ == "__main__":
    main()
