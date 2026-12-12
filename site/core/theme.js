// Apply the saved preference before the first paint.
(() => {
  const key = 'rankings-theme';
  const system = matchMedia('(prefers-color-scheme: dark)');
  let preference = 'system';
  try {
    const saved = localStorage.getItem(key);
    if (saved === 'light' || saved === 'dark') preference = saved;
  } catch { /* Storage may be disabled. */ }

  function apply() {
    const theme = preference === 'system' ? (system.matches ? 'dark' : 'light') : preference;
    document.documentElement.style.colorScheme = theme;
    for (const meta of document.querySelectorAll('meta[name="theme-color"]')) {
      meta.dataset.scheme ||= meta.media;
      meta.media = meta.dataset.scheme.includes(theme) ? 'all' : 'not all';
    }
  }
  apply();
  system.addEventListener('change', apply);
  document.addEventListener('DOMContentLoaded', () => {
    const picker = document.createElement('select');
    picker.className = 'theme-picker';
    picker.setAttribute('aria-label', 'Color theme');
    for (const label of ['System', 'Light', 'Dark']) {
      picker.add(new Option(label, label.toLowerCase()));
    }
    picker.value = preference;
    picker.onchange = () => {
      preference = picker.value;
      try { localStorage.setItem(key, preference); } catch { /* Use for this page. */ }
      apply();
    };
    document.querySelector('.site-header nav')?.append(picker);
  });
})();
