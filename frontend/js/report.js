/* Report Module — loads and renders the generated report */
const Report = {
  reportMarkdown: '',

  async load(analysisId) {
    try {
      const data = await API.report(analysisId);
      this.reportMarkdown = data.report_markdown || '';
      const el = document.getElementById('report-content');
      el.innerHTML = typeof marked !== 'undefined' ? marked.parse(this.reportMarkdown) : data.report_html || this.reportMarkdown;
      document.getElementById('download-report-btn').disabled = false;
      document.getElementById('download-report-btn').addEventListener('click', () => this.download());
    } catch (e) {
      document.getElementById('report-content').innerHTML = '<p style="color:var(--text-muted)">Report not available yet.</p>';
    }
  },

  download() {
    if (!this.reportMarkdown) return;
    const blob = new Blob([this.reportMarkdown], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url; a.download = 'analysis_report.md';
    a.click();
    URL.revokeObjectURL(url);
  }
};
