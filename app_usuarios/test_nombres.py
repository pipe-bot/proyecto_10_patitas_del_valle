from django.test import SimpleTestCase

from .nombres import nombre_valido


class NombresRegistroTests(SimpleTestCase):
    def test_nombres_y_apellidos_compuestos(self):
        for nombre in ("Andrés", "Andrés Felipe", "García López", "De la Cruz",
                       "Ana-María", "O'Neill", "D’Angelo", "A" * 150):
            with self.subTest(nombre=nombre):
                self.assertTrue(nombre_valido(nombre))

    def test_separadores_invalidos(self):
        for nombre in ("", " ", " Ana", "Ana ", "Ana  María", "Ana\tMaría",
                       "Ana\u200bMaría", "Ana\u00a0María", "Ana- María", "Ana--María",
                       "-Luis", "Luis'", "Andres_1", "Ana2", "A" * 151):
            with self.subTest(nombre=nombre):
                self.assertFalse(nombre_valido(nombre))
