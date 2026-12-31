// لوحة مهام اليوم: زر «انسخ المهام القديمة الآن» ينسخ نص المهام القديمة
// المؤرخة إلى الحافظة قبل حذفها نهائياً (لا تُحذف بصمت أبداً).
(function () {
  var btn = document.getElementById('copyStaleBtn');
  if (!btn) return;
  var list = btn.closest('.stale-warning').querySelector('.stale-list');
  if (!list) return;

  function copyText(text, done) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done, function () { fallback(); });
    } else {
      fallback();
    }
    function fallback() {
      var ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand('copy'); } catch (e) { /* خيار النسخ اليدوي باقٍ */ }
      document.body.removeChild(ta);
      done();
    }
  }

  btn.addEventListener('click', function () {
    var lines = [];
    list.querySelectorAll('li').forEach(function (li) {
      lines.push(li.textContent.replace(/\s+/g, ' ').trim());
    });
    var original = btn.textContent;
    copyText(lines.join('\n'), function () {
      btn.textContent = btn.getAttribute('data-copied-label') || original;
      setTimeout(function () { btn.textContent = btn.getAttribute('data-copy-label') || original; }, 2500);
    });
  });
})();
