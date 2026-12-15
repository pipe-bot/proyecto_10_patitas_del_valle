def nombre_valido(valor):
    # entre los nombres se acepta un espacio un guion o un apostrofo
    if not valor or len(valor) > 150:
        return False
    palabras = valor.replace("-", " ").replace("'", " ").replace("’", " ")
    # El separador explícito conserva vacíos en los extremos y entre espacios dobles.
    return all(palabra.isalpha() for palabra in palabras.split(" "))
