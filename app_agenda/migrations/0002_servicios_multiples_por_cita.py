import django.db.models.deletion
from django.db import migrations, models


def copiar_servicio_existente(apps, schema_editor):
    Cita = apps.get_model("app_agenda", "Cita")
    ServicioCita = Cita._meta.get_field("servicios").remote_field.through
    db_alias = schema_editor.connection.alias

    for cita in Cita.objects.using(db_alias).all().iterator():
        if cita.servicio_id:
            ServicioCita.objects.using(db_alias).get_or_create(
                cita_id=cita.pk,
                servicio_id=cita.servicio_id,
            )


def restaurar_servicio_principal(apps, schema_editor):
    Cita = apps.get_model("app_agenda", "Cita")
    db_alias = schema_editor.connection.alias

    for cita in Cita.objects.using(db_alias).all().iterator():
        servicio_id = (
            cita.servicios.order_by("pk").values_list("pk", flat=True).first()
        )
        if servicio_id:
            Cita.objects.using(db_alias).filter(pk=cita.pk).update(
                servicio_id=servicio_id,
            )


class Migration(migrations.Migration):
    dependencies = [
        ("app_agenda", "0001_initial"),
        ("app_catalogo", "0002_alter_producto_precio_alter_servicio_precio"),
    ]

    operations = [
        migrations.AlterField(
            model_name="cita",
            name="servicio",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                to="app_catalogo.servicio",
            ),
        ),
        migrations.AddField(
            model_name="cita",
            name="servicios",
            field=models.ManyToManyField(
                related_name="citas",
                to="app_catalogo.servicio",
            ),
        ),
        migrations.RunPython(
            copiar_servicio_existente,
            restaurar_servicio_principal,
        ),
        migrations.RemoveField(
            model_name="cita",
            name="servicio",
        ),
    ]
