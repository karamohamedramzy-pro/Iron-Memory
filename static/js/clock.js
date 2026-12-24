// ساعة الصفحة الرئيسية الحية: التاريخ والساعة (ساعة:دقائق:ثوانٍ) تتحدث كل ثانية بلغة الواجهة.
(function () {
  var clockEl = document.getElementById('heroClock');
  var dateEl = document.getElementById('heroDate');
  if (!clockEl && !dateEl) return;
  var locales = { ar: 'ar-DZ', en: 'en-GB', fr: 'fr-FR' };
  var loc = locales[document.documentElement.lang] || 'ar-DZ';
  function tick() {
    var now = new Date();
    if (clockEl) clockEl.textContent = now.toLocaleTimeString(loc, { hour12: false });
    if (dateEl) {
      dateEl.textContent = now.toLocaleDateString(loc, {
        weekday: 'long', day: 'numeric', month: 'long', year: 'numeric'
      });
    }
  }
  tick();
  setInterval(tick, 1000);
})();
