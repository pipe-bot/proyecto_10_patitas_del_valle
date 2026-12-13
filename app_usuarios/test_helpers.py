def sesion_verificada(client, usuario):
    """Solo para pruebas de negocio que no evalúan el inicio de sesión."""
    client.force_login(usuario)
    sesion = client.session
    sesion['correo_verificado'] = usuario.email
    sesion.save()
