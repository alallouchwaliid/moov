from django.db import migrations


def seed(apps, schema_editor):
    from communities.schools_data import load_schools

    load_schools(apps.get_model("communities", "University"), apps.get_model("communities", "Community"))


class Migration(migrations.Migration):
    dependencies = [("communities", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
