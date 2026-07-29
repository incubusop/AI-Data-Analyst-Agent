/* Upload Module — drag-and-drop, validation, preview rendering */
const Upload = {
  zone: null, fileInput: null, analysisId: null,

  init() {
    this.zone = document.getElementById('upload-zone');
    this.fileInput = document.getElementById('file-input');
    const browse = document.getElementById('upload-browse');

    ['dragenter', 'dragover'].forEach(e => this.zone.addEventListener(e, ev => { ev.preventDefault(); this.zone.classList.add('drag-over'); }));
    ['dragleave', 'drop'].forEach(e => this.zone.addEventListener(e, ev => { ev.preventDefault(); this.zone.classList.remove('drag-over'); }));
    this.zone.addEventListener('drop', ev => { if (ev.dataTransfer.files.length) this.handleFile(ev.dataTransfer.files[0]); });
    this.zone.addEventListener('click', () => this.fileInput.click());
    browse.addEventListener('click', ev => { ev.stopPropagation(); this.fileInput.click(); });
    this.fileInput.addEventListener('change', () => { if (this.fileInput.files.length) this.handleFile(this.fileInput.files[0]); });
    document.getElementById('analyze-btn').addEventListener('click', () => Analysis.start(this.analysisId));
  },

  async handleFile(file) {
    const allowed = ['.csv', '.xlsx', '.xls'];
    const ext = '.' + file.name.split('.').pop().toLowerCase();
    if (!allowed.includes(ext)) { alert('Unsupported file type. Use CSV or Excel.'); return; }
    if (file.size > 50 * 1024 * 1024) { alert('File too large. Max 50 MB.'); return; }

    const prog = document.getElementById('upload-progress');
    const fill = document.getElementById('progress-fill');
    const text = document.getElementById('progress-text');
    prog.classList.remove('hidden');
    fill.style.width = '30%';
    text.textContent = 'Uploading...';

    try {
      const fd = new FormData();
      fd.append('file', file);
      fill.style.width = '60%';
      const data = await API.upload(fd);
      fill.style.width = '100%';
      text.textContent = 'Upload complete!';
      this.analysisId = data.analysis_id;
      setTimeout(() => this.renderPreview(data), 400);
    } catch (e) {
      fill.style.width = '0%';
      text.textContent = `Error: ${e.message}`;
    }
  },

  renderPreview(data) {
    document.getElementById('preview-container').classList.remove('hidden');
    document.getElementById('preview-filename').textContent = data.filename;
    document.getElementById('preview-rows').textContent = `${data.rows.toLocaleString()} rows`;
    document.getElementById('preview-cols').textContent = `${data.columns} columns`;
    document.getElementById('preview-size').textContent = `${(data.file_size_bytes / 1024).toFixed(1)} KB`;

    // Table header
    const thead = document.getElementById('preview-thead');
    thead.innerHTML = '<tr>' + Object.keys(data.preview[0] || {}).map(k => `<th>${k}</th>`).join('') + '</tr>';

    // Table body
    const tbody = document.getElementById('preview-tbody');
    tbody.innerHTML = data.preview.map(row =>
      '<tr>' + Object.values(row).map(v => `<td>${v === null ? '<span style="color:var(--text-muted)">null</span>' : v}</td>`).join('') + '</tr>'
    ).join('');

    // Column info cards
    const info = document.getElementById('column-info');
    info.innerHTML = data.column_info.map(c => `
      <div class="col-card">
        <h4>${c.name}</h4>
        <p>Type: ${c.dtype}<br>Non-null: ${c.non_null_count} | Null: ${c.null_count} (${c.null_percentage}%)<br>Unique: ${c.unique_count}</p>
      </div>
    `).join('');
  }
};
