// theme.js — Dark/Light Mode Toggle for StudyMind AI
(function () {
  var STORAGE_KEY = 'sm_theme';
  var root = document.documentElement;

  function getPreferred() {
    var stored = localStorage.getItem(STORAGE_KEY);
    if (stored === 'light' || stored === 'dark') return stored;
    return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
  }

  function applyTheme(theme) {
    root.setAttribute('data-theme', theme);
    localStorage.setItem(STORAGE_KEY, theme);
    updateBtn(theme);
  }

  function updateBtn(theme) {
    var btns = [document.getElementById('themeToggle'), document.getElementById('loginThemeToggle')];
    btns.forEach(function(btn) {
      if (!btn) return;
      if (theme === 'dark') {
        btn.innerHTML = '<span class="theme-icon">\u2600\ufe0f</span><span class="theme-label">Light</span>';
        btn.title = 'Switch to Light Mode';
      } else {
        btn.innerHTML = '<span class="theme-icon">\uD83C\uDF19</span><span class="theme-label">Dark</span>';
        btn.title = 'Switch to Dark Mode';
      }
    });
  }

  function toggleTheme() {
    var current = root.getAttribute('data-theme') || 'dark';
    applyTheme(current === 'dark' ? 'light' : 'dark');
  }

  // Apply immediately to avoid flash
  applyTheme(getPreferred());

  // Wire button after DOM ready
  document.addEventListener('DOMContentLoaded', function () {
    applyTheme(getPreferred()); // re-apply after full parse
    var btns = [document.getElementById('themeToggle'), document.getElementById('loginThemeToggle')];
    btns.forEach(function(btn) {
      if (btn) btn.addEventListener('click', toggleTheme);
    });
  });

  // Expose globally
  window.toggleTheme = toggleTheme;
  window.applyTheme = applyTheme;
})();
