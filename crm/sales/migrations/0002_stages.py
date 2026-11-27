from django.db import migrations


def defaults(apps, schema_editor):
    Stage = apps.get_model("sales", "Stage")
    for i, s in enumerate(
        ["New", "Contacted", "Qualified", "Proposal Sent", "Negotiation", "Won", "Lost"]
    ):
        Stage.objects.get_or_create(
            name=s,
            defaults={
                "position": 10 * (i + 1),
                "outcome": s if s in ("Won", "Lost") else "Open",
            },
        )


class Migration(migrations.Migration):
    dependencies = [("sales", "0001_initial")]
    operations = [migrations.RunPython(defaults, migrations.RunPython.noop)]
