"""Sube la v4 (oscuro y claro) al proyecto de Stitch: HTML exacto y miniatura.
Uso: python3 subir_a_stitch.py            pide la clave de API de Stitch sin mostrarla ni guardarla
     python3 subir_a_stitch.py --probar   solo monta las páginas y no envía nada"""
import base64, getpass, json, pathlib, re, sys, urllib.error, urllib.request

AQUI = pathlib.Path(__file__).parent
URL = 'https://stitch.googleapis.com/mcp'
PROYECTO = 'projects/14028902201375531615/screens/'
PANTALLAS = {'oscuro': 'ac3d43233dca4b229decb085d4f3a4f9', 'claro': 'a35d0b11169d443db392dc3054dc3c34'}


def pagina(tema):
    """v4.html con estilos y scripts dentro, y el tema fijado."""
    leer = lambda f: (AQUI / f).read_text()
    h = re.sub(r'<script>.*?</script>\n', '', leer('v4.html'), count=1, flags=re.S)
    h = h.replace('data-tema="oscuro"', f'data-tema="{tema}"')
    h = h.replace('<link rel="stylesheet" href="estilos.css">', '<style>\n' + leer('estilos.css') + '</style>')
    for f in ('mobius.js', 'sesion.js'):
        h, n = re.subn(rf'<script[^>]*src="{f}"[^>]*></script>', lambda _: '<script>\n' + leer(f) + '</script>', h)
        assert n == 1, f
    assert 'estilos.css"' not in h and f'data-tema="{tema}"' in h
    return h.encode()


def subir(clave, tema):
    b64 = lambda b: base64.b64encode(b).decode()
    args = {'name': PROYECTO + PANTALLAS[tema], 'htmlCodeBase64': b64(pagina(tema)),
            'screenshotBase64': b64((AQUI / f'v4-{tema}.png').read_bytes()), 'updateMask': ['html_code', 'screenshot']}
    cuerpo = {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {'name': 'update_screen', 'arguments': args}}
    req = urllib.request.Request(URL, json.dumps(cuerpo).encode(), {
        'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'X-Goog-Api-Key': clave})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            texto = r.read().decode()
    except urllib.error.HTTPError as e:
        sys.exit(f'{tema}: error {e.code}\n{e.read().decode()[:600]}')
    datos = [l[5:] for l in texto.splitlines() if l.startswith('data:')]
    res = json.loads(datos[-1] if datos else texto)
    if 'error' in res or res.get('result', {}).get('isError'):
        sys.exit(f'{tema}: Stitch lo rechazó\n{json.dumps(res, ensure_ascii=False)[:600]}')
    print(f'{tema}: subida')


if __name__ == '__main__':
    if '--probar' in sys.argv:
        for t in PANTALLAS:
            print(t, len(pagina(t)), 'bytes')
    else:
        clave = getpass.getpass('Clave de API de Stitch: ').strip()
        for t in PANTALLAS:
            subir(clave, t)
