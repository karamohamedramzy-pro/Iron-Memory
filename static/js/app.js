(function () {
  "use strict";

  function openModal(modalId) {
    var modal = document.getElementById(modalId);
    if (!modal) return;
    modal.classList.add("is-open");
    modal.setAttribute("aria-hidden", "false");
    var firstInput = modal.querySelector("input:not([type='hidden']):not([type='radio']):not([type='checkbox']), textarea");
    if (firstInput) {
      setTimeout(function () {
        firstInput.focus();
      }, 40);
    }
  }

  function closeModal(modalId) {
    var modal = document.getElementById(modalId);
    if (!modal) return;
    modal.classList.remove("is-open");
    modal.setAttribute("aria-hidden", "true");
  }

  function closeAllModals() {
    var openModals = document.querySelectorAll(".modal-backdrop.is-open");
    openModals.forEach(function (m) {
      m.classList.remove("is-open");
      m.setAttribute("aria-hidden", "true");
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    // Mobile sidebar drawer
    var sidebar = document.getElementById("appSidebar");
    var overlay = document.getElementById("sidebarOverlay");
    var menuToggleBtn = document.getElementById("menuToggleBtn");
    var sidebarCloseBtn = document.getElementById("sidebarCloseBtn");

    function closeSidebar() {
      if (sidebar) sidebar.classList.remove("is-open");
      if (overlay) overlay.classList.remove("is-open");
    }

    if (menuToggleBtn && sidebar && overlay) {
      menuToggleBtn.addEventListener("click", function () {
        sidebar.classList.add("is-open");
        overlay.classList.add("is-open");
      });
    }
    if (sidebarCloseBtn) sidebarCloseBtn.addEventListener("click", closeSidebar);
    if (overlay) overlay.addEventListener("click", closeSidebar);

    // Dismiss alerts
    document.querySelectorAll("[data-dismiss-alert]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var alertEl = btn.closest(".alert");
        if (alertEl) alertEl.remove();
      });
    });

    // Open / Close modals
    document.querySelectorAll("[data-open-modal]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        openModal(btn.getAttribute("data-open-modal"));
      });
    });

    document.querySelectorAll("[data-close-modal]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        closeModal(btn.getAttribute("data-close-modal"));
      });
    });

    document.querySelectorAll(".modal-backdrop").forEach(function (backdrop) {
      backdrop.addEventListener("click", function (ev) {
        if (ev.target === backdrop) {
          backdrop.classList.remove("is-open");
          backdrop.setAttribute("aria-hidden", "true");
        }
      });
    });

    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") {
        closeAllModals();
        closeSidebar();
      }
    });

    // Demo login auto-fill button
    var fillDemoBtn = document.getElementById("fillDemoBtn");
    if (fillDemoBtn) {
      fillDemoBtn.addEventListener("click", function () {
        var idInput = document.getElementById("loginIdentifier");
        var pwInput = document.getElementById("loginPassword");
        if (idInput) idInput.value = "demo";
        if (pwInput) pwInput.value = "demo1234";
      });
    }

    // Delete confirmation modal
    var deleteForm = document.getElementById("deleteModalForm");
    var deleteText = document.getElementById("deleteModalText");
    document.querySelectorAll("[data-confirm-delete]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var action = btn.getAttribute("data-action") || "";
        var label = btn.getAttribute("data-label") || "هذا العنصر";
        if (deleteForm) deleteForm.setAttribute("action", action);
        if (deleteText) {
          deleteText.textContent = "هل أنت متأكد من حذف (" + label + ")؟ لا يمكن التراجع عن هذا الإجراء.";
        }
        openModal("deleteModal");
      });
    });

    // Edit Note modal population
    document.querySelectorAll("[data-edit-note]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var form = document.getElementById("editNoteForm");
        var title = document.getElementById("editNoteTitle");
        var content = document.getElementById("editNoteContent");
        var category = document.getElementById("editNoteCategory");
        var pinned = document.getElementById("editNotePinned");

        if (form) form.setAttribute("action", btn.getAttribute("data-action") || "");
        if (title) title.value = btn.getAttribute("data-title") || "";
        if (content) content.value = btn.getAttribute("data-content") || "";
        if (category) category.value = btn.getAttribute("data-category") || "عام";
        if (pinned) pinned.checked = btn.getAttribute("data-pinned") === "1";

        openModal("editNoteModal");
      });
    });

    // Edit Transaction modal population
    document.querySelectorAll("[data-edit-tx]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var form = document.getElementById("editTxForm");
        var txType = btn.getAttribute("data-type") || "expense";
        var expRadio = document.getElementById("editTxTypeExpense");
        var incRadio = document.getElementById("editTxTypeIncome");
        var title = document.getElementById("editTxTitle");
        var amount = document.getElementById("editTxAmount");
        var dateInput = document.getElementById("editTxDate");
        var category = document.getElementById("editTxCategory");
        var desc = document.getElementById("editTxDesc");

        if (form) form.setAttribute("action", btn.getAttribute("data-action") || "");
        if (expRadio) expRadio.checked = txType === "expense";
        if (incRadio) incRadio.checked = txType === "income";
        if (title) title.value = btn.getAttribute("data-title") || "";
        if (amount) amount.value = btn.getAttribute("data-amount") || "";
        if (dateInput) dateInput.value = btn.getAttribute("data-date") || "";
        if (category) category.value = btn.getAttribute("data-category") || "عام";
        if (desc) desc.value = btn.getAttribute("data-description") || "";

        openModal("editTxModal");
      });
    });

    // Edit Event modal population
    document.querySelectorAll("[data-edit-event]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var form = document.getElementById("editEventForm");
        var title = document.getElementById("editEvTitle");
        var dateInput = document.getElementById("editEvDate");
        var category = document.getElementById("editEvCategory");
        var priority = document.getElementById("editEvPriority");
        var recurring = document.getElementById("editEvRecurring");
        var notes = document.getElementById("editEvNotes");

        if (form) form.setAttribute("action", btn.getAttribute("data-action") || "");
        if (title) title.value = btn.getAttribute("data-title") || "";
        if (dateInput) dateInput.value = btn.getAttribute("data-date") || "";
        if (category) category.value = btn.getAttribute("data-category") || "شخصي";
        if (priority) priority.value = btn.getAttribute("data-priority") || "medium";
        if (recurring) recurring.checked = btn.getAttribute("data-recurring") === "1";
        if (notes) notes.value = btn.getAttribute("data-notes") || "";

        openModal("editEventModal");
      });
    });
  });
})();
