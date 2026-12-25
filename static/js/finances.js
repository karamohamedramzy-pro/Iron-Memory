// لوحة «صافي الشهر» في صفحة المالية: مخفية افتراضياً وتُفتح عند الضغط على الزر.
// عند إرسال نموذج الشهر تعود الصفحة من الخادم واللوحة مفتوحة مع النتيجة.
(function () {
  var btn = document.getElementById('monthNetToggle');
  var panel = document.getElementById('monthNetPanel');
  if (!btn || !panel) return;
  btn.addEventListener('click', function () {
    var open = panel.classList.toggle('open');
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
  });
})();
