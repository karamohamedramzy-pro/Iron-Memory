// الوضع الليلي/النهاري: زر في الشريط العلوي يبدّل السمة data-theme على <html>
// ويحفظ الاختيار في localStorage (تُقرأ عند كل تحميل في <head> قبل رسم الصفحة).
(function () {
  var btn = document.getElementById('themeToggle');
  if (!btn) return;
  var icon = document.getElementById('themeIcon');
  var label = document.getElementById('themeLabel');

  function isDark() {
    return document.documentElement.getAttribute('data-theme') === 'dark';
  }

  function sync() {
    var dark = isDark();
    var text = dark ? btn.getAttribute('data-day-label') : btn.getAttribute('data-night-label');
    if (icon) icon.innerHTML = dark ? '&#9728;' : '&#9790;';
    if (label) label.textContent = text;
    btn.title = text;
    btn.setAttribute('aria-label', text);
  }

  btn.addEventListener('click', function () {
    if (isDark()) {
      document.documentElement.removeAttribute('data-theme');
      try { localStorage.setItem('iron-theme', 'light'); } catch (e) { /* تجاهل */ }
    } else {
      document.documentElement.setAttribute('data-theme', 'dark');
      try { localStorage.setItem('iron-theme', 'dark'); } catch (e) { /* تجاهل */ }
    }
    sync();
  });

  sync();
})();
