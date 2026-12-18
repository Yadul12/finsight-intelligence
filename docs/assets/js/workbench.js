/* FinSight Static Analytical Workbench — Client-Side Engine */
(() => {
  'use strict';

  const state = {
    data: {},
    filters: { startMonth: '', endMonth: '', segment: 'ALL', region: 'ALL', catgroup: 'ALL' },
    retentionMode: 'segment',
    charts: {},
    tableSorts: {},
    activeTab: 'overview',
  };

  const COLORS = {
    teal: '#14b8a6',
    sky: '#38bdf8',
    violet: '#8b5cf6',
    amber: '#f59e0b',
    rose: '#fb7185',
    emerald: '#10b981',
    slate: '#64748b',
  };

  const fmtInt = (v) => (v == null || isNaN(v) ? '0' : Math.round(v).toLocaleString('en-US'));
  const fmtPct = (v, d = 2) => (v == null || isNaN(v) ? '0.00%' : `${Number(v).toFixed(d)}%`);
  const fmtUsdCompact = (v) => {
    if (v == null || isNaN(v)) return '$0';
    const abs = Math.abs(v), sign = v < 0 ? '-' : '';
    if (abs >= 1e9) return `${sign}$${(abs / 1e9).toFixed(2)}B`;
    if (abs >= 1e6) return `${sign}$${(abs / 1e6).toFixed(2)}M`;
    if (abs >= 1e3) return `${sign}$${(abs / 1e3).toFixed(1)}K`;
    return `${sign}$${abs.toFixed(2)}`;
  };
  const fmtUsdFull = (v) =>
    v == null || isNaN(v)
      ? '$0.00'
      : (v < 0 ? '-' : '') + '$' + Math.abs(Number(v)).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

  const esc = (s) =>
    String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  Chart.defaults.color = '#94a3b8';
  Chart.defaults.borderColor = 'rgba(148, 163, 184, 0.12)';
  Chart.defaults.font.family = "'Inter', system-ui, sans-serif";
  Chart.defaults.font.size = 11;

  function renderChart(id, config) {
    const canvas = document.getElementById(id);
    if (!canvas) return;
    if (state.charts[id]) state.charts[id].destroy();
    state.charts[id] = new Chart(canvas.getContext('2d'), config);
  }

  async function loadAllData() {
    const files = ['metadata', 'overview', 'trends', 'segments', 'deep_dive', 'insights'];
    const loaded = await Promise.all(
      files.map((f) =>
        fetch(`./data/${f}.json`).then((r) => {
          if (!r.ok) throw new Error(`Failed to load ./data/${f}.json (${r.status})`);
          return r.json();
        })
      )
    );
    files.forEach((f, i) => { state.data[f] = loaded[i]; });
  }

  function populateFilters() {
    const f = state.data.metadata.filters;
    const s = document.getElementById('flt-start-month');
    const e = document.getElementById('flt-end-month');
    s.innerHTML = f.months.map((m) => `<option value="${m}">${m}</option>`).join('');
    e.innerHTML = f.months.map((m) => `<option value="${m}">${m}</option>`).join('');
    s.value = f.months[0];
    e.value = f.months[f.months.length - 1];
    state.filters.startMonth = f.months[0];
    state.filters.endMonth = f.months[f.months.length - 1];

    const fill = (id, list, allLbl) => {
      const el = document.getElementById(id);
      el.innerHTML = `<option value="ALL">${allLbl}</option>` + list.map((v) => `<option value="${esc(v)}">${esc(v)}</option>`).join('');
      el.value = 'ALL';
    };
    fill('flt-segment', f.segments, 'All Segments (5)');
    fill('flt-region', f.regions, 'All Regions (4)');
    fill('flt-catgroup', f.category_groups, 'All Expenditure Types (3)');
  }

  function filterCubes() {
    const { startMonth, endMonth, segment, region, catgroup } = state.filters;
    const incRows = state.data.overview.inc_cube.filter((r) => {
      if (r.m < startMonth || r.m > endMonth) return false;
      if (segment !== 'ALL' && r.s !== segment) return false;
      if (region !== 'ALL' && r.r !== region) return false;
      return true;
    });
    const spendRows = state.data.overview.spend_cube.filter((r) => {
      if (r.m < startMonth || r.m > endMonth) return false;
      if (segment !== 'ALL' && r.s !== segment) return false;
      if (region !== 'ALL' && r.r !== region) return false;
      if (catgroup !== 'ALL' && r.cg !== catgroup) return false;
      return true;
    });
    return { incRows, spendRows };
  }

  function aggregateKPIs(incRows, spendRows) {
    let totalInc = 0, budSum = 0, budSpend = 0, utilSum = 0, utilCnt = 0;
    const macByMonth = new Map();
    for (const r of incRows) {
      totalInc += r.inc;
      budSum += r.bud_sum;
      budSpend += r.bud_spend;
      utilSum += r.util_sum;
      utilCnt += r.util_cnt;
      macByMonth.set(r.m, (macByMonth.get(r.m) || 0) + r.mac);
    }

    let txns = 0, totalExp = 0;
    for (const r of spendRows) {
      txns += r.txns;
      totalExp += r.spend;
    }

    const netSavings = totalInc - totalExp;
    const savingsRate = totalInc > 0 ? (netSavings / totalInc) * 100 : 0;
    const avgBudgetUtil = utilCnt > 0 ? utilSum / utilCnt : 0;
    const weightedBudgetUtil = budSum > 0 ? (budSpend / budSum) * 100 : 0;
    const macVals = Array.from(macByMonth.values());
    const avgMac = macVals.length > 0 ? macVals.reduce((a, b) => a + b, 0) / macVals.length : 0;
    const base = state.data.overview.baseline_kpis;

    return {
      total_income: totalInc,
      total_expenditure: totalExp,
      total_savings: netSavings,
      savings_rate_pct: savingsRate,
      total_transactions: txns,
      avg_transaction_value: txns > 0 ? totalExp / txns : 0,
      avg_monthly_active_customers: avgMac,
      avg_budget_utilisation_pct: avgBudgetUtil,
      weighted_budget_utilisation_pct: weightedBudgetUtil,
      m1_customer_retention_pct: base.m1_customer_retention_pct,
    };
  }

  function renderKPIStrip(k) {
    const cards = [
      { key: 'total_income', label: 'Total Net Income', val: fmtUsdCompact(k.total_income), sub: `Registered base: 10,000 customers`, cls: 'good' },
      { key: 'total_expenditure', label: 'Total Expenditure', val: fmtUsdCompact(k.total_expenditure), sub: `${fmtInt(k.total_transactions)} txns • Avg ${fmtUsdFull(k.avg_transaction_value)}`, cls: '' },
      { key: 'net_savings', label: 'Net Savings', val: fmtUsdCompact(k.total_savings), sub: state.filters.catgroup === 'ALL' ? `Net Income minus Expenditure` : `Income minus ${state.filters.catgroup}`, cls: k.total_savings >= 0 ? 'good' : 'bad' },
      { key: 'savings_rate', label: 'Portfolio Savings Rate', val: fmtPct(k.savings_rate_pct), sub: `Target benchmark: 18%–25%`, cls: k.savings_rate_pct >= 15 ? 'good' : k.savings_rate_pct >= 0 ? 'warn' : 'bad' },
      { key: 'avg_mac', label: 'Avg Monthly Active Users', val: fmtInt(k.avg_monthly_active_customers), sub: `Monthly active customer average`, cls: '' },
      { key: 'budget_util', label: 'Avg Budget Utilisation', val: fmtPct(k.avg_budget_utilisation_pct), sub: `Weighted: ${fmtPct(k.weighted_budget_utilisation_pct)}`, cls: k.avg_budget_utilisation_pct > 100 ? 'warn' : 'good' },
      { key: 'm1_retention', label: 'M1 Cohort Retention', val: fmtPct(k.m1_customer_retention_pct), sub: `2025 Jan–Nov cohorts baseline`, cls: '' },
    ];

    document.getElementById('kpi-strip').innerHTML = cards
      .map(
        (c) => `
      <div class="kpi-card">
        <div class="kpi-top">
          <span class="kpi-label">${esc(c.label)}</span>
          <button class="kpi-help" data-metric="${esc(c.key)}" title="Metric definition" type="button">?</button>
        </div>
        <div class="kpi-value">${esc(c.val)}</div>
        <div class="kpi-sub ${c.cls}">${esc(c.sub)}</div>
      </div>`
      )
      .join('');

    document.getElementById('active-slice-badge').textContent = `${fmtInt(k.total_transactions)} txns • ${fmtUsdCompact(k.total_expenditure)}`;
  }

  function renderOverviewCharts(incRows, spendRows) {
    // 1. Monthly Income, Expenditure & Savings Rate
    const mMap = new Map();
    for (const r of incRows) {
      if (!mMap.has(r.m)) mMap.set(r.m, { m: r.m, inc: 0, exp: 0, ess: 0, disc: 0, inv: 0, mac: 0 });
      const g = mMap.get(r.m);
      g.inc += r.inc;
      g.mac += r.mac;
    }
    for (const r of spendRows) {
      if (!mMap.has(r.m)) mMap.set(r.m, { m: r.m, inc: 0, exp: 0, ess: 0, disc: 0, inv: 0, mac: 0 });
      const g = mMap.get(r.m);
      g.exp += r.spend;
      if (r.cg === 'Essential') g.ess += r.spend;
      else if (r.cg === 'Discretionary') g.disc += r.spend;
      else g.inv += r.spend;
    }
    const mList = Array.from(mMap.values()).sort((a, b) => a.m.localeCompare(b.m));

    renderChart('chart-ov-cashflow', {
      type: 'bar',
      data: {
        labels: mList.map((r) => r.m),
        datasets: [
          { label: 'Net Income ($M)', data: mList.map((r) => +(r.inc / 1e6).toFixed(2)), backgroundColor: 'rgba(20, 184, 166, 0.78)', borderRadius: 4, yAxisID: 'y' },
          { label: 'Expenditure ($M)', data: mList.map((r) => +(r.exp / 1e6).toFixed(2)), backgroundColor: 'rgba(56, 189, 248, 0.68)', borderRadius: 4, yAxisID: 'y' },
          {
            type: 'line',
            label: 'Savings Rate (%)',
            data: mList.map((r) => (r.inc > 0 ? +(((r.inc - r.exp) / r.inc) * 100).toFixed(2) : 0)),
            borderColor: COLORS.amber,
            tension: 0.25,
            yAxisID: 'y1',
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        onClick: (_, els) => {
          if (els.length > 0) {
            const m = mList[els[0].index].m;
            state.filters.startMonth = m;
            state.filters.endMonth = m;
            document.getElementById('flt-start-month').value = m;
            document.getElementById('flt-end-month').value = m;
            refreshAll();
          }
        },
        scales: {
          y: { title: { display: true, text: 'Amount ($M)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Savings Rate (%)' } },
        },
      },
    });

    // 2. Segment Financial Discipline (from filtered cubes!)
    const sMap = new Map();
    for (const r of incRows) {
      if (!sMap.has(r.s)) sMap.set(r.s, { seg: r.s, inc: 0, exp: 0, utilSum: 0, utilCnt: 0 });
      const g = sMap.get(r.s);
      g.inc += r.inc;
      g.utilSum += r.util_sum;
      g.utilCnt += r.util_cnt;
    }
    for (const r of spendRows) {
      if (!sMap.has(r.s)) sMap.set(r.s, { seg: r.s, inc: 0, exp: 0, utilSum: 0, utilCnt: 0 });
      sMap.get(r.s).exp += r.spend;
    }
    const sList = Array.from(sMap.values())
      .map((g) => ({
        ...g,
        sr: g.inc > 0 ? ((g.inc - g.exp) / g.inc) * 100 : 0,
        util: g.utilCnt > 0 ? g.utilSum / g.utilCnt : 0,
      }))
      .sort((a, b) => b.sr - a.sr);

    renderChart('chart-ov-segments', {
      type: 'bar',
      data: {
        labels: sList.map((r) => r.seg),
        datasets: [
          { label: 'Savings Rate (%)', data: sList.map((r) => +r.sr.toFixed(2)), backgroundColor: sList.map((r) => (r.sr >= 0 ? COLORS.teal : COLORS.rose)), yAxisID: 'y' },
          { type: 'line', label: 'Budget Utilisation (%)', data: sList.map((r) => +r.util.toFixed(1)), borderColor: COLORS.amber, yAxisID: 'y1' },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        onClick: (_, els) => {
          if (els.length > 0) {
            const seg = sList[els[0].index].seg;
            state.filters.segment = state.filters.segment === seg ? 'ALL' : seg;
            document.getElementById('flt-segment').value = state.filters.segment;
            refreshAll();
          }
        },
        scales: {
          y: { title: { display: true, text: 'Savings Rate (%)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Budget Util (%)' } },
        },
      },
    });

    // 3. Expenditure Type Stacked
    renderChart('chart-ov-exptype', {
      type: 'bar',
      data: {
        labels: mList.map((r) => r.m),
        datasets: [
          { label: 'Essential ($M)', data: mList.map((r) => +(r.ess / 1e6).toFixed(2)), backgroundColor: COLORS.sky, stack: 's' },
          { label: 'Discretionary ($M)', data: mList.map((r) => +(r.disc / 1e6).toFixed(2)), backgroundColor: COLORS.amber, stack: 's' },
          { label: 'Investment ($M)', data: mList.map((r) => +(r.inv / 1e6).toFixed(2)), backgroundColor: COLORS.emerald, stack: 's' },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { x: { stacked: true }, y: { stacked: true, title: { display: true, text: 'Spend ($M)' } } } },
    });

    // 4. Monthly Active Customers & Regional Spend
    renderChart('chart-ov-mac', {
      type: 'line',
      data: {
        labels: mList.map((r) => r.m),
        datasets: [
          { label: 'Monthly Active Customers', data: mList.map((r) => r.mac), borderColor: COLORS.violet, backgroundColor: 'rgba(139, 92, 246, 0.18)', fill: true, tension: 0.25 },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'Active Customers' } } } },
    });
  }

  function renderIncomeExpenseTab() {
    const segs = state.data.segments;
    const tr = state.data.trends.monthly_series;

    renderChart('chart-ie-income', {
      type: 'bar',
      data: {
        labels: segs.income_sources.map((r) => r.income_source),
        datasets: [
          { label: 'Net Income ($M)', data: segs.income_sources.map((r) => +(r.net_income / 1e6).toFixed(2)), backgroundColor: COLORS.teal },
          { label: 'Tax Deducted ($M)', data: segs.income_sources.map((r) => +(r.tax_deducted / 1e6).toFixed(2)), backgroundColor: 'rgba(148, 163, 184, 0.45)' },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { x: { stacked: true }, y: { stacked: true, title: { display: true, text: 'Amount ($M)' } } } },
    });

    const cats = segs.categories;
    state.currentCategoryRows = cats;
    renderChart('chart-ie-categories', {
      type: 'bar',
      data: {
        labels: cats.map((r) => r.category_name),
        datasets: [
          { label: 'Total Spend ($M)', data: cats.map((r) => +(r.total_spend / 1e6).toFixed(2)), backgroundColor: COLORS.sky, yAxisID: 'y' },
          { type: 'line', label: 'Cumulative Share (%)', data: cats.map((r) => r.cum_share_pct), borderColor: COLORS.amber, yAxisID: 'y1' },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Spend ($M)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, max: 100, title: { display: true, text: 'Cumulative %' } },
        },
      },
    });

    const pm = segs.payment_methods;
    renderChart('chart-ie-rails', {
      type: 'bar',
      data: {
        labels: pm.map((r) => r.payment_method),
        datasets: [
          { label: 'Total Spend ($M)', data: pm.map((r) => +(r.total_spend / 1e6).toFixed(2)), backgroundColor: COLORS.violet, yAxisID: 'y' },
          { type: 'line', label: 'Discretionary Share (%)', data: pm.map((r) => r.discretionary_share_pct), borderColor: COLORS.rose, yAxisID: 'y1' },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Spend ($M)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, max: 100, title: { display: true, text: 'Discretionary %' } },
        },
      },
    });

    renderChart('chart-ie-ytd', {
      type: 'line',
      data: {
        labels: tr.map((r) => r.month_label),
        datasets: [
          { label: 'YTD Net Income ($M)', data: tr.map((r) => +(r.ytd_income / 1e6).toFixed(2)), borderColor: COLORS.teal, tension: 0.25 },
          { label: 'YTD Expenditure ($M)', data: tr.map((r) => +(r.ytd_spend / 1e6).toFixed(2)), borderColor: COLORS.sky, tension: 0.25 },
          { label: 'YTD Net Savings ($M)', data: tr.map((r) => +(r.ytd_savings / 1e6).toFixed(2)), borderColor: COLORS.amber, tension: 0.25 },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'Cumulative ($M)' } } } },
    });

    renderSortableTable(
      'table-categories',
      [
        { key: 'category_name', label: 'Expense Category' },
        { key: 'category_group', label: 'Type' },
        { key: 'txns', label: 'Txns', num: true, fmt: fmtInt },
        { key: 'total_spend', label: 'Total Spend', num: true, fmt: fmtUsdCompact },
        { key: 'spend_share_pct', label: 'Spend Share %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'cum_share_pct', label: 'Cum. Pareto %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'weekend_txn_share_pct', label: 'Weekend Share %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'weekend_index', label: 'Wknd Index', num: true, fmt: (v) => `${Number(v).toFixed(2)}×` },
      ],
      cats,
      'search-cat-table'
    );
  }

  function renderBehaviourTab() {
    const segs = state.data.segments;
    const dd = state.data.deep_dive;

    const cats = [...segs.categories].sort((a, b) => b.weekend_txn_share_pct - a.weekend_txn_share_pct);
    renderChart('chart-beh-weekend', {
      type: 'bar',
      data: {
        labels: cats.map((r) => r.category_name),
        datasets: [
          { label: 'Weekend Txn Share (%)', data: cats.map((r) => r.weekend_txn_share_pct), backgroundColor: cats.map((r) => (r.weekend_txn_share_pct > 40 ? COLORS.amber : COLORS.sky)) },
          { type: 'line', label: 'Calendar Baseline (28.57%)', data: cats.map(() => 28.57), borderColor: COLORS.rose, borderDash: [5, 5], pointRadius: 0 },
        ],
      },
      options: { indexAxis: 'y', responsive: true, maintainAspectRatio: false },
    });

    // PCA Scatter
    const pca = dd.kmeans_pca;
    document.getElementById('pca-subtitle').textContent = `Optimal k=${pca.best_k} clusters • PCA explained variance: ${pca.pca_explained_variance[0]}% + ${pca.pca_explained_variance[1]}%`;
    const clusterNames = [...new Set(pca.scatter_sample.map((p) => p.cluster_label))].sort();
    const pal = [COLORS.teal, COLORS.sky, COLORS.amber, COLORS.rose, COLORS.violet];
    renderChart('chart-beh-pca', {
      type: 'scatter',
      data: {
        datasets: clusterNames.map((cl, idx) => ({
          label: cl,
          data: pca.scatter_sample.filter((p) => p.cluster_label === cl).map((p) => ({ x: p.pca_1, y: p.pca_2 })),
          backgroundColor: pal[idx % pal.length],
          pointRadius: 3,
        })),
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { x: { title: { display: true, text: 'PC1' } }, y: { title: { display: true, text: 'PC2' } } },
      },
    });

    const fa = segs.feature_adoption;
    renderChart('chart-beh-features', {
      type: 'bar',
      data: {
        labels: fa.map((r) => r.group),
        datasets: [
          { label: 'Avg Savings Rate (%)', data: fa.map((r) => r.avg_savings_rate_pct), backgroundColor: COLORS.teal, yAxisID: 'y' },
          { type: 'line', label: 'Avg Active Months', data: fa.map((r) => r.avg_active_months), borderColor: COLORS.amber, yAxisID: 'y1' },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Savings Rate (%)' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Active Months / Yr' } },
        },
      },
    });

    const emp = segs.employment_volatility;
    renderChart('chart-beh-employment', {
      type: 'bar',
      data: {
        labels: emp.map((r) => r.employment_type),
        datasets: [
          { label: 'Mean Income CV (%)', data: emp.map((r) => r.income_cv_pct), backgroundColor: COLORS.violet },
          { label: 'Savings Rate SD (pp)', data: emp.map((r) => r.savings_rate_sd_pp), backgroundColor: COLORS.amber },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false },
    });

    state.currentClusterRows = pca.profiles;
    renderSortableTable(
      'table-clusters',
      [
        { key: 'cluster_label', label: 'Behavioural Cluster' },
        { key: 'customers', label: 'Customers', num: true, fmt: fmtInt },
        { key: 'avg_monthly_income', label: 'Avg Mo. Income', num: true, fmt: fmtUsdFull },
        { key: 'avg_savings_rate_pct', label: 'Avg Savings %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'avg_budget_util_pct', label: 'Avg Budget Util %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'avg_discretionary_share_pct', label: 'Discretionary %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'avg_credit_score', label: 'Credit Score', num: true, fmt: fmtInt },
        { key: 'avg_discipline_score', label: 'Discipline (0–100)', num: true, fmt: (v) => Number(v).toFixed(1) },
      ],
      pca.profiles,
      null
    );
  }

  function renderBudgetsTab() {
    const dd = state.data.deep_dive;
    const ba = dd.budget_attribution;
    renderChart('chart-bud-attribution', {
      type: 'bar',
      data: {
        labels: ba.map((r) => r.segment_name),
        datasets: [
          { label: 'Essential Budget Util (%)', data: ba.map((r) => r.essential_util_pct), backgroundColor: COLORS.sky },
          { label: 'Discretionary Budget Util (%)', data: ba.map((r) => r.discretionary_util_pct), backgroundColor: COLORS.amber },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'Budget Utilisation (%)' } } } },
    });

    const er = dd.h1_h2_erosion;
    renderChart('chart-bud-erosion', {
      type: 'bar',
      data: {
        labels: er.map((r) => r.segment_name),
        datasets: [
          { label: 'H1 2025 Savings Rate (%)', data: er.map((r) => r.h1_sr_pct), backgroundColor: COLORS.teal },
          { label: 'H2 2025 Savings Rate (%)', data: er.map((r) => r.h2_sr_pct), backgroundColor: COLORS.rose },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { title: { display: true, text: 'Savings Rate (%)' } } } },
    });

    const st = dd.stress_scores;
    renderChart('chart-bud-stress', {
      type: 'bar',
      data: {
        labels: st.map((r) => `Score ${r.stress_score}`),
        datasets: [
          { label: 'Customers', data: st.map((r) => r.customers), backgroundColor: [COLORS.emerald, COLORS.sky, COLORS.amber, COLORS.rose, '#e11d48'], yAxisID: 'y' },
          { type: 'line', label: 'Avg Budget Util (%)', data: st.map((r) => r.avg_budget_util_pct), borderColor: COLORS.violet, yAxisID: 'y1' },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { title: { display: true, text: 'Customers' } },
          y1: { position: 'right', grid: { drawOnChartArea: false }, title: { display: true, text: 'Budget Util (%)' } },
        },
      },
    });

    const sev = dd.declining_severity;
    renderChart('chart-bud-severity', {
      type: 'bar',
      data: {
        labels: sev.map((r) => r.erosion_severity),
        datasets: [{ label: 'Multi-Month Active Customers', data: sev.map((r) => r.customers), backgroundColor: [COLORS.rose, COLORS.amber, COLORS.sky, COLORS.emerald], borderRadius: 4 }],
      },
      options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } },
    });

    const segRows = state.data.segments.segment_discipline;
    state.currentSegmentRows = segRows;
    renderSortableTable(
      'table-segments',
      [
        { key: 'segment_name', label: 'Customer Segment' },
        { key: 'customers', label: 'Active Custs', num: true, fmt: fmtInt },
        { key: 'total_income', label: 'Net Income', num: true, fmt: fmtUsdCompact },
        { key: 'total_spend', label: 'Expenditure', num: true, fmt: fmtUsdCompact },
        { key: 'savings_rate_pct', label: 'Savings Rate %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'avg_budget_util_pct', label: 'Budget Util %', num: true, fmt: (v) => fmtPct(v) },
        { key: 'avg_discipline_score', label: 'Discipline Score', num: true, fmt: (v) => Number(v).toFixed(1) },
      ],
      segRows,
      null
    );
  }

  function renderRetentionCurves() {
    const dd = state.data.deep_dive;
    const rows = state.retentionMode === 'segment' ? dd.retention_by_segment : dd.retention_by_alerts;
    const keyCol = state.retentionMode === 'segment' ? 'segment_name' : 'alert_label';
    const groups = [...new Set(rows.map((r) => r[keyCol]))];
    const offsets = [...new Set(rows.map((r) => r.month_offset))].sort((a, b) => a - b);
    const pal = [COLORS.teal, COLORS.sky, COLORS.violet, COLORS.amber, COLORS.rose];
    renderChart('chart-coh-curves', {
      type: 'line',
      data: {
        labels: offsets.map((m) => `M${m}`),
        datasets: groups.map((g, i) => ({
          label: g,
          data: offsets.map((o) => {
            const hit = rows.find((r) => r[keyCol] === g && r.month_offset === o);
            return hit ? hit.retention_pct : null;
          }),
          borderColor: state.retentionMode === 'alerts' ? (g.includes('Enabled') ? COLORS.emerald : COLORS.rose) : pal[i % pal.length],
          tension: 0.2,
        })),
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { y: { min: 20, max: 105, title: { display: true, text: 'Retention (%)' } } } },
    });
  }

  function renderCohortsTab() {
    renderRetentionCurves();
    const dd = state.data.deep_dive;
    const mau = dd.mau_growth;
    renderChart('chart-coh-mau', {
      type: 'bar',
      data: {
        labels: mau.map((r) => r.month_label),
        datasets: [
          { label: 'New Users', data: mau.map((r) => r.new_users), backgroundColor: COLORS.teal, stack: 's' },
          { label: 'Retained Users', data: mau.map((r) => r.retained_users), backgroundColor: COLORS.sky, stack: 's' },
          { label: 'Reactivated Users', data: mau.map((r) => r.reactivated_users), backgroundColor: COLORS.violet, stack: 's' },
        ],
      },
      options: { responsive: true, maintainAspectRatio: false, scales: { x: { stacked: true }, y: { stacked: true, title: { display: true, text: 'MAU' } } } },
    });

    const mat = dd.cohort_matrix;
    state.currentCohortRows = mat;
    const fmtRet = (v) => (v == null ? '—' : `${Number(v).toFixed(1)}%`);
    const cols = [{ key: 'cohort_month', label: 'Signup Cohort' }, { key: 'cohort_size', label: 'Size', num: true, fmt: fmtInt }];
    for (let m = 0; m <= 11; m++) cols.push({ key: `M${m}`, label: `M${m}`, num: true, fmt: fmtRet });
    renderSortableTable('table-cohorts', cols, mat, null);
  }

  function renderInsightsTab() {
    const ins = state.data.insights;
    const draw = (q = '') => {
      const term = q.trim().toLowerCase();
      const list = ins.insights.filter(
        (x) => !term || x.category.toLowerCase().includes(term) || x.observation.toLowerCase().includes(term) || x.intervention.toLowerCase().includes(term)
      );
      document.getElementById('insights-grid').innerHTML = list
        .map(
          (x) => `
        <article class="insight-card">
          <div class="insight-head">
            <h3 class="insight-title">${esc(x.id)} — ${esc(x.category)}</h3>
            <span class="tag tag-teal">Verified</span>
          </div>
          <div class="insight-row"><strong>Metric:</strong> <span class="tag tag-green">${esc(x.supporting_metric)}</span></div>
          <div class="insight-row"><strong>Observation:</strong> ${esc(x.observation)}</div>
          <div class="insight-row"><strong>Interpretation:</strong> ${esc(x.interpretation)}</div>
          <div class="insight-row"><strong>Intervention:</strong> ${esc(x.intervention)}</div>
          <div class="insight-row"><strong>Measurement:</strong> ${esc(x.measurement_method)}</div>
          <div class="insight-row"><strong>Causal Caveat:</strong> <span style="color:#fcd34d;">${esc(x.causal_caveat)}</span></div>
        </article>`
        )
        .join('');
    };
    draw();
    document.getElementById('search-insights').addEventListener('input', (e) => draw(e.target.value));

    const dq = ins.data_quality_audit;
    if (dq && dq.tables) {
      const rows = Object.entries(dq.tables)
        .map(([k, v]) => `<tr><td><code>${esc(k)}</code></td><td class="num">${fmtInt(v.raw_rows)}</td><td class="num">${fmtInt(v.clean_rows)}</td><td class="num">${fmtInt(v.total_quarantined_rows || v.exact_duplicates_removed || v.duplicates_removed || 0)}</td></tr>`)
        .join('');
      document.getElementById('dq-summary-box').innerHTML = `
        <div class="table-scroll"><table class="data-table"><thead><tr><th>Table</th><th class="num">Raw Rows</th><th class="num">Clean Rows</th><th class="num">Quarantined / Deduped</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    }

    const figs = state.data.metadata.figures || [];
    document.getElementById('figures-gallery').innerHTML = figs
      .map(
        (f) => `
      <div class="figure-card">
        <img src="./figures/${esc(f.filename)}" alt="${esc(f.label)}" loading="lazy" />
        <div class="figure-caption">${esc(f.label)}</div>
      </div>`
      )
      .join('');
  }

  function renderSortableTable(containerId, columns, rows, searchInputId) {
    const container = document.getElementById(containerId);
    if (!container) return;
    const render = () => {
      const q = searchInputId ? (document.getElementById(searchInputId)?.value || '').trim().toLowerCase() : '';
      let filtered = q ? rows.filter((r) => columns.some((c) => String(r[c.key] ?? '').toLowerCase().includes(q))) : [...rows];
      const sort = state.tableSorts[containerId];
      if (sort) {
        filtered.sort((a, b) => {
          const av = a[sort.key], bv = b[sort.key];
          if (av == null && bv == null) return 0;
          if (av == null) return 1;
          if (bv == null) return -1;
          if (typeof av === 'number' && typeof bv === 'number') return sort.asc ? av - bv : bv - av;
          return sort.asc ? String(av).localeCompare(String(bv)) : String(bv).localeCompare(String(av));
        });
      }
      const ths = columns
        .map((c) => {
          const arrow = sort && sort.key === c.key ? (sort.asc ? ' ▲' : ' ▼') : '';
          return `<th class="${c.num ? 'num' : ''}" data-col="${esc(c.key)}">${esc(c.label)}${arrow}</th>`;
        })
        .join('');
      const trs = filtered
        .map((r) => `<tr>${columns.map((c) => `<td class="${c.num ? 'num' : ''}">${esc(c.fmt ? c.fmt(r[c.key]) : r[c.key] ?? '—')}</td>`).join('')}</tr>`)
        .join('');
      container.innerHTML = `<table class="data-table"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table>`;
      container.querySelectorAll('thead th').forEach((th) => {
        th.addEventListener('click', () => {
          const key = th.dataset.col;
          const prev = state.tableSorts[containerId];
          state.tableSorts[containerId] = { key, asc: prev && prev.key === key ? !prev.asc : false };
          render();
        });
      });
    };
    render();
    if (searchInputId) {
      const inp = document.getElementById(searchInputId);
      if (inp && !inp.dataset.bound) {
        inp.dataset.bound = '1';
        inp.addEventListener('input', render);
      }
    }
  }

  function downloadFile(filename, content, mime = 'text/csv;charset=utf-8;') {
    const blob = new Blob([content], { type: mime });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = filename;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  }

  function toCSV(rows) {
    if (!rows || rows.length === 0) return '';
    const keys = Object.keys(rows[0]);
    const escCsv = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
    return [keys.join(','), ...rows.map((r) => keys.map((k) => escCsv(r[k])).join(','))].join('\n');
  }

  function openModal(title, html) {
    document.getElementById('modal-title').textContent = title;
    document.getElementById('modal-body').innerHTML = html;
    document.getElementById('modal-backdrop').classList.add('open');
  }

  function refreshAll() {
    const { incRows, spendRows } = filterCubes();
    const k = aggregateKPIs(incRows, spendRows);
    state.currentKPIs = k;
    renderKPIStrip(k);
    renderOverviewCharts(incRows, spendRows);
  }

  function bindEvents() {
    document.querySelectorAll('.tab-btn').forEach((btn) => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));
        document.querySelectorAll('.tab-panel').forEach((p) => p.classList.remove('active'));
        btn.classList.add('active');
        state.activeTab = btn.dataset.tab;
        document.getElementById(`panel-${state.activeTab}`).classList.add('active');
      });
    });

    const bindSel = (id, key) => {
      document.getElementById(id).addEventListener('change', (e) => {
        state.filters[key] = e.target.value;
        if (state.filters.startMonth > state.filters.endMonth) {
          state.filters.endMonth = state.filters.startMonth;
          document.getElementById('flt-end-month').value = state.filters.endMonth;
        }
        refreshAll();
      });
    };
    bindSel('flt-start-month', 'startMonth');
    bindSel('flt-end-month', 'endMonth');
    bindSel('flt-segment', 'segment');
    bindSel('flt-region', 'region');
    bindSel('flt-catgroup', 'catgroup');

    document.getElementById('btn-reset-filters').addEventListener('click', () => {
      const ms = state.data.metadata.filters.months;
      state.filters = { startMonth: ms[0], endMonth: ms[ms.length - 1], segment: 'ALL', region: 'ALL', catgroup: 'ALL' };
      document.getElementById('flt-start-month').value = ms[0];
      document.getElementById('flt-end-month').value = ms[ms.length - 1];
      document.getElementById('flt-segment').value = 'ALL';
      document.getElementById('flt-region').value = 'ALL';
      document.getElementById('flt-catgroup').value = 'ALL';
      refreshAll();
    });

    document.querySelectorAll('#seg-retention-mode .seg-btn').forEach((b) => {
      b.addEventListener('click', () => {
        document.querySelectorAll('#seg-retention-mode .seg-btn').forEach((x) => x.classList.remove('active'));
        b.classList.add('active');
        state.retentionMode = b.dataset.mode;
        renderRetentionCurves();
      });
    });

    const dd = document.getElementById('export-dropdown');
    document.getElementById('btn-export-toggle').addEventListener('click', (e) => { e.stopPropagation(); dd.classList.toggle('open'); });
    document.addEventListener('click', () => dd.classList.remove('open'));

    document.querySelectorAll('[data-export]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const t = btn.dataset.export;
        if (t === 'kpi-csv') downloadFile('finsight_filtered_kpis.csv', toCSV([{ ...state.filters, ...state.currentKPIs }]));
        if (t === 'categories-csv') downloadFile('finsight_category_pareto.csv', toCSV(state.currentCategoryRows));
        if (t === 'cohorts-csv') downloadFile('finsight_2025_cohort_retention.csv', toCSV(state.currentCohortRows));
        if (t === 'exec-md') downloadFile('FinSight_Executive_Business_Report.md', state.data.insights.executive_report_md, 'text/markdown;charset=utf-8;');
        if (t === 'meth-md') downloadFile('FinSight_Methodology.md', state.data.insights.methodology_md, 'text/markdown;charset=utf-8;');
      });
    });

    document.querySelectorAll('[data-table-csv]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const k = btn.dataset.tableCsv;
        if (k === 'categories') downloadFile('finsight_category_pareto.csv', toCSV(state.currentCategoryRows));
        if (k === 'clusters') downloadFile('finsight_kmeans_clusters.csv', toCSV(state.currentClusterRows));
        if (k === 'segments') downloadFile('finsight_segment_discipline.csv', toCSV(state.currentSegmentRows));
        if (k === 'cohorts') downloadFile('finsight_2025_cohort_retention.csv', toCSV(state.currentCohortRows));
      });
    });

    const showGlossary = (hl = null) => {
      const defs = state.data.metadata.metric_definitions;
      const html = Object.entries(defs)
        .map(
          ([k, d]) => `
        <div style="padding:10px 12px; margin-bottom:8px; border-radius:8px; border:1px solid ${k === hl ? 'var(--accent)' : 'var(--border-subtle)'}; background:${k === hl ? 'var(--accent-soft)' : 'rgba(15,23,42,0.6)'}">
          <div style="font-weight:700; color:#fff;">${esc(d.name)}</div>
          <div style="font-size:12px; color:#cbd5e1; margin-top:3px;">${esc(d.formula)}</div>
          <div style="font-size:11.5px; color:#94a3b8; margin-top:3px;">${esc(d.notes)}</div>
        </div>`
        )
        .join('');
      openModal('Canonical Personal Finance Metric Definitions', html);
    };
    document.getElementById('btn-glossary').addEventListener('click', () => showGlossary(null));
    document.getElementById('kpi-strip').addEventListener('click', (e) => {
      const h = e.target.closest('.kpi-help');
      if (h) showGlossary(h.dataset.metric);
    });

    document.getElementById('modal-close').addEventListener('click', () => document.getElementById('modal-backdrop').classList.remove('open'));
    document.getElementById('modal-backdrop').addEventListener('click', (e) => {
      if (e.target.id === 'modal-backdrop') e.target.classList.remove('open');
    });
  }

  async function init() {
    try {
      await loadAllData();
      const meta = state.data.metadata;
      document.getElementById('pill-horizon').textContent = `Horizon: ${meta.start_date} to ${meta.end_date}`;
      document.getElementById('pill-built').textContent = `Snapshot Built: ${meta.built_at_utc}`;
      document.getElementById('footer-meta').textContent = `Horizon ${meta.start_date} to ${meta.end_date} • Built ${meta.built_at_utc} • 100% Synthetic Dataset`;
      populateFilters();
      bindEvents();
      refreshAll();
      renderIncomeExpenseTab();
      renderBehaviourTab();
      renderBudgetsTab();
      renderCohortsTab();
      renderInsightsTab();
    } catch (err) {
      document.querySelector('main.container').innerHTML = `<div class="callout callout-warn"><strong>Failed to load static snapshot:</strong> ${esc(err.message)}</div>`;
      console.error(err);
    }
  }

  document.addEventListener('DOMContentLoaded', init);
})();
