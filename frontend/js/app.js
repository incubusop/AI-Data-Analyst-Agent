/* App Controller — navigation, health check, initialization */
const App = {
  currentSection: 'upload',

  init() {
    Upload.init();
    this.initNav();
    this.checkHealth();
  },

  initNav() {
    document.querySelectorAll('.nav-item').forEach(btn => {
      btn.addEventListener('click', () => {
        if (btn.disabled) return;
        this.navigateTo(btn.dataset.section);
      });
    });
  },

  navigateTo(section) {
    this.currentSection = section;
    document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    const sec = document.getElementById(`section-${section}`);
    const nav = document.querySelector(`.nav-item[data-section="${section}"]`);
    if (sec) sec.classList.add('active');
    if (nav) nav.classList.add('active');
  },

  enableNav() {
    document.querySelectorAll('.nav-item').forEach(btn => btn.disabled = false);
  },

  async checkHealth() {
    const el = document.getElementById('health-status');
    try {
      const h = await API.health();
      const dot = el.querySelector('.health-dot');
      dot.classList.add('connected');
      el.querySelector('span').textContent = h.llm_configured ? 'Connected' : 'No API Key';
    } catch (e) {
      const dot = el.querySelector('.health-dot');
      dot.classList.add('error');
      el.querySelector('span').textContent = 'Offline';
    }
  }
};

document.addEventListener('DOMContentLoaded', () => App.init());
