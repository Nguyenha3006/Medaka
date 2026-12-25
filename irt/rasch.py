"""Many-facet Rasch (thang bậc chung), ước lượng MAP với tiên nghiệm N(0,1).

Tách chất lượng hồ sơ, độ nghiêm giám khảo và độ khó tiêu chí. Kết quả chỉ để tham khảo:
điểm chính thức vẫn theo trọng số rubric đã công bố.
"""
import numpy as np
from scipy.optimize import minimize


def xac_suat(eta, buoc):
    luy_ke = np.concatenate([np.zeros((len(eta), 1)), np.cumsum(eta[:, None] - buoc, axis=1)], axis=1)
    e = np.exp(luy_ke - luy_ke.max(axis=1, keepdims=True))
    return e / e.sum(axis=1, keepdims=True)


def uoc_luong(n, so_gk, so_tc, so_muc, i, j, c, x, sai_so=False):
    """i, j, c: chỉ số hồ sơ, giám khảo, tiêu chí. x: mức điểm từ 0 đến so_muc - 1."""
    m = n + so_gk + so_tc
    dem_vuot = (x[:, None] >= np.arange(1, so_muc)).sum(axis=0)

    def muc_tieu(v):
        eta, buoc = v[i] - v[n + j] - v[n + so_gk + c], v[m:]
        p = xac_suat(eta, buoc)
        f = -np.log(p[np.arange(len(x)), x]).sum() + 0.5 * v @ v
        du = x - p @ np.arange(so_muc)
        g = v.copy()
        g[:n] -= np.bincount(i, du, n)
        g[n:n + so_gk] += np.bincount(j, du, so_gk)
        g[n + so_gk:m] += np.bincount(c, du, so_tc)
        g[m:] += dem_vuot - p[:, ::-1].cumsum(axis=1)[:, ::-1][:, 1:].sum(axis=0)
        return f, g

    r = minimize(muc_tieu, np.zeros(m + so_muc - 1), jac=True, method="L-BFGS-B")
    if not r.success:
        raise RuntimeError(f"không hội tụ: {r.message}")
    kq = {"ho_so": r.x[:n], "nghiem": r.x[n:n + so_gk], "kho": r.x[n + so_gk:m]}
    if sai_so:
        h = 1e-4
        H = np.array([(muc_tieu(r.x + h * e)[1] - muc_tieu(r.x - h * e)[1]) / (2 * h) for e in np.eye(len(r.x))])
        V = np.linalg.inv((H + H.T) / 2)
        # Sai số của độ nghiêm so với trung bình hội đồng, không phải so với gốc tùy ý của thang.
        C = np.eye(so_gk) - 1 / so_gk
        kq["sai_so_nghiem"] = np.sqrt(np.diag(C @ V[n:n + so_gk, n:n + so_gk] @ C.T))
    return kq
