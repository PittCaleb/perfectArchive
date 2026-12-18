from django.core.management.base import BaseCommand
from archives.stats_utils import update_statistics_cache, rebuild_all_statistics


class Command(BaseCommand):
    help = ('Recalculates statistics and saves them to the StatisticsCache model. '
            'With no options: all seasons combined plus each season on its own.')

    def add_arguments(self, parser):
        parser.add_argument('--season', type=int, help='Rebuild only this season.')
        parser.add_argument('--all-seasons', action='store_true',
                            help='Rebuild only the all-seasons-combined statistics.')

    def handle(self, *args, season=None, all_seasons=False, **kwargs):
        self.stdout.write(self.style.NOTICE('Starting statistics cache rebuild...'))
        if season is not None:
            update_statistics_cache(season=season)
        elif all_seasons:
            update_statistics_cache()
        else:
            rebuild_all_statistics()
        self.stdout.write(self.style.SUCCESS('Successfully rebuilt and saved statistics cache!'))

# python manage.py rebuild_stats_cache [--season N | --all-seasons]
