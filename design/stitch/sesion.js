// Maqueta: cambia el tema y simula la sesión (desconectada → conectando → lista).
(function () {
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const raiz = document.documentElement, tema = $('#tema'), toggle = $('#toggle'), estado = $('#estado'), aviso = $('#aviso'), mic = $('#mic');
  const selects = $$('select');
  let espera = 0;

  function pintarTema() {
    const claro = raiz.dataset.tema === 'claro';
    tema.firstElementChild.textContent = claro ? 'dark_mode' : 'light_mode';
    tema.title = claro ? 'Cambiar a modo oscuro' : 'Cambiar a modo claro';
    tema.setAttribute('aria-label', tema.title);
  }
  tema.addEventListener('click', () => {
    raiz.dataset.tema = raiz.dataset.tema === 'claro' ? 'oscuro' : 'claro';
    try { localStorage.setItem('tema', raiz.dataset.tema); } catch {}
    pintarTema();
  });

  function silenciar(si) {
    mic.setAttribute('aria-pressed', si);
    mic.title = mic.disabled ? 'Micrófono desactivado: inicia una sesión' : si ? 'Activar micrófono' : 'Silenciar micrófono';
    mic.setAttribute('aria-label', mic.title);
    mic.firstElementChild.textContent = si ? 'mic_off' : 'mic';
  }
  function poner(s) {
    const lista = s === 'lista', fuera = s === 'desconectada';
    document.body.dataset.sesion = s;
    estado.textContent = { desconectada: 'Desconectada', conectando: 'Conectando…', lista: 'Lista' }[s];
    estado.className = 'etiqueta ' + (lista ? 'lima' : fuera ? '' : 'violeta');
    aviso.textContent = { desconectada: 'Sin sesión', conectando: 'Conectando…', lista: 'Agente hablando' }[s];
    toggle.textContent = fuera ? 'Iniciar conversación' : 'Terminar';
    selects.forEach(x => (x.disabled = !fuera));
    $('#en-uso').hidden = fuera;
    $('#en-uso').textContent = 'En uso: ' + selects.map(x => x.value.replace(/ \(.*/, '')).join(' · ');
    $('.cursor').hidden = !lista;
    mic.disabled = !lista; silenciar(false);
    window.mobius.set(lista ? null : { pitch: 0, level: 0.15 });
  }
  function licencia(x) {
    const nota = x.parentElement.querySelector('small');
    if (nota) nota.textContent = 'Licencia: ' + x.selectedOptions[0].dataset.licencia;
  }
  selects.forEach(x => { licencia(x); x.addEventListener('change', () => licencia(x)); });
  toggle.addEventListener('click', () => {
    clearTimeout(espera);
    if (document.body.dataset.sesion !== 'desconectada') return poner('desconectada');
    poner('conectando'); espera = setTimeout(poner, 1200, 'lista');
  });
  mic.addEventListener('click', () => silenciar(mic.getAttribute('aria-pressed') !== 'true'));
  pintarTema();
  poner(location.hash === '#sin-sesion' ? 'desconectada' : 'lista');
})();
