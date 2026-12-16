"""Graphical Epic sign-in with safe stage diagnostics (no credentials in output)."""
import logging, json

def diagnostic(stage, exc=None):
    # Only fixed stage names and exception class names, never exception contents.
    print(json.dumps({'stage':stage,'type':type(exc).__name__ if exc else ''}),flush=True)

def run():
    logging.disable(logging.CRITICAL)
    stage='cargar motor'
    try:
        from legendary.core import LegendaryCore
        from legendary.models.exceptions import InvalidCredentialsError
    except Exception as exc:
        diagnostic(stage,exc); return 21
    try:
        stage='inicializar motor'; core=LegendaryCore()
        stage='verificar sesión existente'
        try:
            if core.login(): diagnostic('sesión válida'); return 0
        except (ValueError, InvalidCredentialsError): pass
        stage='cargar ventana gráfica'
        try:
            from legendary.utils.webview_login import do_webview_login, webview_available
        except Exception as exc:
            diagnostic(stage,exc); return 22
        if not webview_available: diagnostic(stage); return 22
        stage='comprobar versión del motor'; core.check_for_updates(force=True)
        if core.webview_killswitch: diagnostic(stage); return 23
        stage='abrir ventana de Epic'
        if not do_webview_login(callback_code=core.auth_ex_token, user_agent=f'EpicGamesLauncher/{core.get_egl_version()}'):
            diagnostic(stage); return 24
        stage='validar nueva sesión'
        if not core.login(): diagnostic(stage); return 25
        diagnostic('sesión válida'); return 0
    except Exception as exc:
        diagnostic(stage,exc); return 26
