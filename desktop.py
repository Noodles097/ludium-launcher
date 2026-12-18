"""Windows desktop shell for the existing Ludium Launcher local backend."""
import ctypes
import threading
import traceback
from pathlib import Path
import gamevault as gv

class DesktopAPI:
    def __init__(self):
        self.window = None
        self.orders_window = None

    def _pick(self, kind):
        try:
            return gv.native_picker(kind)
        except Exception as exc:
            return {'error': str(exc)}

    def pick_file(self): return self._pick('file')
    def pick_folder(self): return self._pick('folder')

    def open_xbox_orders(self):
        import webview
        try:
            if self.orders_window is not None:
                self.orders_window.show()
                return {'ok': True}
            w = webview.create_window('Microsoft — Historial de compras', 'https://account.microsoft.com/billing/orders', width=1100, height=800)
            self.orders_window = w
            def closed(): self.orders_window = None
            w.events.closed += closed
            return {'ok': True}
        except Exception:
            return {'error':'No se pudo abrir la ventana de Microsoft.'}

    def read_xbox_orders(self):
        # No JS bridge is exposed to the external page. Only public product links
        # are returned, never cookies, tokens, order numbers or payment details.
        try:
            w=self.orders_window
            if w is None: return {'error':'Abre primero el historial de compras.'}
            links=w.evaluate_js("""(() => {
                if (location.origin !== 'https://account.microsoft.com' || !location.pathname.startsWith('/billing/orders')) return null;
                return Array.from(document.querySelectorAll('a[href]')).filter(a=>a.getClientRects().length>0).map(a=>{try{let u=new URL(a.href);return u.protocol==='https:' && ['www.xbox.com','xbox.com','apps.microsoft.com','www.microsoft.com','microsoft.com'].includes(u.hostname) && /\\/[A-Z0-9]{12}\\/?$/i.test(u.pathname) ? u.origin+u.pathname : null}catch(e){return null}}).filter(Boolean).slice(0,5000);
            })()""")
            if not isinstance(links,list): return {'error':'Inicia sesión y abre el historial de pedidos antes de leerlo.'}
            ids=gv.xbox_store.order_product_ids(links)
            # Read visible text locally; extract only candidate titles, not order details.
            text=w.evaluate_js("""(() => location.origin === 'https://account.microsoft.com' && location.pathname.startsWith('/billing/orders') ? document.body.innerText : null)()""")
            titles=gv.xbox_store.order_titles(text) if isinstance(text,str) else []
            found,unmatched=gv.xbox_store.find_order_titles(titles)
            ids=list(dict.fromkeys(ids+found))
            if not ids: return {'error':'No se encontraron coincidencias de productos. Títulos candidatos detectados: '+str(len(titles))+'. Revisa el período y los pedidos visibles.'}
            return {'ids':ids,'unmatched':unmatched,'titles_count':len(titles)}
        except Exception:
            return {'error':'No se pudo leer el historial abierto. Comprueba que la ventana está cargada.'}

    def open_shop(self,name):
        import webview, giveaways
        if name not in giveaways.SHOPS: return {'error':'Tienda no válida.'}
        try:
            webview.create_window(str(name)+' · Ludium',giveaways.SHOPS[name],width=1200,height=850)
            return {'ok':True}
        except Exception: return {'error':'No se pudo abrir la tienda. Usa el enlace externo.'}

    def save_csv(self, content):
        import webview
        try:
            if not isinstance(content, str) or len(content) > 30_000_000:
                raise ValueError('Exportación no válida o demasiado grande.')
            dialog = getattr(webview, 'SAVE_DIALOG', None)
            if dialog is None:
                dialog = webview.FileDialog.SAVE
            path = self.window.create_file_dialog(dialog, save_filename='GameVault-biblioteca.csv', file_types=('Archivo CSV (*.csv)',))
            if not path:
                return {'cancelled': True}
            if isinstance(path, (tuple, list)):
                path = path[0]
            Path(path).write_bytes(content.encode('utf-8'))
            return {'ok': True}
        except Exception as exc:
            return {'error': str(exc)}

def main():
    import webview, background, sys
    instance = background.SingleInstance()
    if not instance.acquire():
        return
    server = None
    service = None
    try:
        # Initialize schema before accepting local requests; no launcher scan here.
        import backups, updates
        backups.apply_pending(gv.DATA)
        updates.record_version(gv.DATA)
        import activity
        with gv.db() as c: activity.recover(c)
        server = gv.ThreadingHTTPServer(('127.0.0.1', 0), gv.Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        api = DesktopAPI()
        server.desktop_api = api
        service = background.Service(gv)
        api.background = service
        api.window = webview.create_window('Ludium Launcher v0.30.0', f'http://127.0.0.1:{server.server_port}/', js_api=api, width=1440, height=900, min_size=(850, 600), background_color='#10131b', maximized=True)
        service.attach(api.window, instance)
        webview.start(service.start, gui='edgechromium', debug=False)
    finally:
        if service: service.stop()
        if server:
            server.shutdown()
            server.server_close()
        instance.close()

if __name__ == '__main__':
    import sys
    if len(sys.argv)==3 and sys.argv[1]=='--picker':
        import tkinter as tk, json
        from tkinter import filedialog
        root=tk.Tk(); root.withdraw(); root.attributes('-topmost', True); root.update()
        try:
            path=(filedialog.askdirectory(parent=root, title='Selecciona una carpeta de juegos') if sys.argv[2]=='folder' else filedialog.askopenfilename(parent=root, title='Selecciona el ejecutable del juego', filetypes=[('Ejecutables','*.exe')]))
            print(json.dumps(path or ''))
        finally: root.destroy()
        sys.exit(0)
    try:
        main()
    except Exception:
        gv.DATA.mkdir(parents=True, exist_ok=True)
        log = gv.DATA / 'desktop-error.log'
        log.write_text(traceback.format_exc(), encoding='utf-8')
        ctypes.windll.user32.MessageBoxW(None, f'No se pudo iniciar Ludium Launcher. Comprueba WebView2 y consulta:\n{log}', 'Ludium Launcher', 0x10)

