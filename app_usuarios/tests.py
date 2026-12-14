from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from .models import Mascota, Perfil


class PruebasUsuarios(TestCase):
    def setUp(self):
        self.Usuario = get_user_model()
        self.cliente = self.Usuario.objects.create_user(
            username="cliente_prueba",
            email="cliente@example.test",
            password="Mango!Riel45Estrella",
            first_name="Ana",
            last_name="Prueba",
        )
        self.otro_cliente = self.Usuario.objects.create_user(
            username="otro_cliente",
            email="otro@example.test",
            password="Mango!Riel45Estrella",
            first_name="Luis",
        )

    def datos_registro(self, username="nuevo_cliente"):
        return {
            "username": username,
            "first_name": "Marina",
            "last_name": "Prueba",
            "email": f"{username}@example.test",
            "email_confirmacion": f"{username}@example.test",
            "telefono": "3155551234",
            "direccion": "Calle de prueba 123",
            "barrio": "Centro",
            "password": "Mango!Riel45Estrella",
            "password2": "Mango!Riel45Estrella",
        }

    def test_registro_crea_perfil_y_asigna_grupo_cliente(self):
        respuesta = self.client.post(
            reverse("registro"),
            self.datos_registro(),
        )

        self.assertRedirects(respuesta, reverse("inicio"))

        usuario = self.Usuario.objects.get(username="nuevo_cliente")
        self.assertTrue(Perfil.objects.filter(usuario=usuario).exists())
        self.assertTrue(
            usuario.groups.filter(name="Cliente").exists()
        )
        self.assertIn("_auth_user_id", self.client.session)

    def test_registro_rechaza_clave_debil(self):
        datos = self.datos_registro()
        datos["password"] = "123"
        datos["password2"] = "123"

        respuesta = self.client.post(reverse("registro"), datos)

        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(
            self.Usuario.objects.filter(username="nuevo_cliente").exists()
        )

    def test_ingreso_rechaza_credenciales_incorrectas(self):
        respuesta = self.client.post(
            reverse("login"),
            {
                "username": self.cliente.username,
                "password": "clave_incorrecta",
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_ingreso_correcto_y_cierre_de_sesion(self):
        respuesta_ingreso = self.client.post(
            reverse("login"),
            {
                "username": self.cliente.username,
                "password": "Mango!Riel45Estrella",
            },
        )

        self.assertRedirects(respuesta_ingreso, reverse("inicio"))
        self.assertIn("_auth_user_id", self.client.session)

        respuesta_salida = self.client.post(reverse("logout"))

        self.assertRedirects(respuesta_salida, reverse("inicio"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_perfil_muestra_solo_mascotas_del_usuario(self):
        Mascota.objects.create(
            propietario=self.cliente,
            nombre="Mora",
            especie="GATO",
        )
        Mascota.objects.create(
            propietario=self.otro_cliente,
            nombre="Toby",
            especie="PERRO",
        )

        self.client.force_login(self.cliente)
        respuesta = self.client.get(reverse("perfil"))

        self.assertContains(respuesta, "Mora")
        self.assertNotContains(respuesta, "Toby")

    def test_cliente_puede_registrar_su_mascota(self):
        self.client.force_login(self.cliente)

        respuesta = self.client.post(
            reverse("nueva_mascota"),
            {
                "nombre": "Nube",
                "especie": "GATO",
                "raza": "Criolla",
                "edad_anios": "2",
            },
        )

        self.assertRedirects(respuesta, reverse("perfil"))
        self.assertTrue(
            Mascota.objects.filter(
                propietario=self.cliente,
                nombre="Nube",
            ).exists()
        )

    def test_edad_invalida_no_crea_mascota(self):
        self.client.force_login(self.cliente)

        respuesta = self.client.post(
            reverse("nueva_mascota"),
            {
                "nombre": "Nube",
                "especie": "GATO",
                "raza": "",
                "edad_anios": "abc",
            },
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Mascota.objects.count(), 0)
