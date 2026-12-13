/* Progressive enhancement: all snapshots are readable before JS runs. */
for (const root of document.querySelectorAll('[data-object="stepper"]')) {
  const steps = [...root.querySelectorAll(':scope > .obj-step[data-step]')];
  const controls = root.querySelector(':scope > .obj-step-controls');
  if (steps.length < 2 || !controls) continue;
  const prev = controls.querySelector('[data-action="prev"]');
  const next = controls.querySelector('[data-action="next"]');
  const reset = controls.querySelector('[data-action="reset"]');
  const status = controls.querySelector('[data-step-status]');
  if (!prev || !next || !reset || !status) continue;
  let current = 0;
  function render() {
    steps.forEach((step, i) => { step.hidden = i !== current; });
    prev.disabled = current === 0;
    next.disabled = current === steps.length - 1;
    status.textContent = `Step ${current + 1} of ${steps.length}`;
  }
  prev.addEventListener('click', () => { if (current > 0) { current--; render(); } });
  next.addEventListener('click', () => { if (current < steps.length - 1) { current++; render(); } });
  reset.addEventListener('click', () => { current = 0; render(); });
  render();
  root.setAttribute('data-step-ready', '');
}
