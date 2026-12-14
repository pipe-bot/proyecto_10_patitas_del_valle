(() => {
  const formulario = document.getElementById('registro-cliente');
  if (!formulario) return;

  formulario.addEventListener('invalid', (evento) => {
    const campo = evento.target;
    if (!campo.validity.patternMismatch) return;
    const etiqueta = campo.labels[0]?.textContent || 'Este campo';
    const detalle = campo.id === 'telefono'
      ? 'Escribe entre 7 y 15 dígitos, sin espacios ni signos.'
      : campo.title;
    campo.setCustomValidity(campo.dataset.error || etiqueta + '. ' + detalle);
  }, true);

  // Un mensaje anterior no debe bloquear un valor que ya se corrigió.
  formulario.addEventListener('input', (evento) => {
    if (evento.target instanceof HTMLInputElement) {
      evento.target.setCustomValidity('');
    }
  });
})();
