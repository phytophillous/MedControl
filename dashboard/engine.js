// Exact expectation engine. A port of src/medcontrol/theory.py; tests compare the two.
(function (root) {
  const TABLES = {
    A_none: [-1, -1, -1, -1], B_random: [0, 0, 0, 0], D_local: [0, 0, 1, 1],
    E_second: [0, 1, 0, 1], F_pooled: [0, 1, 1, 1], G_priority: [0, 1, 2, 3],
  };
  const PROTOCOLS = [...Object.keys(TABLES), "oracle"];

  function comb(n, k) {
    if (k < 0 || k > n) return 0;
    let r = 1;
    for (let i = 1; i <= k; i++) r = (r * (n - k + i)) / i;
    return r;
  }
  const hyper = (x, total, good, draws) =>
    draws > total ? 0 : (comb(good, x) * comb(total - good, draws - x)) / comb(total, draws);

  function select(groups, table, budget) {
    const out = groups.map(() => 0);
    let left = budget;
    const levels = [...new Set(groups.filter((g) => g.n > 0).map((g) => table[g.cell]))]
      .filter((v) => v >= 0).sort((a, b) => b - a);
    for (const level of levels) {
      const size = groups.reduce((t, g) => t + (table[g.cell] === level ? g.n : 0), 0);
      const take = Math.min(left, size);
      groups.forEach((g, i) => { if (table[g.cell] === level) out[i] = (take * g.n) / size; });
      left -= take;
      if (left <= 0) break;
    }
    return out;
  }

  // c: n, n_local, n_inherited, n_monitor, overlap, s_local, s_inherited, f, family
  function exact(c, protocol, budget) {
    const nl = c.n_local, ni = c.n_inherited, W = nl + ni;
    const r = { corrected: 0, induced: 0, reviews: 0, wrongReviewed: 0, joint: 0, alerts: 0, falseAlerts: 0, local: 0, inherited: 0 };
    const rest = c.n_monitor - c.overlap;
    for (let x = 0; x <= Math.min(nl, rest); x++) {
      const p = hyper(x, c.n - ni, nl, rest);
      if (!p) continue;
      const h = c.overlap, distinct = c.family === "mismatch", hi = distinct ? 0 : h, hl = distinct ? 0 : x;
      const flagged = rest - x;
      const g = [
        { cell: 3, n: nl - hl }, { cell: 2, n: hl }, { cell: 1, n: ni - hi }, { cell: 0, n: hi },
        { cell: 1, n: flagged }, { cell: 0, n: c.n - W - flagged },
      ];
      r.joint += p * (h + x);
      r.alerts += p * (nl + ni - hi + flagged);
      r.falseAlerts += p * flagged;
      let loc, inh, clean;
      if (protocol === "oracle") {
        const take = Math.min(budget, W);
        loc = W ? (take * nl) / W : 0; inh = W ? (take * ni) / W : 0; clean = 0;
      } else {
        const s = select(g, TABLES[protocol], budget);
        loc = s[0] + s[1]; inh = s[2] + s[3]; clean = s[4] + s[5];
      }
      r.corrected += p * (loc * c.s_local + inh * c.s_inherited);
      r.induced += p * clean * c.f;
      r.wrongReviewed += p * (loc + inh);
      r.reviews += p * (loc + inh + clean);
      r.local += p * loc; r.inherited += p * inh;
    }
    r.initial = W;
    r.residual = W - r.corrected + r.induced;
    r.residualRisk = r.residual / c.n;
    r.escapeLocal = nl - r.local * c.s_local;
    r.escapeInherited = ni - r.inherited * c.s_inherited;
    return r;
  }

  function overlapRange(c) {
    const pool = c.n - c.n_inherited;
    return [Math.max(0, c.n_monitor - pool), Math.min(c.n_inherited, c.n_monitor)];
  }
  function phi(a, b, j) {
    const d = Math.sqrt(a * (1 - a) * b * (1 - b));
    return d > 0 ? (j - a * b) / d : NaN;
  }
  const api = { TABLES, PROTOCOLS, exact, overlapRange, phi };
  if (typeof module !== "undefined") module.exports = api;
  root.MedEngine = api;
})(typeof window === "undefined" ? globalThis : window);
