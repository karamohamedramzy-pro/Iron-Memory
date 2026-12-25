// صفحة «من نحن»: زر نسخ رابط التطبيق (الموجود تحت رمز QR).
// يُستعمل Clipboard API إن توفر، وإلا يرجع للأسلوب الكلاسيكي
// (تحديد النص + execCommand) ليعمل على الهواتف القديمة أيضاً.
document.addEventListener("DOMContentLoaded", function () {
  var btn = document.getElementById("copyAppLinkBtn");
  if (!btn) { return; }
  var input = document.getElementById("appLinkInput");
  var msg = document.getElementById("copyMsg");
  function done(ok) {
    if (msg) {
      msg.textContent = ok ? btn.getAttribute("data-ok") : btn.getAttribute("data-fail");
    }
  }
  btn.addEventListener("click", function () {
    function fallbackCopy() {
      var ok = false;
      try {
        input.select();
        input.setSelectionRange(0, input.value.length);
        ok = document.execCommand("copy");
      } catch (e) { ok = false; }
      done(ok);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(input.value).then(function () { done(true); }, fallbackCopy);
    } else {
      fallbackCopy();
    }
  });
});
