// الساعة والتاريخ في أعلى الصفحة الرئيسية (الصفحة تُبنى باللغة الحالية).
(function () {
  var dateEl = document.getElementById('homeDate');
  var clockEl = document.getElementById('homeClock');
  if (!dateEl || !clockEl) return;

  var lang = document.documentElement.lang || 'ar-DZ';
  try {
    new Intl.DateTimeFormat(lang).format(new Date());
  } catch (e) {
    lang = 'ar-DZ';
  }
  var region = { 'ar': 'ar-DZ', 'en': 'en-GB', 'fr': 'fr-FR' }[lang.split('-')[0]] || 'en-GB';
  var now = new Date();
  dateEl.textContent = new Intl.DateTimeFormat(region, {
    weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
  }).format(now);
  clockEl.textContent = new Intl.DateTimeFormat(region, {
    hour: '2-digit', minute: '2-digit', second: '2-digit'
  }).format(now);

  function tick() {
    var d = new Date();
    clockEl.textContent = new Intl.DateTimeFormat(region, {
      hour: '2-digit', minute: '2-digit', second: '2-digit'
    }).format(d);
  }
  setInterval(tick, 1000);
})();
