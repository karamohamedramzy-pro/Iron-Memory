// استمارة النسخة الخاصة: عند الإرسال تُبنى رسالة واتساب جاهزة من الحقول
// (البيانات المعبأة تلقائياً من الحساب + الاسم والهاتف الثاني والرسالة)
// وتُفتح محادثة واتساب مع رقم المبرمج دون إعادة تحميل الصفحة.
(function () {
  var form = document.getElementById('customForm');
  if (!form) return;
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var lines = [
      'طلب نسخة خاصة من تطبيق الذاكرة الحديدية',
      'الاسم الكامل: ' + (form.full_name.value || ''),
      'البريد الإلكتروني: ' + (form.email.value || ''),
      'رقم الهاتف: ' + (form.phone.value || ''),
      'رقم هاتف ثانٍ: ' + (form.phone2.value || ''),
      'الخدمات المطلوبة:',
      (form.message.value || '')
    ];
    var url = 'https://wa.me/2135607998?text=' + encodeURIComponent(lines.join('\n'));
    window.open(url, '_blank');
  });
})();
