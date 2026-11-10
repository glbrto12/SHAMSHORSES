'use strict';
document.addEventListener('click', async (event) => {
  const btn = event.target.closest('[data-copy-target]');
  if (!btn) return;
  const source = document.getElementById(btn.dataset.copyTarget);
  if (!source) return;
  const status = btn.parentElement.querySelector('.copy-status');
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(source.value);
    } else {
      source.focus();
      source.select();
      if (!document.execCommand('copy')) throw new Error('Copy not supported');
    }
    if (status) status.textContent = '✓ تم نسخ الرسالة';
  } catch (error) {
    source.focus(); source.select();
    if (status) status.textContent = 'حدد النص وانسخه يدويًا (Ctrl+C)';
  }
});
