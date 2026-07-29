/* Analysis Module — triggers pipeline, polls status, renders results */
const Analysis = {
  pollTimer: null,

  async start(analysisId) {
    if (!analysisId) { alert('Upload a file first.'); return; }
    const overlay = document.getElementById('processing-overlay');
    overlay.classList.remove('hidden');
    document.getElementById('processing-status').textContent = 'Starting analysis pipeline...';
    document.querySelectorAll('.processing-steps .step').forEach(s => { s.classList.remove('active', 'done'); });

    try {
      await API.analyze(analysisId);
      this.poll(analysisId);
    } catch (e) {
      document.getElementById('processing-status').textContent = `Error: ${e.message}`;
    }
  },

  poll(id) {
    let step = 0;
    const steps = document.querySelectorAll('.processing-steps .step');
    const labels = ['Computing data quality...', 'Running EDA...', 'Generating charts...', 'ML analysis...', 'Generating insights...', 'Building report...'];

    this.pollTimer = setInterval(async () => {
      try {
        if (step < steps.length) {
          steps.forEach((s, i) => { s.classList.toggle('active', i === step); if (i < step) s.classList.add('done'); });
          document.getElementById('processing-status').textContent = labels[step] || 'Processing...';
          step++;
        }
        const s = await API.status(id);
        if (s.status === 'completed' || s.status === 'completed_with_warnings' || s.status === 'failed') {
          clearInterval(this.pollTimer);
          steps.forEach(s => { s.classList.remove('active'); s.classList.add('done'); });
          if (s.status === 'failed') {
            document.getElementById('processing-status').textContent = `Analysis failed: ${s.message || 'Unknown error'}`;
            setTimeout(() => document.getElementById('processing-overlay').classList.add('hidden'), 3000);
          } else {
            document.getElementById('processing-status').textContent = 'Analysis complete!';
            setTimeout(() => { document.getElementById('processing-overlay').classList.add('hidden'); this.loadResults(id); }, 800);
          }
        }
      } catch (e) { /* keep polling */ }
    }, 3000);
  },

  async loadResults(id) {
    try {
      const r = await API.results(id);
      App.enableNav();
      this.renderOverview(r);
      this.renderQuality(r);
      this.renderInsights(r);
      this.renderML(r);
      Charts.load(id);
      Report.load(id);
      Chat.enable(id);
      App.navigateTo('overview');
    } catch (e) { console.error('Failed to load results:', e); }
  },

  renderOverview(r) {
    const q = r.data_quality || {};
    const grid = document.getElementById('overview-grid');
    const cards = [
      { label: 'Rows', value: (r.rows || 0).toLocaleString(), detail: r.filename },
      { label: 'Columns', value: r.columns || 0, detail: `${(q.type_summary || {}).numeric || 0} numeric, ${(q.type_summary || {}).categorical || 0} categorical` },
      { label: 'Quality Score', value: `${q.quality_score || 'N/A'}`, detail: q.quality_score >= 70 ? 'Good' : 'Needs attention' },
      { label: 'Missing Cells', value: (q.missing_cells || 0).toLocaleString(), detail: `${q.missing_percentage || 0}% of total` },
      { label: 'Duplicates', value: (q.duplicate_rows || 0).toLocaleString(), detail: `${q.duplicate_percentage || 0}%` },
      { label: 'Outliers', value: (q.outliers || []).reduce((a, o) => a + o.count, 0).toLocaleString(), detail: `In ${(q.outliers || []).length} columns` },
    ];
    grid.innerHTML = cards.map(c => `<div class="overview-card"><div class="card-label">${c.label}</div><div class="card-value">${c.value}</div><div class="card-detail">${c.detail}</div></div>`).join('');
  },

  renderQuality(r) {
    const q = r.data_quality || {};
    let insights;
    try { insights = typeof r.quality_insights === 'string' ? JSON.parse(r.quality_insights) : r.quality_insights; } catch (e) { insights = {}; }
    const el = document.getElementById('quality-content');
    const score = q.quality_score || 0;
    const cls = score >= 70 ? 'score-high' : score >= 40 ? 'score-mid' : 'score-low';

    let html = `<div class="quality-score-card"><div class="score-circle ${cls}">${score}</div><div><h3>${insights?.quality_grade ? 'Grade: ' + insights.quality_grade : ''}</h3><p style="color:var(--text-secondary)">${insights?.overall_assessment || 'Analysis complete.'}</p></div></div>`;

    if (insights?.issues?.length) {
      html += '<div class="quality-issues">' + insights.issues.map(i => `
        <div class="issue-item">
          <span class="issue-severity severity-${i.severity || 'info'}">${i.severity || 'info'}</span>
          <div><strong>${i.issue || ''}</strong><p style="font-size:0.85rem;color:var(--text-secondary);margin-top:4px">${i.recommendation || ''}</p></div>
        </div>`).join('') + '</div>';
    }
    if (insights?.recommendations?.length) {
      html += `<div class="card" style="margin-top:8px"><h3 style="margin-bottom:12px">Recommendations</h3><ul>${insights.recommendations.map(r => `<li style="margin-bottom:6px;color:var(--text-secondary)">${r}</li>`).join('')}</ul></div>`;
    }
    el.innerHTML = html;
  },

  renderInsights(r) {
    let biz;
    try { biz = typeof r.business_insights === 'string' ? JSON.parse(r.business_insights) : r.business_insights; } catch (e) { biz = {}; }
    const el = document.getElementById('insights-content');
    if (!biz || (!biz.business_insights && !biz.executive_summary)) { el.innerHTML = '<p style="color:var(--text-muted)">No business insights available.</p>'; return; }

    let html = '';
    if (biz.executive_summary) html += `<div class="card"><h3 style="margin-bottom:10px">Executive Summary</h3><p style="color:var(--text-secondary)">${biz.executive_summary}</p></div>`;
    const catMap = { revenue: 'cat-revenue', risk: 'cat-risk', growth: 'cat-growth', customer: 'cat-customer', operations: 'cat-operations' };
    if (biz.business_insights?.length) {
      html += biz.business_insights.map(i => `<div class="insight-card"><span class="insight-category ${catMap[i.category] || 'cat-revenue'}">${i.category || 'insight'}</span><h3>${i.insight || ''}</h3><p style="color:var(--text-secondary);font-size:0.9rem">${i.recommendation || ''}</p></div>`).join('');
    }
    if (biz.next_steps?.length) {
      html += `<div class="card"><h3 style="margin-bottom:12px">Next Steps</h3><ol>${biz.next_steps.map(s => `<li style="margin-bottom:6px;color:var(--text-secondary)">${s}</li>`).join('')}</ol></div>`;
    }
    el.innerHTML = html;
  },

  renderML(r) {
    let ml;
    try { ml = typeof r.ml_insights === 'string' ? JSON.parse(r.ml_insights) : r.ml_insights; } catch (e) { ml = {}; }
    const mlData = r.ml_recommendations || {};
    const el = document.getElementById('ml-content');

    let html = '';
    if (mlData.problem_type) html += `<div class="ml-card"><h3>Problem Type</h3><p><span class="ml-badge">${mlData.problem_type.toUpperCase()}</span></p>${mlData.target_column ? `<p style="margin-top:8px;color:var(--text-secondary)">Target: <strong>${mlData.target_column}</strong></p>` : ''}</div>`;
    if (ml?.problem_analysis) html += `<div class="ml-card"><h3>Analysis</h3><p style="color:var(--text-secondary)">${ml.problem_analysis}</p></div>`;
    if (ml?.recommended_approach) {
      const a = ml.recommended_approach;
      html += `<div class="ml-card"><h3>Recommended: ${a.primary_model || ''}</h3><p style="color:var(--text-secondary)">${a.why || ''}</p>${a.expected_performance ? `<p style="margin-top:8px;color:var(--text-muted)">Expected: ${a.expected_performance}</p>` : ''}</div>`;
    }
    if (mlData.recommended_algorithms?.length) {
      html += `<div class="ml-card"><h3>Algorithm Options</h3><ul>${mlData.recommended_algorithms.map(a => `<li>${a}</li>`).join('')}</ul></div>`;
    }
    if (mlData.preprocessing_steps?.length) {
      html += `<div class="ml-card"><h3>Preprocessing Pipeline</h3><ul>${mlData.preprocessing_steps.map(s => `<li>${s}</li>`).join('')}</ul></div>`;
    }
    if (mlData.evaluation_metrics?.length) {
      html += `<div class="ml-card"><h3>Evaluation Metrics</h3><ul>${mlData.evaluation_metrics.map(m => `<li>${m}</li>`).join('')}</ul></div>`;
    }
    el.innerHTML = html || '<p style="color:var(--text-muted)">No ML recommendations available.</p>';
  }
};
