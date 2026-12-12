from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from app_catalogo.models import Servicio
from app_usuarios.models import Mascota

from .models import Cita


def fecha_futura_para(dia_semana, hora=10, minuto=0):
    ahora = timezone.localtime()
    dias_hasta = (dia_semana - ahora.weekday()) % 7

    if dias_hasta == 0:
        dias_hasta = 7

    fecha = ahora + timedelta(days=dias_hasta)
    return fecha.replace(
        hour=hora,
        minute=minuto,
        second=0,
        microsecond=0,
    )


def formato_fecha(fecha):
    return fecha.strftime("%Y-%m-%dT%H:%M")


class PruebasAgenda(TestCase):
    def setUp(self):
        Usuario = get_user_model()

        self.cliente = Usuario.objects.create_user(
            username="cliente_prueba",
            password="ClaveSegura#2026",
        )
        self.otro_cliente = Usuario.objects.create_user(
            username="otro_cliente",
            password="ClaveSegura#2026",
        )

        self.mascota = Mascota.objects.create(
            propietario=self.cliente,
            nombre="Luna",
            especie="GATO",
        )
        self.mascota_ajena = Mascota.objects.create(
            propietario=self.otro_cliente,
            nombre="Max",
            especie="PERRO",
        )

        self.servicio = Servicio.objects.create(
            nombre="Consulta de prueba",
            tipo="VETERINARIA",
            precio=35000,
        )

        self.url_reserva = reverse("reservar_cita")

    def solicitar_cita(self, fecha, mascota=None):
        return self.client.post(
            self.url_reserva,
            {
                "mascota": (mascota or self.mascota).id,
                "servicio": self.servicio.id,
                "fecha_hora": formato_fecha(fecha),
                "observaciones": "",
            },
        )

    def test_reserva_valida_crea_una_cita_solicitada(self):
        self.client.force_login(self.cliente)
        fecha = fecha_futura_para(dia_semana=0)

        respuesta = self.solicitar_cita(fecha)

        self.assertRedirects(respuesta, reverse("mis_citas"))
        cita = Cita.objects.get()
        self.assertEqual(cita.cliente, self.cliente)
        self.assertEqual(cita.estado, "SOLICITADA")

    def test_no_permite_reservar_en_domingo(self):
        self.client.force_login(self.cliente)
        fecha = fecha_futura_para(dia_semana=6)

        respuesta = self.solicitar_cita(fecha)

        self.assertContains(respuesta, "No atendemos los domingos")
        self.assertEqual(Cita.objects.count(), 0)

    def test_rechaza_horas_fuera_de_atencion(self):
        self.client.force_login(self.cliente)
        fecha = fecha_futura_para(dia_semana=0, hora=17)

        respuesta = self.solicitar_cita(fecha)

        self.assertContains(respuesta, "El horario de atención")
        self.assertEqual(Cita.objects.count(), 0)

    def test_rechaza_minutos_distintos_de_cero_o_treinta(self):
        self.client.force_login(self.cliente)
        fecha = fecha_futura_para(dia_semana=0, hora=10, minuto=15)

        respuesta = self.solicitar_cita(fecha)

        self.assertContains(respuesta, "en punto o y media")
        self.assertEqual(Cita.objects.count(), 0)

    def test_mismo_servicio_y_horario_no_se_reservan_dos_veces(self):
        self.client.force_login(self.cliente)
        fecha = fecha_futura_para(dia_semana=1)

        self.solicitar_cita(fecha)
        respuesta = self.solicitar_cita(fecha)

        self.assertContains(respuesta, "Ese horario ya está reservado")
        self.assertEqual(Cita.objects.count(), 1)

    def test_cita_cancelada_libera_el_horario(self):
        self.client.force_login(self.cliente)
        fecha = fecha_futura_para(dia_semana=2)

        self.solicitar_cita(fecha)
        cita = Cita.objects.get()

        respuesta_cancelacion = self.client.post(
            reverse("cancelar_cita", args=[cita.id])
        )
        self.assertRedirects(respuesta_cancelacion, reverse("mis_citas"))

        cita.refresh_from_db()
        self.assertEqual(cita.estado, "CANCELADA")

        respuesta_nueva = self.solicitar_cita(fecha)
        self.assertRedirects(respuesta_nueva, reverse("mis_citas"))
        self.assertEqual(
            Cita.objects.filter(estado="SOLICITADA").count(),
            1,
        )

    def test_no_permite_reservar_con_mascota_de_otra_persona(self):
        self.client.force_login(self.cliente)
        fecha = fecha_futura_para(dia_semana=3)

        respuesta = self.solicitar_cita(fecha, mascota=self.mascota_ajena)

        self.assertContains(respuesta, "Selecciona una de tus mascotas")
        self.assertEqual(Cita.objects.count(), 0)

    def test_visitante_debe_iniciar_sesion_para_ver_sus_citas(self):
        respuesta = self.client.get(reverse("mis_citas"))

        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(Cita.objects.count(), 0)