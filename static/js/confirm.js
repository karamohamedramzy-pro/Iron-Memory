// تأكيدات الواجهة: الحذف، إلغاء المشاركة، والإرسال/الجلب الخارجي.
(function () {
  document.querySelectorAll('.confirm-delete').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (!confirm('هل أنت متأكد من حذف هذا العنصر؟ لا يمكن التراجع.')) e.preventDefault();
    });
  });
  document.querySelectorAll('.confirm-unshare').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (!confirm('سيتم إلغاء مشاركة هذه الملاحظة مع هذا الشخص. متابعة؟')) e.preventDefault();
    });
  });
  var pushForm = document.querySelector('.confirm-push');
  if (pushForm) {
    pushForm.addEventListener('submit', function (e) {
      if (!confirm('سيتم إرسال كل بياناتك إلى الخادم الخارجي المُعدّ في الإعدادات. متابعة؟')) e.preventDefault();
    });
  }
  var pullForm = document.querySelector('.confirm-pull');
  if (pullForm) {
    pullForm.addEventListener('submit', function (e) {
      if (!confirm('سيتم جلب البيانات من الخادم الخارجي واستيرادها محلياً. قد تتكرر السجلات. متابعة؟')) e.preventDefault();
    });
  }
})();
