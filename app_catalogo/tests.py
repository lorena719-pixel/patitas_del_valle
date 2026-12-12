from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from .models import Categoria, Producto, Servicio


class PruebasCatalogo(TestCase):
    def setUp(self):
        self.categoria_alimento = Categoria.objects.create(
            nombre="Alimentos de prueba",
        )
        self.categoria_accesorios = Categoria.objects.create(
            nombre="Accesorios de prueba",
        )

        self.producto = Producto.objects.create(
            nombre="Croquetas de prueba",
            categoria=self.categoria_alimento,
            precio=Decimal("12000.00"),
            stock=8,
            disponible=True,
        )
        self.otro_producto = Producto.objects.create(
            nombre="Correa de prueba",
            categoria=self.categoria_accesorios,
            precio=Decimal("18000.00"),
            stock=4,
            disponible=True,
        )
        self.producto_oculto = Producto.objects.create(
            nombre="Producto oculto",
            categoria=self.categoria_alimento,
            precio=Decimal("9000.00"),
            stock=3,
            disponible=False,
        )

        self.servicio_activo = Servicio.objects.create(
            nombre="Consulta de prueba",
            tipo="VETERINARIA",
            precio=Decimal("35000.00"),
            activo=True,
        )
        self.servicio_oculto = Servicio.objects.create(
            nombre="Servicio oculto",
            tipo="PELUQUERIA",
            precio=Decimal("25000.00"),
            activo=False,
        )

    def test_catalogo_muestra_productos_disponibles(self):
        respuesta = self.client.get(reverse("lista_productos"))

        productos = list(respuesta.context["productos"])
        self.assertEqual(
            productos,
            [self.otro_producto, self.producto],
        )
        self.assertNotContains(respuesta, "Producto oculto")

    def test_busqueda_filtra_por_nombre(self):
        respuesta = self.client.get(
            reverse("lista_productos"),
            {"q": "Croquetas"},
        )

        self.assertEqual(
            list(respuesta.context["productos"]),
            [self.producto],
        )

    def test_filtro_de_categoria_se_combina_con_busqueda(self):
        respuesta = self.client.get(
            reverse("lista_productos"),
            {
                "categoria": self.categoria_alimento.id,
                "q": "Croquetas",
            },
        )

        self.assertEqual(
            list(respuesta.context["productos"]),
            [self.producto],
        )

    def test_detalle_no_muestra_producto_no_disponible(self):
        respuesta = self.client.get(
            reverse("detalle_producto", args=[self.producto_oculto.id])
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_servicios_muestra_solo_los_activos(self):
        respuesta = self.client.get(reverse("lista_servicios"))

        servicios = list(respuesta.context["servicios"])
        self.assertEqual(servicios, [self.servicio_activo])
        self.assertNotContains(respuesta, "Servicio oculto")