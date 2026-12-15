# esta cuenta se autoriza desde el computador y no desde render
# esta no sabia nada me toco investigar 

import json
import os
from pathlib import Path
import sys

from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow


PERMISO = "https://www.googleapis.com/auth/gmail.send"


def main():
    archivo = (Path(sys.argv[1]) if len(sys.argv) > 1 else
               Path.home() / "Downloads" / "credentials.json")
    if not archivo.is_file():
        sys.exit('No se encontró credentials.json. Indica su ruta después de autorizar_gmail.py.')
    destino = Path(os.environ["LOCALAPPDATA"]) / "PatitasDelValle" / "gmail.env"
    if destino.exists():
        sys.exit(f"Ya existe {destino}. No se sobrescribió.")
    cliente = json.loads(archivo.read_text(encoding="utf-8-sig")).get("installed", {})
    if (cliente.get("auth_uri") != "https://accounts.google.com/o/oauth2/auth"
            or cliente.get("token_uri") != "https://oauth2.googleapis.com/token"
            or not cliente.get("client_id", "").endswith(".apps.googleusercontent.com")
            or not cliente.get("client_secret")):
        sys.exit("Comprueba que el JSON sea el del cliente de escritorio de Google.")
    flujo = InstalledAppFlow.from_client_config(
        {"installed": cliente}, scopes=[PERMISO], autogenerate_code_verifier=True
    )
    print("Selecciona el Gmail de Patitas del Valle en el navegador.")
    credenciales = flujo.run_local_server(
        host="127.0.0.1", port=0, timeout_seconds=240, prompt="consent",
        access_type="offline", authorization_prompt_message=None,
        success_message="Vuelve a PowerShell para comprobar el resultado.",
    )
    if not credenciales.refresh_token:
        sys.exit("Google no devolvió autorización para uso sin conexión.")
    credenciales.refresh(Request())
    if not credenciales.valid:
        sys.exit("No se pudo renovar la autorización.")
    datos = {
        "GMAIL_CLIENT_ID": cliente["client_id"],
        "GMAIL_CLIENT_SECRET": cliente["client_secret"],
        "GMAIL_REFRESH_TOKEN": credenciales.refresh_token,
    }
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("x", encoding="utf-8") as salida:
        for nombre, valor in datos.items():
            salida.write(f"{nombre}={valor}\n")
    print("Autorización de Gmail y renovación correctas. No se enviaron correos.")
    print(f"Archivo privado guardado en {destino}. No lo compartas.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Los mensajes OAuth pueden incluir parámetros privados.
        sys.exit(f"No se completó la autorización ({type(error).__name__}). "
                 "Comprueba el JSON, el usuario de prueba y la conexión.")
