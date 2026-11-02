window.S3V = window.S3V || {};

S3V.toggleDark = function () {
  const dark = document.documentElement.classList.toggle('dark');
  localStorage.theme = dark ? 'dark' : 'light';
};

S3V.editors = new WeakMap();

S3V.setValue = function (textarea, text) {
  const view = S3V.editors.get(textarea);
  if (view) {
    view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: text } });
  }
  textarea.value = text;
  textarea.dispatchEvent(new Event('change', { bubbles: true }));
};

S3V.consoleGo = function (form) {
  const q = new URLSearchParams({ op: form.op.value, bucket: form.bucket.value, index: form.index.value });
  window.location = '/console?' + q;
};

S3V.toast = function (message, kind) {
  const el = document.createElement('div');
  el.className = 'card shadow-lg p-3 flex items-start gap-2 border-l-4 ' + (kind === 'error' ? 'border-l-danger' : 'border-l-success');
  el.innerHTML = '<p class="flex-1"></p><button type="button" class="btn-icon -m-1" aria-label="Dismiss">✕</button>';
  el.querySelector('p').textContent = message;
  el.querySelector('button').onclick = () => el.remove();
  document.getElementById('toasts').appendChild(el);
};

document.addEventListener('htmx:responseError', (e) => {
  S3V.toast('Request failed: ' + e.detail.xhr.status + ' ' + e.detail.xhr.statusText, 'error');
});
document.addEventListener('htmx:sendError', () => S3V.toast('Could not reach the server', 'error'));

document.addEventListener('htmx:afterSettle', (e) => {
  if (S3V.mountEditors) S3V.mountEditors(e.detail.elt);
});
