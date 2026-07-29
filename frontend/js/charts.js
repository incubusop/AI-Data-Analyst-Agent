/* Charts Module — fetches Plotly JSON specs and renders them */
const Charts = {
  async load(analysisId) {
    try {
      const charts = await API.charts(analysisId);
      const grid = document.getElementById('charts-grid');
      grid.innerHTML = '';
      charts.forEach((chart, i) => {
        const card = document.createElement('div');
        card.className = 'chart-card';
        card.innerHTML = `<div class="chart-title">${chart.title || ''}</div><div class="chart-desc">${chart.description || ''}</div><div class="chart-container" id="chart-${i}"></div>`;
        grid.appendChild(card);
        setTimeout(() => {
          try {
            const layout = { ...chart.plotly_layout, autosize: true, height: 380 };
            Plotly.newPlot(`chart-${i}`, chart.plotly_data, layout, { responsive: true, displayModeBar: true, displaylogo: false });
          } catch (e) { console.error('Chart render error:', e); }
        }, 100 * i);
      });
    } catch (e) { console.error('Charts load error:', e); }
  }
};
