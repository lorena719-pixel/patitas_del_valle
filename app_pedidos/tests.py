from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from app_catalogo.models import Categoria, Producto
from .models import Pedido


class PruebasPedidos(TestCase):
    def setUp(self):
        Usuario = get_user_model()
        self.cliente = Usuario.objects.create_user(
            username="cliente_pedidos",
            password="ClaveSegura#2026",
        )
        self.otro_cliente = Usuario.objects.create_user(
            username="otro_cliente_pedidos",
            password="ClaveSegura#2026",
        )

        self.categoria = Categoria.objects.create(nombre="Alimento")
        self.producto = Producto.objects.create(
            nombre="Concentrado de prueba",
            categoria=self.categoria,
            precio=Decimal("13500.00"),
            stock=3,
            disponible=True,
        )

    def agregar_producto(self):
        return self.client.post(
            reverse("agregar_al_carrito", args=[self.producto.id])
        )

    def datos_compra(self):
        return {
            "direccion": "Calle de prueba 123",
            "metodo_pago": "CONTRAENTREGA",
            "notas": "",
        }

    def test_visitante_puede_agregar_producto_al_carrito(self):
        respuesta = self.agregar_producto()

        self.assertRedirects(respuesta, reverse("ver_carrito"))
        self.assertEqual(
            self.client.session["carrito"],
            {str(self.producto.id): 1},
        )

    def test_carrito_no_supera_el_stock(self):
        for _ in range(self.producto.stock + 1):
            self.agregar_producto()

        self.assertEqual(
            self.client.session["carrito"],
            {str(self.producto.id): self.producto.stock},
        )

    def test_cantidad_invalida_no_rompe_el_carrito(self):
        self.agregar_producto()

        respuesta = self.client.post(
            reverse("actualizar_carrito", args=[self.producto.id]),
            {"cantidad": "abc"},
        )

        self.assertRedirects(respuesta, reverse("ver_carrito"))
        self.assertEqual(
            self.client.session["carrito"],
            {str(self.producto.id): 1},
        )

    def test_confirmar_compra_guarda_pedido_y_descuenta_inventario(self):
        self.client.force_login(self.cliente)
        self.agregar_producto()

        respuesta = self.client.post(
            reverse("finalizar_pedido"),
            self.datos_compra(),
            follow=True,
        )

        pedido = Pedido.objects.get()
        detalle = pedido.detalles.get()
        self.producto.refresh_from_db()

        self.assertContains(
            respuesta,
            f"Tu pedido #{pedido.id} quedó registrado.",
        )
        self.assertEqual(pedido.cliente, self.cliente)
        self.assertEqual(pedido.total, Decimal("13500.00"))
        self.assertEqual(detalle.cantidad, 1)
        self.assertEqual(detalle.precio_unitario, Decimal("13500.00"))
        self.assertEqual(self.producto.stock, 2)
        self.assertEqual(self.client.session.get("carrito"), {})

        self.producto.precio = Decimal("15000.00")
        self.producto.save(update_fields=["precio"])
        detalle.refresh_from_db()
        self.assertEqual(detalle.precio_unitario, Decimal("13500.00"))

    def test_stock_insuficiente_no_crea_pedido(self):
        self.client.force_login(self.cliente)
        self.agregar_producto()

        self.producto.stock = 0
        self.producto.save(update_fields=["stock"])

        respuesta = self.client.post(
            reverse("finalizar_pedido"),
            self.datos_compra(),
        )

        self.assertRedirects(respuesta, reverse("ver_carrito"))
        self.assertFalse(Pedido.objects.exists())
        self.assertEqual(
            self.client.session["carrito"],
            {str(self.producto.id): 1},
        )

    def test_historial_muestra_solo_pedidos_del_cliente(self):
        pedido_propio = Pedido.objects.create(
            cliente=self.cliente,
            total=Decimal("13500.00"),
        )
        Pedido.objects.create(
            cliente=self.otro_cliente,
            total=Decimal("27000.00"),
        )

        self.client.force_login(self.cliente)
        respuesta = self.client.get(reverse("mis_pedidos"))

        ids_mostrados = [
            pedido.id for pedido in respuesta.context["pedidos"]
        ]
        self.assertEqual(ids_mostrados, [pedido_propio.id])