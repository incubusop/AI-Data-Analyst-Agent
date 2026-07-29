/* Chat Module — message interface for chatting with your dataset */
const Chat = {
  analysisId: null,

  enable(id) {
    this.analysisId = id;
    const input = document.getElementById('chat-input');
    const btn = document.getElementById('chat-send-btn');
    input.disabled = false;
    btn.disabled = false;
    input.addEventListener('keydown', e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); this.send(); } });
    btn.addEventListener('click', () => this.send());
  },

  async send() {
    const input = document.getElementById('chat-input');
    const msg = input.value.trim();
    if (!msg || !this.analysisId) return;
    input.value = '';

    const container = document.getElementById('chat-messages');
    // Remove welcome if present
    const welcome = container.querySelector('.chat-welcome');
    if (welcome) welcome.remove();

    this.addBubble('user', msg);
    this.addBubble('assistant', '<div class="processing-spinner" style="width:20px;height:20px;border-width:2px;margin:0"></div>', 'loading');

    try {
      const res = await API.chat(this.analysisId, msg);
      container.querySelector('.chat-bubble.loading')?.remove();
      const html = typeof marked !== 'undefined' ? marked.parse(res.response) : res.response.replace(/\n/g, '<br>');
      this.addBubble('assistant', html);
    } catch (e) {
      container.querySelector('.chat-bubble.loading')?.remove();
      this.addBubble('assistant', `Error: ${e.message}`);
    }
  },

  addBubble(role, content, extraClass = '') {
    const container = document.getElementById('chat-messages');
    const div = document.createElement('div');
    div.className = `chat-bubble ${role} ${extraClass}`;
    div.innerHTML = content;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
  }
};
