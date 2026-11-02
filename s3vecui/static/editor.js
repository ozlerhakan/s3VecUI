let mods = null;

async function load() {
  if (mods) return mods;
  const [cm, lang, theme, state, view] = await Promise.all([
    // Caret ranges match the ranges esm.sh resolves for codemirror's own deps,
    // so every module shares one @codemirror/state instance.
    import('https://esm.sh/codemirror@6.0.1'),
    import('https://esm.sh/@codemirror/lang-json@^6.0.0'),
    import('https://esm.sh/@codemirror/theme-one-dark@^6.0.0'),
    import('https://esm.sh/@codemirror/state@^6.0.0'),
    import('https://esm.sh/@codemirror/view@^6.0.0'),
  ]);
  mods = { cm, lang, theme, state, view };
  return mods;
}

function mount(textarea, { cm, lang, theme, state, view }) {
  const submit = view.keymap.of([{
    key: 'Mod-Enter',
    run: (v) => { v.dom.closest('form')?.requestSubmit(); return true; },
  }]);
  const sync = view.EditorView.updateListener.of((u) => {
    if (u.docChanged) textarea.value = u.state.doc.toString();
  });
  const blur = view.EditorView.domEventHandlers({
    blur: () => textarea.dispatchEvent(new Event('change', { bubbles: true })),
  });
  const exts = [state.Prec.highest(submit), cm.basicSetup, lang.json(), sync, blur];
  if (document.documentElement.classList.contains('dark')) exts.push(theme.oneDark);
  const editor = new view.EditorView({
    doc: textarea.value,
    extensions: exts,
    parent: textarea.parentElement,
  });
  editor.dom.style.height = getComputedStyle(textarea).height;
  editor.dom.style.minHeight = '6rem';
  textarea.classList.add('hidden');
  textarea.insertAdjacentElement('beforebegin', editor.dom);
  window.S3V.editors.set(textarea, editor);
}

window.S3V.mountEditors = async function (root) {
  const targets = [...(root || document).querySelectorAll('textarea[data-editor]')].filter((t) => !window.S3V.editors.has(t));
  if (!targets.length) return;
  try {
    const m = await load();
    targets.forEach((t) => mount(t, m));
  } catch (err) {
    console.warn('CodeMirror unavailable, using plain textareas', err);
  }
};

window.S3V.mountEditors(document);
