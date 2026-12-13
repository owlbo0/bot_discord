(function () {
  'use strict';

  const POLL_INTERVAL_MS = 60000;

  const MEGAPHONE_SVG =
    '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">' +
    '<path d="M18.5 3.6c-.45-.23-1-.16-1.38.18C14.7 5.95 11.75 7.2 8.4 7.2H6a3 3 0 0 0-3 3v2.6a3 3 0 0 0 2.5 2.96l.85 3.64A1.5 1.5 0 0 0 7.81 20.5h1.52a1.5 1.5 0 0 0 1.45-1.88l-.68-2.67c2.92.25 5.44 1.45 7.02 2.86.38.34.93.41 1.38.18.46-.23.75-.7.75-1.22V4.82c0-.52-.29-.99-.75-1.22ZM8.9 18.7H8l-.62-2.65h.9l.62 2.65ZM21 9.25a.75.75 0 0 0-.75.75v3a.75.75 0 0 0 1.5 0v-3a.75.75 0 0 0-.75-.75Z"/>' +
    '</svg>';

  const KIND_ICONS = {
    goal:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<circle cx="12" cy="12" r="9"/><path d="m8.5 12.5 2.3 2.3 4.7-5.1"/></svg>',
    streak:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M13 2 4 14h7l-1 8 10-12h-7l0-8Z"/></svg>',
    note:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<rect x="4" y="3" width="16" height="18" rx="3"/><path d="M8 9h8M8 13h8M8 17h5"/></svg>',
    study:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>',
    pomo:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 1.5M9 2h6M12 2v3"/></svg>',
    record:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M12 21a7 7 0 0 0 7-7c0-3.5-3.5-8.2-6.2-11.2a1 1 0 0 0-1.6 0C8.5 5.8 5 10.5 5 14a7 7 0 0 0 7 7Z"/></svg>',
    done:
      '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' +
      '<path d="M20 6 9 17l-5-5"/></svg>',
  };

  function getAuthToken() {
    try {
      return new URLSearchParams(location.search).get('token') || '';
    } catch (_) {
      return '';
    }
  }

  function apiUrl(path) {
    const tok = getAuthToken();
    return tok ? path + '?token=' + encodeURIComponent(tok) : path;
  }

  function mount() {
    if (window.__xyNotifMounted) return;
    window.__xyNotifMounted = true;

    const panel = document.createElement('div');
    panel.className = 'xy-notif-embedded';
    panel.setAttribute('aria-label', 'Danh sách thông báo');
    panel.innerHTML =
      '<div class="xy-notif-subbar">' +
        '<div class="xy-notif-tabs">' +
          '<button type="button" class="xy-notif-tab active" data-filter="all">Tất cả</button>' +
          '<button type="button" class="xy-notif-tab" data-filter="today">Hôm nay</button>' +
        '</div>' +
        '<div class="xy-notif-head-actions">' +
          '<button type="button" class="xy-notif-action-btn" id="xyNotifReadAll">Đã đọc</button>' +
          '<button type="button" class="xy-notif-action-btn" id="xyNotifClearAll" title="Xoá toàn bộ thông báo">Xoá hết</button>' +
        '</div>' +
      '</div>' +
      '<div class="xy-notif-list" id="xyNotifList"><div class="xy-notif-empty">Đang tải thông báo...</div></div>';

    function attachToHost() {
      const host = document.getElementById('xyAiNotifHost');
      if (host && panel.parentNode !== host) {
        host.innerHTML = '';
        host.appendChild(panel);
      }
    }
    attachToHost();
    window.addEventListener('xyallia:ai-panel-ready', attachToHost);

    const listEl = panel.querySelector('#xyNotifList');
    const readAllBtn = panel.querySelector('#xyNotifReadAll');
    const clearAllBtn = panel.querySelector('#xyNotifClearAll');
    const tabBtns = Array.from(panel.querySelectorAll('.xy-notif-tab'));

    let items = [];
    let unreadCount = 0;
    let activeFilter = 'all';
    let isFetching = false;
    let knownTopId = null;

    function isNotifTabVisible() {
      const host = document.getElementById('xyAiNotifHost');
      const aiPanel = document.getElementById('xyAiPanel');
      return Boolean(host && !host.hidden && aiPanel && !aiPanel.hidden);
    }

    function updateBadge() {
      window.dispatchEvent(new CustomEvent('xyallia:notif-count', { detail: { count: unreadCount } }));
    }

    function renderList() {
      const visible = activeFilter === 'today' ? items.filter(it => it.isToday) : items;
      listEl.innerHTML = '';
      if (!visible.length) {
        const empty = document.createElement('div');
        empty.className = 'xy-notif-empty';
        empty.textContent =
          activeFilter === 'today'
            ? 'Hôm nay chưa có mục nào hoàn thành.'
            : 'Chưa có thông báo nào. Khi bạn hoàn thành mục tiêu, Pomodoro, Note hoặc Ghi nhận, thông báo sẽ hiện tại đây.';
        listEl.append(empty);
        return;
      }
      for (const it of visible) {
        const card = document.createElement('article');
        card.className = 'xy-notif-card' + (it.unread ? ' is-unread' : '');

        const iconBox = document.createElement('div');
        const kind = KIND_ICONS[it.kind] ? it.kind : 'done';
        iconBox.className = 'xy-notif-card-icon kind-' + kind;
        iconBox.innerHTML = KIND_ICONS[kind];

        const body = document.createElement('div');
        body.className = 'xy-notif-card-body';

        const title = document.createElement('div');
        title.className = 'xy-notif-card-title';
        title.textContent = it.title || 'Đã hoàn thành';

        const sub = document.createElement('div');
        sub.className = 'xy-notif-card-sub';
        sub.textContent = it.subtitle || '';
        if (!it.subtitle) sub.hidden = true;

        const foot = document.createElement('div');
        foot.className = 'xy-notif-card-foot';

        const tm = document.createElement('span');
        tm.className = 'xy-notif-card-time';
        tm.textContent = it.timeLabel || '';

        const bd = document.createElement('span');
        bd.className = 'xy-notif-card-badge';
        bd.textContent = it.badge || 'Đã xong';

        foot.append(tm, bd);
        body.append(title, sub, foot);

        const delBtn = document.createElement('button');
        delBtn.type = 'button';
        delBtn.className = 'xy-notif-card-del';
        delBtn.setAttribute('aria-label', 'Xoá thông báo này');
        delBtn.title = 'Xoá thông báo';
        delBtn.textContent = '×';
        delBtn.addEventListener('click', (ev) => {
          ev.stopPropagation();
          dismissItem(it.id);
        });

        card.append(iconBox, body, delBtn);
        listEl.append(card);
      }
    }

    async function dismissItem(notifId) {
      if (!notifId) return;
      const target = items.find(x => x.id === notifId);
      items = items.filter(x => x.id !== notifId);
      if (target && target.unread) {
        unreadCount = Math.max(0, unreadCount - 1);
        updateBadge();
      }
      renderList();
      try {
        await fetch(apiUrl('/api/notifications/dismiss'), {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ id: notifId }),
        });
      } catch (_) {}
    }

    async function clearAll() {
      if (!items.length) return;
      items = [];
      unreadCount = 0;
      updateBadge();
      renderList();
      try {
        await fetch(apiUrl('/api/notifications/clear'), {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: '{}',
        });
      } catch (_) {}
    }

    async function fetchNotifications() {
      if (isFetching) return;
      isFetching = true;
      try {
        const res = await fetch(apiUrl('/api/notifications'), { credentials: 'same-origin' });
        if (!res.ok) return;
        const data = await res.json();
        if (Array.isArray(data.items)) {
          const newest = data.items[0];
          const hadPrev = knownTopId !== null;
          if (newest && newest.id) {
            if (hadPrev && newest.id !== knownTopId && newest.unread && newest.isToday) {
              window.dispatchEvent(new CustomEvent('xyallia:mascot-celebrate', { detail: newest }));
            }
            knownTopId = newest.id;
          } else if (!hadPrev) {
            knownTopId = '';
          }
          items = data.items;
          unreadCount = Number(data.unreadCount) || 0;
          updateBadge();
          renderList();
        }
      } catch (_) {
        // Keep last state silently on network hiccup
      } finally {
        isFetching = false;
      }
    }

    async function markAllRead() {
      unreadCount = 0;
      items = items.map(it => Object.assign({}, it, { unread: false }));
      updateBadge();
      renderList();
      try {
        await fetch(apiUrl('/api/notifications/read'), {
          method: 'POST',
          credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json' },
          body: '{}',
        });
      } catch (_) {}
    }

    async function pushNotification(detail) {
      if (!detail || !detail.title) {
        fetchNotifications();
        return;
      }
      window.dispatchEvent(new CustomEvent('xyallia:mascot-celebrate', { detail }));
      if (detail.persist !== false) {
        try {
          const res = await fetch(apiUrl('/api/notifications'), {
            method: 'POST',
            credentials: 'same-origin',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              title: detail.title,
              subtitle: detail.subtitle || '',
              kind: detail.kind || 'done',
              badge: detail.badge || 'Đã xong',
            }),
          });
          if (res.ok) {
            const data = await res.json();
            if (data && data.item) {
              knownTopId = data.item.id || knownTopId;
              items = [data.item].concat(items).slice(0, 30);
              if (!isNotifTabVisible()) {
                unreadCount += 1;
                updateBadge();
              }
              renderList();
              return;
            }
          }
        } catch (_) {}
      }
      const nowItem = {
        id: 'local:' + Date.now(),
        kind: detail.kind || 'done',
        title: String(detail.title),
        subtitle: String(detail.subtitle || ''),
        badge: String(detail.badge || 'Đã xong'),
        ts: Math.floor(Date.now() / 1000),
        unread: !isNotifTabVisible(),
        isToday: true,
        timeLabel: 'Vừa xong',
      };
      knownTopId = nowItem.id;
      items = [nowItem].concat(items).slice(0, 30);
      if (!isNotifTabVisible()) {
        unreadCount += 1;
        updateBadge();
      }
      renderList();
    }

    readAllBtn.addEventListener('click', () => markAllRead());
    clearAllBtn.addEventListener('click', () => clearAll());

    tabBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        activeFilter = btn.dataset.filter || 'all';
        tabBtns.forEach(b => b.classList.toggle('active', b === btn));
        renderList();
      });
    });

    window.addEventListener('xyallia:notif-tab-opened', () => {
      attachToHost();
      renderList();
      fetchNotifications();
    });

    window.addEventListener('xyallia:notify', (e) => {
      pushNotification(e && e.detail ? e.detail : null);
    });

    window.addEventListener('xyallia:refresh-notifications', () => {
      fetchNotifications();
    });

    window.addEventListener('message', (e) => {
      if (e.origin !== location.origin || !e.data || typeof e.data !== 'object') return;
      if (e.data.type === 'xyallia-notify') {
        pushNotification(e.data.detail || null);
      } else if (e.data.type === 'xyallia-refresh-notifications') {
        fetchNotifications();
      }
    });

    fetchNotifications();
    setInterval(() => {
      if (!document.hidden) fetchNotifications();
    }, POLL_INTERVAL_MS);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount);
  } else {
    mount();
  }
})();
