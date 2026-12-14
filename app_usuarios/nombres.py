def nombre_valido(valor):
    """Permite palabras de letras separadas por un espacio, guion o apóstrofo."""
    if not valor or len(valor) > 150:
        return False
    palabras = valor.replace("-", " ").replace("'", " ").replace("’", " ")
    # El separador explícito conserva vacíos en los extremos y entre espacios dobles.
    return all(palabra.isalpha() for palabra in palabras.split(" "))
