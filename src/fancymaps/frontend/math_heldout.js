/* Held-out fit beyond a control, the arithmetic of pycensus.stats.controlled (and .folds). One self-contained function, so a worker can run it too. */
(function (root) {
  'use strict';
  /** Weighted least squares, splines, blocks and held-out folds. */
  function numbers() {
    const FOLDS = 5, MIN_ROWS = 300, MAX_ROWS = 60000, MIN_GROUPS = 8, GOOD_GROUPS = 120, ALPHA = 1e-3;
    const mean = (x, w) => { let s = 0, t = 0; for (let i = 0; i < x.length; i++) { s += w[i] * x[i]; t += w[i]; } return s / t; };
    const standardise = (x, w) => {
      const m = mean(x, w), sd = Math.sqrt(mean(x.map((v) => (v - m) ** 2), w));
      return x.map((v) => (v - m) / sd);
    };
    /** Cubic B-spline basis with knots at quantiles, constant beyond the ends, last column dropped: a list of nk + 1 columns. */
    const spline = (x, nk) => {
      const n = x.length, sorted = Float64Array.from(x).sort(), kn = [];
      for (let i = 0; i < nk; i++) {
        const q = (i / (nk - 1)) * (n - 1), lo = Math.floor(q);
        kn.push(sorted[lo] + (sorted[Math.min(n - 1, lo + 1)] - sorted[lo]) * (q - lo));
      }
      const d0 = kn[1] - kn[0], d1 = kn[nk - 1] - kn[nk - 2];
      const t = [kn[0] - 3 * d0, kn[0] - 2 * d0, kn[0] - d0, ...kn, kn[nk - 1] + d1, kn[nk - 1] + 2 * d1, kn[nk - 1] + 3 * d1];
      const cols = Array.from({ length: nk + 1 }, () => new Float64Array(n)), basis = [0, 0, 0, 0], left = [0, 0, 0, 0], right = [0, 0, 0, 0];
      for (let r = 0; r < n; r++) {
        const v = Math.min(kn[nk - 1], Math.max(kn[0], x[r]));
        let i = 3;
        while (i < nk + 1 && v >= t[i + 1]) i++;
        while (i > 3 && t[i] === t[i + 1]) i--;
        basis[0] = 1;
        for (let j = 1; j <= 3; j++) {
          left[j] = v - t[i + 1 - j]; right[j] = t[i + j] - v;
          let saved = 0;
          for (let k = 0; k < j; k++) {
            const tmp = basis[k] / (right[k + 1] + left[j - k]);
            basis[k] = saved + right[k + 1] * tmp; saved = left[j - k] * tmp;
          }
          basis[j] = saved;
        }
        for (let k = 0; k < 4; k++) if (i - 3 + k <= nk) cols[i - 3 + k][r] = basis[k];
      }
      return cols;
    };
    /** Solves a symmetric positive system (Cholesky); a column without information gets 0. */
    const solve = (A, b) => {
      const n = b.length, L = Array.from({ length: n }, () => new Float64Array(n)), y = new Float64Array(n), x = new Float64Array(n);
      for (let i = 0; i < n; i++) {
        for (let j = 0; j <= i; j++) {
          let s = A[i][j];
          for (let k = 0; k < j; k++) s -= L[i][k] * L[j][k];
          if (i === j) L[i][i] = s > 1e-9 * Math.abs(A[i][i]) + 1e-12 ? Math.sqrt(s) : 0;
          else L[i][j] = L[j][j] ? s / L[j][j] : 0;
        }
      }
      for (let i = 0; i < n; i++) {
        let s = b[i];
        for (let k = 0; k < i; k++) s -= L[i][k] * y[k];
        y[i] = L[i][i] ? s / L[i][i] : 0;
      }
      for (let i = n - 1; i >= 0; i--) {
        let s = y[i];
        for (let k = i + 1; k < n; k++) s -= L[k][i] * x[k];
        x[i] = L[i][i] ? s / L[i][i] : 0;
      }
      return x;
    };
    /** Weighted means and centred cross products of columns over some rows. */
    const moments = (cols, w, rows) => {
      const p = cols.length, m = new Float64Array(p), C = Array.from({ length: p }, () => new Float64Array(p)), d = new Float64Array(p);
      let sw = 0;
      for (const i of rows) { sw += w[i]; for (let a = 0; a < p; a++) m[a] += w[i] * cols[a][i]; }
      for (let a = 0; a < p; a++) m[a] /= sw;
      for (const i of rows) {
        for (let a = 0; a < p; a++) d[a] = cols[a][i] - m[a];
        for (let a = 0; a < p; a++) { const wd = w[i] * d[a]; for (let b = a; b < p; b++) C[a][b] += wd * d[b]; }
      }
      for (let a = 0; a < p; a++) for (let b = 0; b < a; b++) C[a][b] = C[b][a];
      return { m, C };
    };
    /** Ridge coefficients of y on the columns over some rows: {b, at(i) -> prediction}. */
    const ridge = (cols, y, w, rows, alpha) => {
      const p = cols.length, { m, C } = moments([...cols, y], w, rows);
      const A = C.slice(0, p).map((row, a) => { const r = Array.from(row.subarray(0, p)); r[a] += alpha; return r; });
      const b = solve(A, C.slice(0, p).map((row) => row[p]));
      return { b, at: (i) => { let s = m[p]; for (let a = 0; a < p; a++) s += (cols[a][i] - m[a]) * b[a]; return s; } };
    };
    /** Fold of each row: whole blocks, biggest first into the lightest fold (ties: first seen). */
    const foldOf = (groups) => {
      const count = new Map();
      for (const g of groups) count.set(g, (count.get(g) || 0) + 1);
      const load = new Array(FOLDS).fill(0), of = new Map();
      for (const [g, c] of Array.from(count).sort((a, b) => b[1] - a[1])) {   // stable: ties keep the order first seen
        const k = load.indexOf(Math.min(...load));
        of.set(g, k); load[k] += c;
      }
      return groups.map((g) => of.get(g));
    };
    /** Weighted R2 of ridge fits predicted on folds not used for fitting. */
    const heldout = (cols, y, w, fold) => {
      const k = Math.max(...fold) + 1, pred = new Float64Array(y.length);
      for (let f = 0; f < k; f++) {
        const train = [], test = [];
        let lo = Infinity, hi = -Infinity;
        fold.forEach((v, i) => { if (v === f) test.push(i); else { train.push(i); lo = Math.min(lo, y[i]); hi = Math.max(hi, y[i]); } });
        const fit = ridge(cols, y, w, train, ALPHA);
        for (const i of test) pred[i] = Math.min(hi, Math.max(lo, fit.at(i)));
      }
      const m = mean(y, w);
      let num = 0, den = 0;
      for (let i = 0; i < y.length; i++) { num += w[i] * (y[i] - pred[i]) ** 2; den += w[i] * (y[i] - m) ** 2; }
      return 1 - num / den;
    };
    /** What is left of v after a weighted least squares fit on the columns. */
    const residual = (cols, v, w) => {
      if (!cols.length) { const m = mean(v, w); return v.map((x) => x - m); }
      const rows = Array.from(v.keys()), fit = ridge(cols, v, w, rows, 1e-10);
      return v.map((x, i) => x - fit.at(i));
    };
    const slope = (z, y, w) => {
      let a = 0, b = 0;
      for (let i = 0; i < z.length; i++) { a += w[i] * z[i] * y[i]; b += w[i] * z[i] * z[i]; }
      return a / Math.max(b, 1e-12);
    };
    const parent = (hex, res) => {
      const v = BigInt('0x' + hex);
      return ((v & ~(0xFn << 52n)) | (BigInt(res) << 52n) | ((1n << BigInt((15 - res) * 3)) - 1n)).toString(16);
    };
    /** Block of each H3 cell: its parent at the coarsest resolution (4 up) with enough blocks; null when none. */
    const spatialGroups = (cells) => {
      const base = Number((BigInt('0x' + cells[0]) >> 52n) & 0xFn);
      let best = null;
      for (let res = Math.min(4, base); res < base; res++) {
        const par = cells.map((c) => parent(c, res)), count = new Map();
        for (const p of par) count.set(p, (count.get(p) || 0) + 1);
        if (count.size < MIN_GROUPS) continue;
        best = par;
        if (count.size >= GOOD_GROUPS && Math.max(...count.values()) / par.length <= 0.3) break;
      }
      return best;
    };
    const plainCorr = (a, b) => {
      const rows = [];
      for (let i = 0; i < a.length; i++) if (a[i] === a[i] && b[i] === b[i]) rows.push(i);
      if (rows.length < MIN_ROWS) return 0;
      const { C } = moments([a, b], new Float64Array(a.length).fill(1), rows);
      return C[0][0] > 0 && C[1][1] > 0 ? C[0][1] / Math.sqrt(C[0][0] * C[1][1]) : 0;
    };
    return { FOLDS, MIN_ROWS, MAX_ROWS, mean, standardise, spline, foldOf, heldout, residual, slope, spatialGroups, plainCorr };
  }
  /** The study on top of numbers(): pycensus.stats.controlled. */
  function study(N) {
    const { MIN_ROWS, MAX_ROWS, mean, standardise, spline, foldOf, heldout, residual, slope, spatialGroups, plainCorr } = N;
    const SAME_R = 0.995;
    /** One variable: {row, values} or null. */
    const variable = (study, name, x) => {
      const n = study.y.length, filled = new Float64Array(n);
      let fin = 0, sw = 0, sx = 0, have = 0, total = 0;
      for (let i = 0; i < n; i++) {
        total += study.w[i];
        if (x[i] === x[i]) { fin++; sw += study.w[i]; sx += study.w[i] * x[i]; have += study.w[i]; }
      }
      if (fin / n < 0.7) return null;
      for (let i = 0; i < n; i++) filled[i] = x[i] === x[i] ? x[i] : sx / sw;
      if (filled.every((v) => v === filled[0])) return null;
      const z = standardise(filled, study.w), sl = slope(residual(study.base, z, study.w), study.rest, study.w);
      const gain = heldout([...study.base, ...spline(filled, 4)], study.y, study.w, study.fold) - study.r2;
      const cover = Math.round((1000 * have) / total) / 1000;
      return { row: { name, gain, slope: sl, influence: study.reference ? sl / study.reference : NaN, n, cover, cover_ok: cover, res_known: false }, values: filled };
    };
    /** R2 with the best five added (missing values already hold the mean). */
    const topFive = (study, rows, values) => {
      const extra = rows.slice(0, 5).flatMap((r) => spline(values[r.name], 4));
      return Math.max(heldout([...study.base, ...extra], study.y, study.w, study.fold), study.r2);
    };
    /**
     * pycensus.stats.controlled.correlation without the local reading.
     * @param {{target, control, weight, variables: object, cells: string[], rows?: number[], top?: number}} inp
     * @param {function(number)=} report progress 0..1
     * @returns {object|null} {n, r2_density, r2_top, reference_slope, variables}
     */
    const controlled = (inp, report) => {
      const { target, control, weight } = inp;
      let rows = (inp.rows || Array.from(target.keys())).filter((i) => isFinite(target[i]) && control[i] > 0 && isFinite(control[i]) && weight[i] > 0);
      if (rows.length > MAX_ROWS) { const step = rows.length / MAX_ROWS; rows = Array.from({ length: MAX_ROWS }, (_, a) => rows[Math.floor(a * step)]); }
      if (rows.length < MIN_ROWS) return null;
      const groups = spatialGroups(rows.map((i) => inp.cells[i]));
      if (!groups) return null;
      const pick = (v) => Float64Array.from(rows, (i) => (v[i] == null ? NaN : v[i]));
      const y = pick(target), w = pick(weight), log = pick(control).map(Math.log), fold = foldOf(groups), base = spline(log, 6);
      const study = { y, w, fold, base, r2: heldout(base, y, w, fold), reference: slope(standardise(log, w), residual([], y, w), w), rest: residual(base, y, w) };
      const found = [], values = {}, names = Object.keys(inp.variables);
      names.forEach((name, k) => {
        const got = variable(study, name, pick(inp.variables[name]));
        if (got) { found.push(got.row); values[name] = got.values; }
        if (report) report((k + 1) / names.length);
      });
      if (!found.length) return null;
      const keep = [];
      for (const row of found.sort((a, b) => b.gain - a.gain)) {
        if (keep.every((other) => Math.abs(plainCorr(values[row.name], values[other.name])) < SAME_R)) keep.push(row);
        if (keep.length >= (inp.top || 12)) break;
      }
      return { n: rows.length, r2_density: study.r2, r2_top: topFive(study, keep, values), reference_slope: study.reference, variables: keep };
    };
    return { controlled, spatialGroups, foldOf, heldout, spline };
  }
  const F = root.FancyMaps = root.FancyMaps || {};
  F.heldout = study(numbers());
  F.heldout.source = '(' + study.toString() + ')((' + numbers.toString() + ')())';   // an expression a worker can evaluate
})(typeof window !== 'undefined' ? window : globalThis);
