(() => {
  const formulario = document.getElementById('registro-cliente');
  if (!formulario) return;

  const verificacion = formulario.querySelector('.cf-turnstile');
  if (verificacion) {
    const aviso = document.createElement('p');
    aviso.className = 'text-danger';
    aviso.setAttribute('role', 'alert');
    aviso.hidden = true;
    verificacion.after(aviso);
    formulario.addEventListener('submit', (evento) => {
      const respuesta = formulario.elements.namedItem('cf-turnstile-response');
      if (respuesta?.value) {
        aviso.hidden = true;
        return;
      }
      evento.preventDefault();
      aviso.textContent = 'Espera a que Cloudflare termine la verificación y vuelve a pulsar Crear cuenta. Si no carga, abre el enlace en Chrome o Safari.';
      aviso.hidden = false;
      aviso.scrollIntoView({ block: 'center' });
    });
  }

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
