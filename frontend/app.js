const state = {
  token: sessionStorage.getItem('token') || '',
  user: JSON.parse(sessionStorage.getItem('user') || 'null'),
};

const $ = (id) => document.getElementById(id);

function showMessage(text, isError = false) {
  const el = $('status-banner');
  el.textContent = text;
  el.className = `banner ${isError ? 'error' : 'ok'}`;
  el.hidden = false;
}

function clearMessage() {
  $('status-banner').hidden = true;
}

function formatIdr(amount) {
  return new Intl.NumberFormat('id-ID', {
    style: 'currency',
    currency: 'IDR',
    maximumFractionDigits: 0,
  }).format(Number(amount || 0));
}

function makeIdempotencyKey() {
  if (window.crypto && typeof window.crypto.randomUUID === 'function') {
    return `ref-${window.crypto.randomUUID()}`;
  }
  return `ref-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

async function apiFetch(path, options = {}) {
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request gagal (HTTP ${res.status})`);
  }
  return data;
}

function saveSession(token, user) {
  state.token = token;
  state.user = user;
  sessionStorage.setItem('token', token);
  sessionStorage.setItem('user', JSON.stringify(user));
}

function logout() {
  state.token = '';
  state.user = null;
  sessionStorage.removeItem('token');
  sessionStorage.removeItem('user');
  renderAuthView();
}

function renderAuthView() {
  const loggedIn = Boolean(state.token && state.user);
  $('auth-panel').hidden = loggedIn;
  $('app-panel').hidden = !loggedIn;
  $('logout-btn').hidden = !loggedIn;
  if (loggedIn) {
    $('user-badge').textContent = `${state.user.username} (${state.user.role})`;
    $('reconcile-btn').hidden = state.user.role !== 'admin';
    refreshDashboard();
  } else {
    $('user-badge').textContent = '';
  }
}

function cell(text, className = '') {
  const td = document.createElement('td');
  td.textContent = text;
  if (className) td.className = className;
  return td;
}

function renderOrders(orders) {
  const tbody = $('orders-tbody');
  tbody.replaceChildren();
  if (!orders.length) {
    const tr = document.createElement('tr');
    const td = cell('Belum ada order.', 'muted');
    td.colSpan = 6;
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  for (const order of orders) {
    const tr = document.createElement('tr');
    const remaining = order.amount_idr - order.refunded_idr;
    tr.appendChild(cell(`#${order.id}`));
    const itemTd = document.createElement('td');
    itemTd.innerHTML = `${order.item_name} (${order.username})`;
    tr.appendChild(itemTd);
    tr.appendChild(cell(formatIdr(order.amount_idr)));
    tr.appendChild(cell(formatIdr(order.refunded_idr)));

    const statusTd = document.createElement('td');
    const pill = document.createElement('span');
    pill.className = `pill pill-${order.status}`;
    pill.textContent = order.status;
    statusTd.appendChild(pill);
    tr.appendChild(statusTd);

    const actionTd = document.createElement('td');
    if (remaining > 0) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'btn-secondary btn-sm';
      btn.textContent = 'Refund';
      btn.addEventListener('click', async () => {
        const input = window.prompt(
          `Nominal refund untuk Order #${order.id} (sisa ${formatIdr(remaining)}):`,
          String(remaining)
        );
        if (!input) return;
        const amount = Number(input);
        if (!Number.isInteger(amount) || amount <= 0) {
          showMessage('Nominal refund harus bilangan bulat positif.', true);
          return;
        }
        try {
          const result = await apiFetch(`/api/orders/${order.id}/refund`, {
            method: 'POST',
            body: JSON.stringify({
              amount_idr: amount,
              idempotency_key: makeIdempotencyKey(),
            }),
          });
          showMessage(
            result.idempotent_replay
              ? `Refund #${result.refund_id} terdeteksi sebagai replay idempoten.`
              : `Refund ${formatIdr(result.amount_idr)} berhasil untuk Order #${order.id}.`
          );
          await refreshDashboard();
        } catch (err) {
          showMessage(err.message, true);
        }
      });
      actionTd.appendChild(btn);
    } else {
      actionTd.textContent = 'Selesai';
      actionTd.className = 'muted';
    }
    tr.appendChild(actionTd);
    tbody.appendChild(tr);
  }
}

function renderRefundLogs(logs) {
  const tbody = $('refunds-tbody');
  tbody.replaceChildren();
  if (!logs.length) {
    const tr = document.createElement('tr');
    const td = cell('Belum ada riwayat refund.', 'muted');
    td.colSpan = 5;
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }
  for (const log of logs) {
    const tr = document.createElement('tr');
    tr.appendChild(cell(`#${log.order_id} (${log.item_name})`));
    tr.appendChild(cell(formatIdr(log.amount_idr)));
    tr.appendChild(cell(log.actor_name));
    tr.appendChild(cell(log.idempotency_key, 'mono'));
    tr.appendChild(cell(log.status));
    tbody.appendChild(tr);
  }
}

async function refreshDashboard() {
  try {
    const [orders, refunds] = await Promise.all([
      apiFetch('/api/orders'),
      apiFetch('/api/refunds'),
    ]);
    renderOrders(orders);
    renderRefundLogs(refunds);
  } catch (err) {
    if (err.message.includes('token') || err.message.includes('401') || err.message.includes('kedaluwarsa')) {
      logout();
    }
    showMessage(err.message, true);
  }
}

$('auth-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  clearMessage();
  const mode = event.submitter ? event.submitter.dataset.mode : 'login';
  const username = $('username-input').value.trim();
  const password = $('password-input').value;

  try {
    if (mode === 'register') {
      await apiFetch('/api/auth/register', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });
      showMessage('Akun berhasil dibuat. Silakan klik Login.');
      return;
    }
    const data = await apiFetch('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    });
    saveSession(data.access_token, data.user);
    $('password-input').value = '';
    renderAuthView();
  } catch (err) {
    showMessage(err.message, true);
  }
});

$('order-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  clearMessage();
  const item_name = $('item-input').value.trim();
  const amount_idr = Number($('amount-input').value);
  try {
    const created = await apiFetch('/api/orders', {
      method: 'POST',
      body: JSON.stringify({ item_name, amount_idr }),
    });
    $('item-input').value = '';
    $('amount-input').value = '';
    showMessage(`Order #${created.id} (${created.item_name}) berhasil dibuat.`);
    await refreshDashboard();
  } catch (err) {
    showMessage(err.message, true);
  }
});

$('refresh-btn').addEventListener('click', () => {
  clearMessage();
  refreshDashboard();
});

$('reconcile-btn').addEventListener('click', async () => {
  clearMessage();
  try {
    const res = await apiFetch('/api/batch/reconcile', { method: 'POST' });
    showMessage(`Rekonsiliasi selesai: ${res.processed} sukses, ${res.failed} gagal dari ${res.total_pending} pending.`);
    await refreshDashboard();
  } catch (err) {
    showMessage(err.message, true);
  }
});

$('logout-btn').addEventListener('click', logout);
renderAuthView();
