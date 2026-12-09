import importlib.util
import os
import uvicorn
from fastapi.responses import HTMLResponse

put_osnprogramma = os.path.join(os.path.dirname(os.path.abspath(__file__)), "kursach dar.py")
specifikacia = importlib.util.spec_from_file_location("opdaar", put_osnprogramma)
modul_program = importlib.util.module_from_spec(specifikacia)
specifikacia.loader.exec_module(modul_program)


@modul_program.app.get("/manual", include_in_schema=False)
def manual():
    return HTMLResponse(r'''<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><title>OPDAAR — Swagger UI</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css">
<style>body{margin:0;background:#fafafa;font-family:Arial,sans-serif}.panel{padding:18px 24px;background:#e8f4fc;border-bottom:1px solid #aac9dd}.panel input{padding:8px;margin:6px;min-width:220px}.panel button{padding:8px;cursor:pointer}.panel p{margin:6px 0}.panel label{display:inline-block}#status{font-weight:bold}</style></head>
<body><div class="panel"><strong>OPDAAR — автоматическая подпись запросов</strong>
<p>Выполните POST /auto с нужным email и паролем. Ключ будет получен автоматически. Или введите email и API-ключ вручную.</p>
<label>Email <input id="email" type="email" autocomplete="off"></label>
<label>API-ключ <input id="api_key" type="password" autocomplete="off"></label>
<label><input id="sign" type="checkbox" checked style="min-width:0"> Подписывать запросы</label>
<button onclick="document.getElementById('api_key').value='';document.getElementById('status').textContent='Ключ очищен'">Очистить ключ</button>
<p id="status">Ожидание авторизации</p></div><div id="swagger-ui"></div>
<script src="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js"></script>
<script>
let vremya_form_zapros = 0;
function hex(dan_zapros) {return Array.from(new Uint8Array(dan_zapros), otdel_parametr => otdel_parametr.toString(16).padStart(2,'0')).join('');}
async function zagolovki(zapros_server) {
    const adres_zaprosa = new URL(zapros_server.url, location.href);
    const metod_zaprosa = (zapros_server.method || 'GET').toUpperCase();
    if (adres_zaprosa.origin !== location.origin) return zapros_server;
    if (adres_zaprosa.pathname === '/openapi.json') return zapros_server;
    if (adres_zaprosa.pathname === '/auto' || adres_zaprosa.pathname === '/reg') {
        if (metod_zaprosa === 'POST') {
            try {document.getElementById('email').value = JSON.parse(typeof zapros_server.body === 'string' ? zapros_server.body : JSON.stringify(zapros_server.body)).email || '';} catch {}
        }
        return zapros_server;
    }
    if (!document.getElementById('sign').checked) return zapros_server;
    const id_zamena_email = document.getElementById('email').value.trim();
    const secret_keys_user = document.getElementById('api_key').value.trim();
    if (!id_zamena_email || !secret_keys_user) {document.getElementById('status').textContent='Сначала выполните POST /auto';return zapros_server;}
    if (zapros_server.body != null && typeof zapros_server.body !== 'string') zapros_server.body = JSON.stringify(zapros_server.body);
    const telo_zaprosa = hex(new TextEncoder().encode(zapros_server.body || ''));
    const dan_zapros = [metod_zaprosa, decodeURIComponent(adres_zaprosa.pathname), adres_zaprosa.search.slice(1), telo_zaprosa, id_zamena_email];
    vremya_form_zapros = Math.max(Date.now(), vremya_form_zapros + 1);
    const stroka_hash = JSON.stringify([dan_zapros, String(vremya_form_zapros)]);
    const hash_podpis = hex(await crypto.subtle.sign('HMAC', await crypto.subtle.importKey('raw', new TextEncoder().encode(secret_keys_user), {name:'HMAC',hash:'SHA-256'}, false, ['sign']), new TextEncoder().encode(stroka_hash)));
    zapros_server.headers = zapros_server.headers || {};
    for (const otdel_parametr of Object.keys(zapros_server.headers)) if (otdel_parametr.toLowerCase() === 'authorization') delete zapros_server.headers[otdel_parametr];
    zapros_server.headers.Authorization = `Bearer ${id_zamena_email}:${hash_podpis}:${vremya_form_zapros}`;
    zapros_server.url = adres_zaprosa.href;
    document.getElementById('status').textContent='Подпись сформирована: '+metod_zaprosa+' '+adres_zaprosa.pathname;
    return zapros_server;
}
window.ui = SwaggerUIBundle({url:'/openapi.json',dom_id:'#swagger-ui',deepLinking:true, requestInterceptor:zagolovki,
 responseInterceptor: function(otvet_test_zaprosa) {
    if (otvet_test_zaprosa.status >= 200 && otvet_test_zaprosa.status < 300) {
        try {
            const dan_dlya_servera = otvet_test_zaprosa.obj || JSON.parse(otvet_test_zaprosa.text || otvet_test_zaprosa.data);
            if (dan_dlya_servera.api_key) {document.getElementById('api_key').value=dan_dlya_servera.api_key;document.getElementById('status').textContent='API-ключ получен. Подпись формируется автоматически.';}
        } catch {}
    }
    return otvet_test_zaprosa;
 }, presets:[SwaggerUIBundle.presets.apis, SwaggerUIBundle.SwaggerUIStandalonePreset], layout:'BaseLayout'});
</script></body></html>''')


if __name__ == "__main__":
    uvicorn.run(modul_program.app, host="127.0.0.1", port=8000)
