"""
Run with:  python manage.py test --settings=perfectarchive.settings_test
"""
import datetime
import json

from django.test import TestCase
from django.urls import reverse

from .models import CustomUser, Game, Player, StatisticsCache
from .stats_utils import update_statistics_cache, rebuild_all_statistics


def make_game(season, air_date, title='Game', winner_bonus=0):
    game = Game.objects.create(season=season, air_date=air_date, episode_number=1, episode_title=title)
    # Podium 1 and 2 advance; podium 1 wins.
    for podium in range(1, 5):
        Player.objects.create(
            game=game, name=f'P{podium} {title}', podium_number=podium,
            round1_correct=podium <= 2, round2_correct=podium == 1, round3_correct=False, round4_correct=False,
            round1_score=200 if podium <= 2 else 0, round2_score=200 if podium == 1 else 0,
            fast_line_correct_count=5 if podium <= 2 else None,
            fast_line_incorrect_count=1 if podium <= 2 else None,
            fast_line_score=(500 + winner_bonus) if podium == 1 else (100 if podium == 2 else None),
            final_round_correct_count=5 if podium == 1 else None,
            total_winnings=(1000 + winner_bonus) if podium == 1 else 0,
        )
    return game


class GameNumberingTests(TestCase):
    def test_game_number_restarts_each_season(self):
        s1a = make_game(1, datetime.date(2025, 9, 8))
        s1b = make_game(1, datetime.date(2025, 9, 9))
        s2a = make_game(2, datetime.date(2026, 9, 7))
        self.assertEqual((s1a.game_number, s1b.game_number, s2a.game_number), (1, 2, 1))
        self.assertEqual(s2a.label, 'S2 Ep 1')

    def test_season_defaults_to_latest_season_entered(self):
        first = Game.objects.create(air_date=datetime.date(2025, 9, 8), episode_number=1, episode_title='x')
        self.assertEqual((first.season, first.game_number), (1, 1))
        make_game(1, datetime.date(2025, 9, 9))  # S1 Ep 2
        nxt = Game.objects.create(air_date=datetime.date(2025, 9, 10), episode_number=1, episode_title='y')
        self.assertEqual((nxt.season, nxt.game_number), (1, 3))
        make_game(2, datetime.date(2026, 9, 7))  # admin switches to Season 2 by hand
        after = Game.objects.create(air_date=datetime.date(2026, 9, 8), episode_number=1, episode_title='z')
        self.assertEqual((after.season, after.game_number), (2, 2))


class GameEntryApiTests(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_superuser(email='admin@example.com', password='pw')
        self.client.force_login(self.user)
        make_game(1, datetime.date(2025, 9, 8))

    def post_game(self, **extra):
        payload = {
            'episodeTitle': 'New', 'airDate': '2026-09-07', 'episodeNumber': 1,
            'players': [{'podium': i, 'name': f'N{i}', 'scores': {}} for i in range(1, 5)],
            **extra,
        }
        return self.client.post(reverse('game_entry_api'), json.dumps(payload), content_type='application/json')

    def test_saves_season_and_rebuilds_season_and_all_stats(self):
        response = self.post_game(season=2)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['label'], 'S2 Ep 1')
        self.assertTrue(StatisticsCache.objects.filter(scope='2').exists())
        self.assertTrue(StatisticsCache.objects.filter(scope='all').exists())
        # Season 1 statistics are left alone (final) when a Season 2 game is saved
        self.assertFalse(StatisticsCache.objects.filter(scope='1').exists())

    def test_rejects_bad_season(self):
        self.assertEqual(self.post_game(season='two').status_code, 400)
        self.assertEqual(self.post_game(season=0).status_code, 400)

    def test_score_page_defaults_to_latest_season(self):
        response = self.client.get(reverse('score_game'))
        self.assertContains(response, 'id="season" min="1" value="1"')
        self.assertEqual(self.post_game(season=2).status_code, 201)
        response = self.client.get(reverse('score_game'))
        self.assertContains(response, 'id="season" min="1" value="2"')
        self.assertContains(response, '"2": 2')  # next Season 2 game is Ep 2


class PermalinkTests(TestCase):
    def test_season_permalink_and_legacy_link(self):
        make_game(1, datetime.date(2025, 9, 8))
        s2 = make_game(2, datetime.date(2026, 9, 7))
        response = self.client.get(reverse('game_permalink', args=[2, 1]))
        self.assertRedirects(response, f"{reverse('recent_games')}?page=1#game-{s2.id}", fetch_redirect_response=False)
        # Old /game/<n>/ links were all Season 1
        response = self.client.get('/game/1/')
        self.assertRedirects(response, reverse('game_permalink', args=[1, 1]), fetch_redirect_response=False)


class StatisticsBySeasonTests(TestCase):
    def setUp(self):
        for day in range(1, 4):
            make_game(1, datetime.date(2025, 9, day))
        for day in range(1, 3):
            make_game(2, datetime.date(2026, 9, day), winner_bonus=2000)
        rebuild_all_statistics()

    def test_caches_per_scope(self):
        self.assertEqual(StatisticsCache.objects.get(scope='1').data['summary']['games'], 3)
        self.assertEqual(StatisticsCache.objects.get(scope='2').data['summary']['games'], 2)
        self.assertEqual(StatisticsCache.objects.get(scope='all').data['summary']['games'], 5)

    def test_every_view_renders(self):
        for view in ['1', '2', 'all', 'compare']:
            response = self.client.get(reverse('statistics'), {'view': view})
            self.assertEqual(response.status_code, 200, view)
        response = self.client.get(reverse('statistics'), {'view': 'compare'})
        self.assertContains(response, 'Season 1 vs. Season 2')
        self.assertContains(response, 'Biggest differences')  # winners earned $2,000 more in season 2

    def test_default_view_is_latest_season(self):
        response = self.client.get(reverse('statistics'))
        self.assertEqual(response.context['selected_view'], '2')

    def test_search_season_filter(self):
        response = self.client.get(reverse('search_games'), {'season': '2'})
        self.assertEqual(response.context['page_obj'].paginator.count, 8)
        response = self.client.get(reverse('search_games'), {'season': 'nope'})
        self.assertEqual(response.context['season_filter'], 'all')

    def test_recent_games_season_filter(self):
        response = self.client.get(reverse('recent_games'), {'season': '2'})
        self.assertEqual(response.context['page_obj'].paginator.count, 2)
        self.assertContains(response, 'href="?season=1"')
        response = self.client.get(reverse('recent_games'), {'season': '9'})
        self.assertEqual(response.context['page_obj'].paginator.count, 5)

    def test_other_pages_render(self):
        for name in ['index', 'recent_games']:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
