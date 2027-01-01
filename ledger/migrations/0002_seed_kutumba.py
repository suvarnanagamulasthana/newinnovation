from django.db import migrations


def create_kutumba(apps, schema_editor):
    Kutumba = apps.get_model("ledger", "Kutumba")
    Kutumba.objects.bulk_create(
        [Kutumba(name=f"Kutumba {number:02d}") for number in range(1, 19)],
        ignore_conflicts=True,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("ledger", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_kutumba, migrations.RunPython.noop),
    ]
