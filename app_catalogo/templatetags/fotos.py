from django import template
from django.utils.text import slugify

register = template.Library()

FOTOS = {
    "concentrado-adulto": "adulto", "concentrado-gatito": "gatito",
    "snacks-dentales": "snacks", "pelota": "pelota", "rascador": "rascador",
    "cuerda": "cuerda", "collar": "collar", "correa": "correa", "cama": "cama",
    "shampoo": "shampoo", "cepillo": "cepillo", "arena-sanitaria": "arena",
    "bano-y-corte-canino": "canino", "bano-higienico-para-gatos": "gatos",
    "consulta-veterinaria": "consulta", "vacunacion": "vacunacion", "paseo": "paseo",
}


@register.inclusion_tag("incluidos/foto.html")
def foto(objeto, estilo="card-img-top foto-catalogo"):
    nombre = slugify(objeto.nombre)
    archivo = next((valor for clave, valor in FOTOS.items()
                    if nombre == clave or nombre.startswith(clave + "-")), "mascotas")
    return {"objeto": objeto, "estilo": estilo, "ruta": f"catalogo/{archivo}.jpg"}
