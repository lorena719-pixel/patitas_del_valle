# Patitas del Valle

Tienda y agenda web para el cuidado de mascotas, desarrollada con Django como proyecto didáctico.

## Funcionalidades

- Registro, inicio y cierre de sesión.
- Perfil de cliente y registro de mascotas.
- Catálogo de productos con búsqueda y filtros por categoría.
- Carrito con validación de inventario.
- Confirmación de pedidos, historial de compras y descuento de stock.
- Solicitud, consulta y cancelación de citas.
- Panel de administración para productos, pedidos y citas.

Las citas se pueden solicitar de lunes a sábado, entre las 8:00 a. m. y antes de las 5:00 p. m., en punto o a y media, con al menos una hora de anticipación.

## Requisitos

- Python 3.13 o superior.
- PowerShell en Windows.
- Dependencias incluidas en `requirements.txt`.

## Instalación en Windows

Desde la carpeta del proyecto:

```powershell
py -3.13 -m venv patitas
.\patitas\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver