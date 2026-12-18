from django.db import migrations, models


def seed_season_one(apps, schema_editor):
    """Every game entered so far is Season 1, and its game number is its id (1..180)."""
    Game = apps.get_model('archives', 'Game')
    Game.objects.update(season=1, game_number=models.F('id'))


class Migration(migrations.Migration):

    dependencies = [
        ('archives', '0008_alter_game_options_fastline'),
    ]

    operations = [
        migrations.AddField(
            model_name='game',
            name='season',
            field=models.PositiveSmallIntegerField(db_index=True, default=1),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='game',
            name='game_number',
            field=models.PositiveIntegerField(null=True),
        ),
        migrations.RunPython(seed_season_one, migrations.RunPython.noop),
        migrations.AlterField(
            model_name='game',
            name='game_number',
            field=models.PositiveIntegerField(),
        ),
        migrations.AlterUniqueTogether(
            name='game',
            unique_together={('air_date', 'episode_number'), ('season', 'game_number')},
        ),
        migrations.AddField(
            model_name='statisticscache',
            name='scope',
            field=models.CharField(db_index=True, default='all', max_length=10),
        ),
    ]
