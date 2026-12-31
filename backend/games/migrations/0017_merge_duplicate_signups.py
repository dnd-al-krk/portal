from django.db import migrations, models


def merge_duplicate_signups(apps, schema_editor):
    alias = schema_editor.connection.alias
    signups = apps.get_model("games", "GameSessionPlayerSignUp").objects.using(alias)
    duplicates = signups.values("game_id", "player_id").annotate(total=models.Count("pk")).filter(total__gt=1)
    for pair in duplicates:
        rows = signups.filter(game_id=pair["game_id"], player_id=pair["player_id"]).order_by("created", "pk")
        group = list(rows)
        first = group[0]
        # Keep the original signup time. Never silently discard a conflicting choice or attendance report.
        for field in ("character_id", "reported"):
            values = {getattr(row, field) for row in group} - {None}
            if len(values) > 1:
                raise RuntimeError(f"Resolve conflicting {field} values for duplicate signup {first.pk} before migrating.")
            if values:
                setattr(first, field, values.pop())
        first.save(using=alias, update_fields=["character", "reported"])
        signups.filter(pk__in=[row.pk for row in group[1:]]).delete()


class Migration(migrations.Migration):
    dependencies = [("games", "0016_alter_gamesessionplayersignup_reported")]

    operations = [
        migrations.RunPython(merge_duplicate_signups, migrations.RunPython.noop),
    ]
