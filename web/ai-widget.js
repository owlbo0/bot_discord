(function () {
  'use strict';

  const CONFIG_KEY = 'xyallia-ai-config-v1';
  const HISTORY_KEY = 'xyallia-ai-history-v1';
  const USAGE_KEY = 'xyallia-ai-usage-v1';
  const MODELS_CACHE_KEY = 'xyallia-ai-models-v1';

  const PROVIDERS = {
    gemini: { label: 'Google Gemini', host: 'generativelanguage.googleapis.com', defaultModel: 'gemini-3-flash-preview' },
    claude: { label: 'Anthropic Claude', host: 'api.anthropic.com', defaultModel: 'claude-3-5-sonnet-latest' },
    openai: { label: 'OpenAI', host: 'api.openai.com', defaultModel: 'gpt-4o-mini' },
    groq: { label: 'Groq', host: 'api.groq.com', defaultModel: 'llama-3.3-70b-versatile' },
    openrouter: { label: 'OpenRouter', host: 'openrouter.ai', defaultModel: 'meta-llama/llama-3.3-70b-instruct:free' },
    xai: { label: 'xAI Grok', host: 'api.x.ai', defaultModel: 'grok-2-latest' },
    deepseek: { label: 'DeepSeek', host: 'api.deepseek.com', defaultModel: 'deepseek-chat' },
    custom: { label: 'Custom API', host: 'Base URL tùy chỉnh', defaultModel: 'gpt-4o-mini' }
  };

  // Reference published pricing in USD per 1,000,000 tokens [input, output]
  function getModelRatesPer1M(modelId) {
    const m = String(modelId || '').toLowerCase();
    if (!m) return null;
    if (m.endsWith(':free')) return [0, 0];
    if (m.includes('gemini') && m.includes('flash-lite')) return [0.10, 0.40];
    if (m.includes('gemini') && m.includes('flash')) return [0.30, 2.50];
    if (m.includes('gemini') && m.includes('pro')) return [1.25, 10.00];
    if (m.includes('gpt-4o-mini')) return [0.15, 0.60];
    if (m.includes('gpt-4.1-mini')) return [0.40, 1.60];
    if (m.includes('gpt-4.1-nano')) return [0.10, 0.40];
    if (m.includes('gpt-4o') || m.includes('gpt-4.1')) return [2.50, 10.00];
    if (m.includes('claude') && m.includes('haiku')) return [0.80, 4.00];
    if (m.includes('claude') && m.includes('sonnet')) return [3.00, 15.00];
    if (m.includes('claude') && m.includes('opus')) return [15.00, 75.00];
    if (m.includes('deepseek-reasoner')) return [0.55, 2.19];
    if (m.includes('deepseek')) return [0.27, 1.10];
    if (m.includes('llama-3.3-70b') || m.includes('llama-3.1-70b')) return [0.59, 0.79];
    if (m.includes('llama-3.1-8b') || m.includes('llama-3.2')) return [0.05, 0.08];
    if (m.includes('grok')) return [2.00, 10.00];
    return null;
  }

  function formatUsd(amount) {
    if (!Number.isFinite(amount) || amount <= 0) return '$0.00';
    if (amount < 0.0001) return '<$0.0001';
    if (amount < 0.01) return '$' + amount.toFixed(4);
    return '$' + amount.toFixed(3);
  }

  function resolveProvider(cfg) {
    if (String(cfg && cfg.baseUrl || '').trim()) return 'custom';
    const explicit = String(cfg && cfg.provider || '').trim().toLowerCase();
    if (explicit && PROVIDERS[explicit]) return explicit;
    const k = String(cfg && cfg.apiKey || '').trim();
    if (!k) return '';
    if (k.startsWith('AIza') || k.startsWith('AQ.')) return 'gemini';
    if (k.startsWith('sk-ant-')) return 'claude';
    if (k.startsWith('gsk_')) return 'groq';
    if (k.startsWith('sk-or-')) return 'openrouter';
    if (k.startsWith('xai-')) return 'xai';
    return 'openai';
  }

  function detectProviderFromKey(key, baseUrl, explicitProvider) {
    return resolveProvider({ apiKey: key, baseUrl: baseUrl, provider: explicitProvider });
  }

  function readConfig() {
    try {
      const raw = JSON.parse(localStorage.getItem(CONFIG_KEY) || '{}');
      const prov = typeof raw.provider === 'string' && PROVIDERS[raw.provider] ? raw.provider : '';
      return {
        provider: prov,
        apiKey: typeof raw.apiKey === 'string' ? raw.apiKey.trim() : '',
        model: typeof raw.model === 'string' ? raw.model.trim() : '',
        baseUrl: typeof raw.baseUrl === 'string' ? raw.baseUrl.trim() : ''
      };
    } catch (_) {
      return { provider: '', apiKey: '', model: '', baseUrl: '' };
    }
  }

  function saveConfig(cfg) {
    const prov = typeof cfg.provider === 'string' && PROVIDERS[cfg.provider] ? cfg.provider : '';
    const clean = {
      provider: prov,
      apiKey: typeof cfg.apiKey === 'string' ? cfg.apiKey.trim() : '',
      model: typeof cfg.model === 'string' ? cfg.model.trim() : '',
      baseUrl: typeof cfg.baseUrl === 'string' ? cfg.baseUrl.trim() : ''
    };
    try {
      localStorage.setItem(CONFIG_KEY, JSON.stringify(clean));
    } catch (_) {}
    window.dispatchEvent(new CustomEvent('xyallia-aiconfigchanged', { detail: clean }));
    try {
      if (window.parent && window.parent !== window) {
        window.parent.dispatchEvent(new CustomEvent('xyallia-aiconfigchanged', { detail: clean }));
      }
    } catch (_) {}
    return clean;
  }

  function todayKey() {
    const d = new Date();
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }

  function readUsage() {
    const today = todayKey();
    try {
      const raw = JSON.parse(localStorage.getItem(USAGE_KEY) || '{}');
      if (raw && raw.date === today) {
        return {
          date: today,
          totalTokens: Number(raw.totalTokens) || 0,
          calls: Number(raw.calls) || 0,
          estCostUsd: Number(raw.estCostUsd) || 0,
          lastModel: typeof raw.lastModel === 'string' ? raw.lastModel : '',
          lastPrompt: Number(raw.lastPrompt) || 0,
          lastCompletion: Number(raw.lastCompletion) || 0,
          remainingRequests: raw.remainingRequests != null ? Number(raw.remainingRequests) : null,
          limitRequests: raw.limitRequests != null ? Number(raw.limitRequests) : null
        };
      }
    } catch (_) {}
    return {
      date: today,
      totalTokens: 0,
      calls: 0,
      estCostUsd: 0,
      lastModel: '',
      lastPrompt: 0,
      lastCompletion: 0,
      remainingRequests: null,
      limitRequests: null
    };
  }

  function recordUsage(usage, rateLimit, modelId) {
    const cur = readUsage();
    const p = Number(usage && usage.promptTokens) || 0;
    const c = Number(usage && usage.completionTokens) || 0;
    const t = Number(usage && usage.totalTokens) || (p + c);
    cur.totalTokens += t;
    cur.calls += 1;
    cur.lastPrompt = p;
    cur.lastCompletion = c;
    if (modelId) cur.lastModel = modelId;
    const rates = getModelRatesPer1M(modelId);
    if (rates) {
      cur.estCostUsd += (p * rates[0] + c * rates[1]) / 1000000;
    }
    if (rateLimit && rateLimit.remainingRequests != null) {
      cur.remainingRequests = Number(rateLimit.remainingRequests);
    }
    if (rateLimit && rateLimit.limitRequests != null) {
      cur.limitRequests = Number(rateLimit.limitRequests);
    }
    try {
      localStorage.setItem(USAGE_KEY, JSON.stringify(cur));
    } catch (_) {}
    return cur;
  }

  function formatTokens(n) {
    if (n >= 1000000) return (n / 1000000).toFixed(2) + 'M';
    if (n >= 1000) return (n / 1000).toFixed(1) + 'k';
    return String(n);
  }

  function keyFingerprint(cfg) {
    return (cfg.provider || '') + ':' + (cfg.apiKey || '').slice(0, 8) + ':' + (cfg.apiKey || '').slice(-4) + ':' + (cfg.baseUrl || '');
  }

  function readCachedModels(cfg) {
    try {
      const raw = JSON.parse(sessionStorage.getItem(MODELS_CACHE_KEY) || '{}');
      if (raw && raw.fp === keyFingerprint(cfg) && Array.isArray(raw.models)) {
        return raw.models;
      }
    } catch (_) {}
    return null;
  }

  function writeCachedModels(cfg, models) {
    try {
      sessionStorage.setItem(MODELS_CACHE_KEY, JSON.stringify({ fp: keyFingerprint(cfg), models: models }));
    } catch (_) {}
  }

  function readHistory() {
    try {
      const arr = JSON.parse(sessionStorage.getItem(HISTORY_KEY) || '[]');
      return Array.isArray(arr) ? arr.slice(-20) : [];
    } catch (_) {
      return [];
    }
  }

  function saveHistory(list) {
    try {
      sessionStorage.setItem(HISTORY_KEY, JSON.stringify(list.slice(-20)));
    } catch (_) {}
  }

  function escapeHtml(str) {
    return String(str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function renderMarkdownLite(text) {
    let html = escapeHtml(text);
    html = html.replace(/```[\w-]*\n?([\s\S]*?)```/g, '<pre><code>$1</code></pre>');
    html = html.replace(/`([^`\n]+)`/g, '<code>$1</code>');
    html = html.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\n/g, '<br>');
    return html;
  }

  const ROBOT_SVG =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
    '<line x1="12" y1="3" x2="12" y2="7"/>' +
    '<circle cx="12" cy="2.5" r="1"/>' +
    '<rect x="4" y="7" width="16" height="12" rx="4"/>' +
    '<circle cx="9.2" cy="12.5" r="1.2" fill="currentColor" stroke="none"/>' +
    '<circle cx="14.8" cy="12.5" r="1.2" fill="currentColor" stroke="none"/>' +
    '<path d="M9.5 16h5"/>' +
    '<line x1="2" y1="12" x2="4" y2="12"/>' +
    '<line x1="20" y1="12" x2="22" y2="12"/>' +
    '</svg>';

  window.xyalliaAI = {
    PROVIDERS: PROVIDERS,
    readConfig: readConfig,
    saveConfig: saveConfig,
    detectProviderFromKey: detectProviderFromKey,
    getModelRatesPer1M: getModelRatesPer1M
  };

  function mountWidget() {
    if (document.documentElement.classList.contains('xy-embed')) return;
    if (document.getElementById('xyAiFab')) return;

    const fab = document.createElement('button');
    fab.id = 'xyAiFab';
    fab.type = 'button';
    fab.className = 'xy-ai-fab';
    fab.setAttribute('aria-label', 'Trợ lý AI cá nhân');
    fab.setAttribute('aria-expanded', 'false');
    fab.title = 'Trợ lý AI cá nhân';
    fab.innerHTML = ROBOT_SVG + '<span class="xy-ai-fab-dot" aria-hidden="true"></span>';

    const panel = document.createElement('section');
    panel.id = 'xyAiPanel';
    panel.className = 'xy-ai-panel';
    panel.hidden = true;
    panel.setAttribute('aria-label', 'Trợ lý AI cá nhân');
    panel.innerHTML =
      '<div class="xy-ai-head">' +
        '<div class="xy-ai-title-wrap">' +
          '<div class="xy-ai-title-meta">' +
            '<span class="xy-ai-title">Trợ lý AI cá nhân</span>' +
            '<span class="xy-ai-sub" id="xyAiSub"></span>' +
          '</div>' +
        '</div>' +
        '<div class="xy-ai-head-actions">' +
          '<button type="button" class="xy-ai-icon-btn" id="xyAiOpenSettings" title="Cài đặt API Key" style="width:auto;padding:0 8px;font-size:11.5px;font-weight:700">Key</button>' +
          '<button type="button" class="xy-ai-icon-btn" id="xyAiClear" title="Xóa đoạn chat" style="width:auto;padding:0 8px;font-size:11.5px;font-weight:700">Xóa</button>' +
          '<button type="button" class="xy-ai-icon-btn" id="xyAiClose" title="Đóng">×</button>' +
        '</div>' +
      '</div>' +
      '<div class="xy-ai-model-bar" id="xyAiModelBar" hidden>' +
        '<div class="xy-ai-model-dropdown" id="xyAiModelDropdown">' +
          '<button type="button" class="xy-ai-model-trigger" id="xyAiModelTrigger" aria-haspopup="listbox" aria-expanded="false">' +
            '<span class="xy-ai-model-trigger-label" id="xyAiModelLabel"></span>' +
            '<span class="xy-ai-model-chevron" aria-hidden="true">▾</span>' +
          '</button>' +
          '<div class="xy-ai-model-menu" id="xyAiModelMenu" role="listbox" hidden></div>' +
        '</div>' +
        '<button type="button" class="xy-ai-model-refresh" id="xyAiModelRefresh" title="Tải danh sách model từ API Key">Tải model</button>' +
      '</div>' +
      '<div class="xy-ai-body" id="xyAiBody"></div>' +
      '<div class="xy-ai-usage-bar" id="xyAiUsageBar" hidden>' +
        '<span id="xyAiUsageText"></span>' +
        '<span id="xyAiQuotaText"></span>' +
      '</div>' +
      '<form class="xy-ai-foot" id="xyAiForm">' +
        '<textarea class="xy-ai-input" id="xyAiInput" rows="1" placeholder="Nhập câu hỏi... (Enter để gửi)"></textarea>' +
        '<button type="submit" class="xy-ai-send" id="xyAiSend">Gửi</button>' +
      '</form>';

    document.body.append(fab, panel);

    const subEl = panel.querySelector('#xyAiSub');
    const modelBarEl = panel.querySelector('#xyAiModelBar');
    const modelDropdownEl = panel.querySelector('#xyAiModelDropdown');
    const modelTriggerEl = panel.querySelector('#xyAiModelTrigger');
    const modelLabelEl = panel.querySelector('#xyAiModelLabel');
    const modelMenuEl = panel.querySelector('#xyAiModelMenu');
    const modelRefreshBtn = panel.querySelector('#xyAiModelRefresh');
    const bodyEl = panel.querySelector('#xyAiBody');
    const usageBarEl = panel.querySelector('#xyAiUsageBar');
    const usageTextEl = panel.querySelector('#xyAiUsageText');
    const quotaTextEl = panel.querySelector('#xyAiQuotaText');
    const formEl = panel.querySelector('#xyAiForm');
    const inputEl = panel.querySelector('#xyAiInput');
    const sendEl = panel.querySelector('#xyAiSend');
    const settingsBtn = panel.querySelector('#xyAiOpenSettings');
    const clearBtn = panel.querySelector('#xyAiClear');
    const closeBtn = panel.querySelector('#xyAiClose');

    let history = readHistory();
    let busy = false;
    let loadingModels = false;

    function openSettingsModal() {
      let targetDoc = document;
      let trigger = document.getElementById('appearanceToggle');
      if (!trigger) {
        const frame = document.querySelector('iframe');
        try {
          if (frame && frame.contentDocument) {
            trigger = frame.contentDocument.getElementById('appearanceToggle');
            if (trigger) targetDoc = frame.contentDocument;
          }
        } catch (_) {}
      }
      if (trigger) {
        trigger.click();
        setTimeout(() => {
          const keyInput = targetDoc.getElementById('xyAiKeyInput');
          if (keyInput) keyInput.focus();
        }, 60);
      }
    }

    function populateModelSelect(models) {
      const cfg = readConfig();
      const detected = resolveProvider(cfg);
      const spec = PROVIDERS[detected] || PROVIDERS.openai;
      const options = [{ value: '', label: 'Tự động (' + spec.defaultModel + ')' }];

      const seen = new Set();
      if (Array.isArray(models)) {
        for (const item of models) {
          const id = typeof item === 'string' ? item : item && item.id;
          const tier = typeof item === 'object' && item && item.tier ? ' · ' + item.tier : '';
          if (!id || seen.has(id)) continue;
          seen.add(id);
          options.push({ value: id, label: id + tier });
        }
      }
      if (cfg.model && !seen.has(cfg.model)) {
        options.push({ value: cfg.model, label: cfg.model });
      }

      const currentVal = cfg.model || '';
      const activeOpt = options.find((o) => o.value === currentVal) || options[0];
      modelLabelEl.textContent = activeOpt.label;
      modelTriggerEl.title = activeOpt.label;
      modelMenuEl.innerHTML = '';

      for (const item of options) {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.role = 'option';
        const isSelected = item.value === currentVal;
        btn.className = 'xy-ai-model-option' + (isSelected ? ' is-selected' : '');
        btn.setAttribute('aria-selected', String(isSelected));
        btn.innerHTML = '<span class="xy-ai-model-opt-text"></span><span class="xy-ai-model-opt-check" aria-hidden="true">' + (isSelected ? '✓' : '') + '</span>';
        btn.querySelector('.xy-ai-model-opt-text').textContent = item.label;
        btn.onclick = () => {
          modelMenuEl.hidden = true;
          modelTriggerEl.setAttribute('aria-expanded', 'false');
          const latest = readConfig();
          saveConfig({ provider: latest.provider, apiKey: latest.apiKey, model: item.value, baseUrl: latest.baseUrl });
        };
        modelMenuEl.append(btn);
      }
    }

    async function fetchLiveModels(force) {
      const cfg = readConfig();
      if (!cfg.apiKey || loadingModels) return;
      if (!force) {
        const cached = readCachedModels(cfg);
        if (cached) {
          populateModelSelect(cached);
          return;
        }
      }
      loadingModels = true;
      modelRefreshBtn.disabled = true;
      modelRefreshBtn.textContent = 'Đang tải...';
      try {
        const res = await fetch('/api/ai/models', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ provider: cfg.provider, apiKey: cfg.apiKey, baseUrl: cfg.baseUrl })
        });
        const data = await res.json().catch(() => ({}));
        if (res.ok && Array.isArray(data.models) && data.models.length) {
          writeCachedModels(cfg, data.models);
          populateModelSelect(data.models);
        } else {
          populateModelSelect([]);
        }
      } catch (_) {
        populateModelSelect([]);
      } finally {
        loadingModels = false;
        modelRefreshBtn.disabled = false;
        modelRefreshBtn.textContent = 'Tải model';
      }
    }

    function syncUsageBar() {
      const cfg = readConfig();
      if (!cfg.apiKey) {
        usageBarEl.hidden = true;
        return;
      }
      const detected = resolveProvider(cfg);
      const spec = PROVIDERS[detected] || PROVIDERS.openai;
      const activeModel = cfg.model || spec.defaultModel;
      const u = readUsage();
      const rates = getModelRatesPer1M(u.lastModel || activeModel);

      usageBarEl.hidden = false;
      const costText = u.calls && rates ? ' (~' + formatUsd(u.estCostUsd) + ')' : '';
      usageTextEl.textContent = u.calls
        ? 'Hôm nay: ' + formatTokens(u.totalTokens) + ' tokens' + costText
        : 'Hôm nay: 0 tokens';

      if (rates) {
        usageBarEl.title =
          'Đơn giá tham khảo (' + (u.lastModel || activeModel) + '): ' +
          '$' + rates[0] + '/1M token vào · $' + rates[1] + '/1M token ra (gói Free = $0).';
      } else {
        usageBarEl.title = '';
      }

      if (u.remainingRequests != null) {
        quotaTextEl.textContent = u.limitRequests != null
          ? 'Còn: ' + u.remainingRequests + '/' + u.limitRequests + ' lượt'
          : 'Còn: ' + u.remainingRequests + ' lượt';
      } else if (u.lastPrompt || u.lastCompletion) {
        quotaTextEl.textContent = 'Vừa gửi: ' + u.lastPrompt + ' in / ' + u.lastCompletion + ' out';
      } else {
        quotaTextEl.textContent = '';
      }
    }

    function syncHeader() {
      const cfg = readConfig();
      const hasKey = Boolean(cfg.apiKey);
      fab.classList.toggle('has-key', hasKey);
      modelBarEl.hidden = !hasKey;
      if (!hasKey) {
        subEl.textContent = 'Chưa nhập API Key riêng';
        syncUsageBar();
        return;
      }
      const detected = resolveProvider(cfg);
      const spec = PROVIDERS[detected] || PROVIDERS.openai;
      subEl.textContent = spec.label + ' · ' + (cfg.model || spec.defaultModel);
      populateModelSelect(readCachedModels(cfg) || []);
      syncUsageBar();
    }

    function renderMessages() {
      const cfg = readConfig();
      bodyEl.innerHTML = '';
      if (!cfg.apiKey) {
        const box = document.createElement('div');
        box.className = 'xy-ai-empty';
        box.innerHTML =
          '<strong>Dùng AI bằng API Key của riêng bạn</strong>' +
          'Chỉ cần dán API Key (Gemini, Claude, OpenAI, Groq, OpenRouter, xAI, DeepSeek...) vào mục Cài đặt để dùng trực tiếp.' +
          '<div><button type="button" class="xy-ai-empty-btn">Nhập API Key</button></div>';
        box.querySelector('button').onclick = openSettingsModal;
        bodyEl.append(box);
        return;
      }
      if (!history.length) {
        const box = document.createElement('div');
        box.className = 'xy-ai-empty';
        box.innerHTML =
          '<strong>AI cá nhân đã sẵn sàng</strong>' +
          'Bạn có thể đổi model ở thanh trên và xem token + đơn giá ước tính ở thanh dưới.';
        bodyEl.append(box);
        return;
      }
      for (const item of history) {
        const div = document.createElement('div');
        div.className = 'xy-ai-msg ' + (item.role === 'user' ? 'is-user' : item.role === 'error' ? 'is-error' : 'is-assistant');
        if (item.role === 'user') {
          div.textContent = item.content;
        } else {
          div.innerHTML = renderMarkdownLite(item.content);
        }
        bodyEl.append(div);
      }
      if (busy) {
        const typing = document.createElement('div');
        typing.className = 'xy-ai-msg is-assistant';
        typing.textContent = 'Đang xử lý...';
        bodyEl.append(typing);
      }
      bodyEl.scrollTop = bodyEl.scrollHeight;
    }

    function setOpen(open) {
      if (open) {
        window.dispatchEvent(new Event('xyallia:close-notifications'));
      }
      panel.hidden = !open;
      fab.setAttribute('aria-expanded', String(open));
      if (open) {
        syncHeader();
        renderMessages();
        fetchLiveModels(false);
        setTimeout(() => inputEl.focus(), 40);
      }
    }

    fab.onclick = () => setOpen(panel.hidden);
    closeBtn.onclick = () => setOpen(false);
    settingsBtn.onclick = openSettingsModal;
    modelRefreshBtn.onclick = () => fetchLiveModels(true);
    modelTriggerEl.onclick = (e) => {
      e.stopPropagation();
      const willOpen = modelMenuEl.hidden;
      modelMenuEl.hidden = !willOpen;
      modelTriggerEl.setAttribute('aria-expanded', String(willOpen));
    };
    document.addEventListener('pointerdown', (e) => {
      if (!modelMenuEl.hidden && !modelDropdownEl.contains(e.target)) {
        modelMenuEl.hidden = true;
        modelTriggerEl.setAttribute('aria-expanded', 'false');
      }
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !modelMenuEl.hidden) {
        modelMenuEl.hidden = true;
        modelTriggerEl.setAttribute('aria-expanded', 'false');
      }
    });
    clearBtn.onclick = () => {
      history = [];
      saveHistory(history);
      renderMessages();
    };

    inputEl.addEventListener('input', () => {
      inputEl.style.height = 'auto';
      inputEl.style.height = Math.min(110, inputEl.scrollHeight) + 'px';
    });

    inputEl.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        formEl.requestSubmit();
      }
    });

    formEl.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (busy) return;
      const cfg = readConfig();
      if (!cfg.apiKey) {
        openSettingsModal();
        return;
      }
      const text = inputEl.value.trim();
      if (!text) return;

      history.push({ role: 'user', content: text });
      saveHistory(history);
      inputEl.value = '';
      inputEl.style.height = 'auto';
      busy = true;
      sendEl.disabled = true;
      renderMessages();

      try {
        const apiMessages = history.filter((m) => m.role === 'user' || m.role === 'assistant');
        const res = await fetch('/api/ai/chat', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            provider: cfg.provider,
            apiKey: cfg.apiKey,
            model: cfg.model,
            baseUrl: cfg.baseUrl,
            messages: apiMessages
          })
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok || !data.reply) {
          history.push({ role: 'error', content: data.error || 'Không nhận được phản hồi từ AI.' });
        } else {
          if (data.provider && data.model) {
            const spec = PROVIDERS[data.provider] || PROVIDERS.custom;
            subEl.textContent = spec.label + ' · ' + data.model;
          }
          recordUsage(data.usage, data.rateLimit, data.model || cfg.model);
          syncUsageBar();
          history.push({ role: 'assistant', content: data.reply });
          saveHistory(history);
        }
      } catch (_) {
        history.push({ role: 'error', content: 'Lỗi kết nối mạng tới máy chủ.' });
      } finally {
        busy = false;
        sendEl.disabled = false;
        renderMessages();
        inputEl.focus();
      }
    });

    window.addEventListener('xyallia-aiconfigchanged', () => {
      syncHeader();
      if (!panel.hidden) {
        renderMessages();
        fetchLiveModels(false);
      }
    });
    window.addEventListener('storage', (e) => {
      if (e.key === CONFIG_KEY) {
        syncHeader();
        if (!panel.hidden) renderMessages();
      }
    });

    syncHeader();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mountWidget);
  } else {
    mountWidget();
  }
})();
