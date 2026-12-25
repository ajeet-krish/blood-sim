#include <metal_stdlib>
using namespace metal;

struct LbmParams {
    uint nx;
    uint ny;
    uint nz;
    float omega;
};

constant int CX[19] = { 0, 1, -1, 0, 0, 0, 0, 1, -1, 1, -1, 1, -1, 1, -1, 0, 0, 0, 0 };
constant int CY[19] = { 0, 0, 0, 1, -1, 0, 0, 1, -1, -1, 1, 0, 0, 0, 0, 1, -1, 1, -1 };
constant int CZ[19] = { 0, 0, 0, 0, 0, 1, -1, 0, 0, 0, 0, 1, -1, -1, 1, 1, -1, -1, 1 };
constant uint OPP[19] = { 0, 2, 1, 4, 3, 6, 5, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, 18, 17 };
constant float W[19] = {
    1.0f / 3.0f,
    1.0f / 18.0f, 1.0f / 18.0f, 1.0f / 18.0f, 1.0f / 18.0f, 1.0f / 18.0f, 1.0f / 18.0f,
    1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f,
    1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f,
    1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f, 1.0f / 36.0f
};

inline uint wrap_u(int i, int d, uint n) {
    int s = (i + d) % int(n);
    return uint(s < 0 ? s + int(n) : s);
}

kernel void lbm_d3q19_step(
    device const float *f_in [[buffer(0)]],
    device float *f_out [[buffer(1)]],
    device const uchar *solid [[buffer(2)]],
    device float *macro_out [[buffer(3)]],
    constant LbmParams &p [[buffer(4)]],
    uint3 gid [[thread_position_in_grid]]
) {
    if (gid.x >= p.nx || gid.y >= p.ny || gid.z >= p.nz) return;
    uint cid = gid.x + p.nx * (gid.y + p.ny * gid.z);
    if (solid[cid] != 0) return;

    uint base = cid * 19u;
    float r = 0.0f;
    float mx = 0.0f;
    float my = 0.0f;
    float mz = 0.0f;
    for (uint q = 0u; q < 19u; ++q) {
        float fq = f_in[base + q];
        r += fq;
        mx += float(CX[q]) * fq;
        my += float(CY[q]) * fq;
        mz += float(CZ[q]) * fq;
    }
    float inv_r = r > 0.0f ? (1.0f / r) : 0.0f;
    float vx = mx * inv_r;
    float vy = my * inv_r;
    float vz = mz * inv_r;

    uint mbase = cid * 4u;
    macro_out[mbase + 0u] = r;
    macro_out[mbase + 1u] = vx;
    macro_out[mbase + 2u] = vy;
    macro_out[mbase + 3u] = vz;

    float u2 = vx * vx + vy * vy + vz * vz;
    for (uint q = 0u; q < 19u; ++q) {
        float cu = float(CX[q]) * vx + float(CY[q]) * vy + float(CZ[q]) * vz;
        float feq = W[q] * r * (1.0f + 3.0f * cu + 4.5f * cu * cu - 1.5f * u2);
        float f_post = f_in[base + q] + p.omega * (feq - f_in[base + q]);

        uint ni = wrap_u(int(gid.x), CX[q], p.nx);
        uint nj = wrap_u(int(gid.y), CY[q], p.ny);
        uint nk = wrap_u(int(gid.z), CZ[q], p.nz);
        uint nid = ni + p.nx * (nj + p.ny * nk);
        if (solid[nid] != 0) {
            f_out[base + OPP[q]] = f_post;
        } else {
            f_out[nid * 19u + q] = f_post;
        }
    }
}


struct LbmSoaParams {
    uint nx;
    uint ny;
    uint nz;
    uint n_cells;
    float omega;
    float c_smag;
};

// Coalesced Structure-of-Arrays (SoA) D3Q19 WMLES kernel: f[q * n_cells + cid]
// with Smagorinsky subgrid eddy viscosity and bounce-back obstacle support.
kernel void lbm_d3q19_soa_step(
    device const float *f_in [[buffer(0)]],
    device float *f_out [[buffer(1)]],
    device const uchar *solid [[buffer(2)]],
    device float *macro_out [[buffer(3)]],
    constant LbmSoaParams &p [[buffer(4)]],
    uint3 gid [[thread_position_in_grid]]
) {
    if (gid.x >= p.nx || gid.y >= p.ny || gid.z >= p.nz) return;
    uint cid = gid.x + p.nx * (gid.y + p.ny * gid.z);
    uint stride = p.n_cells;
    if (solid[cid] != 0) return;

    float r = 0.0f;
    float mx = 0.0f;
    float my = 0.0f;
    float mz = 0.0f;
    float f_loc[19];
    for (uint q = 0u; q < 19u; ++q) {
        float fq = f_in[q * stride + cid];
        f_loc[q] = fq;
        r += fq;
        mx += float(CX[q]) * fq;
        my += float(CY[q]) * fq;
        mz += float(CZ[q]) * fq;
    }
    float inv_r = r > 0.0f ? (1.0f / r) : 0.0f;
    float vx = mx * inv_r;
    float vy = my * inv_r;
    float vz = mz * inv_r;

    uint mbase = cid * 4u;
    macro_out[mbase + 0u] = r;
    macro_out[mbase + 1u] = vx;
    macro_out[mbase + 2u] = vy;
    macro_out[mbase + 3u] = vz;

    // Non-equilibrium stress tensor magnitude for Smagorinsky WMLES
    float u2 = vx * vx + vy * vy + vz * vz;
    float pi_xx = 0.0f, pi_yy = 0.0f, pi_zz = 0.0f;
    float pi_xy = 0.0f, pi_yz = 0.0f, pi_xz = 0.0f;
    float feq_arr[19];
    for (uint q = 0u; q < 19u; ++q) {
        float cu = float(CX[q]) * vx + float(CY[q]) * vy + float(CZ[q]) * vz;
        float feq = W[q] * r * (1.0f + 3.0f * cu + 4.5f * cu * cu - 1.5f * u2);
        feq_arr[q] = feq;
        float fneq = f_loc[q] - feq;
        pi_xx += float(CX[q] * CX[q]) * fneq;
        pi_yy += float(CY[q] * CY[q]) * fneq;
        pi_zz += float(CZ[q] * CZ[q]) * fneq;
        pi_xy += float(CX[q] * CY[q]) * fneq;
        pi_yz += float(CY[q] * CZ[q]) * fneq;
        pi_xz += float(CX[q] * CZ[q]) * fneq;
    }
    float q_norm = sqrt(pi_xx * pi_xx + pi_yy * pi_yy + pi_zz * pi_zz + 2.0f * (pi_xy * pi_xy + pi_yz * pi_yz + pi_xz * pi_xz));
    float tau0 = 1.0f / p.omega;
    float tau_eff = 0.5f * (tau0 + sqrt(tau0 * tau0 + 18.0f * p.c_smag * p.c_smag * q_norm * inv_r));
    float omega_eff = 1.0f / tau_eff;

    for (uint q = 0u; q < 19u; ++q) {
        float f_post = f_loc[q] + omega_eff * (feq_arr[q] - f_loc[q]);
        uint ni = wrap_u(int(gid.x), CX[q], p.nx);
        uint nj = wrap_u(int(gid.y), CY[q], p.ny);
        uint nk = wrap_u(int(gid.z), CZ[q], p.nz);
        uint nid = ni + p.nx * (nj + p.ny * nk);
        if (solid[nid] != 0) {
            f_out[OPP[q] * stride + cid] = f_post;
        } else {
            f_out[q * stride + nid] = f_post;
        }
    }
}
