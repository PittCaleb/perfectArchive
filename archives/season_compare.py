"""
Side-by-side comparison of two seasons' cached statistics.

Every metric is pulled from the StatisticsCache data for each season, so the
comparison costs nothing extra to compute. A difference is flagged as "big" when a
percentage moves by at least BIG_POINTS points, or another number moves by at least
BIG_RELATIVE of its old value.
"""

BIG_POINTS = 5.0
BIG_RELATIVE = 0.15
SMALL_SAMPLE_GAMES = 30

PCT, MONEY, NUMBER = 'pct', 'money', 'number'


def _get(data, *path, default=None):
    for key in path:
        if isinstance(data, list):
            try:
                data = data[key]
            except (IndexError, TypeError):
                return default
        elif isinstance(data, dict):
            data = data.get(key)
        else:
            return default
        if data is None:
            return default
    return data


def _find(items, key, value):
    return next((i for i in items or [] if i.get(key) == value), {})


def _metric_rows(data):
    """(section, label, kind, value) for one season's cached stats."""
    rows = []
    summary = data.get('summary', {})
    rows += [
        ('Headline', 'Average winner total', MONEY, summary.get('avg_winner_total')),
        ('Headline', 'Biggest winner total', MONEY, summary.get('max_winner_total')),
        ('Headline', 'Come-from-behind wins', PCT, _get(data, 'come_from_behind_stats', 'pct')),
        ('Headline', 'Correct answers per game (rounds 1-4)', NUMBER, _get(data, 'aggregate_stats', 'avg_total')),
    ]
    for r in range(1, 5):
        rows.append(('Preliminary rounds', f'Correct answers in round {r}, per game', NUMBER,
                     _get(data, 'aggregate_stats', f'avg_r{r}')))
    for stat in data.get('preliminary_round_dist', []):
        n = stat['correct_count']
        rows.append(('Preliminary rounds', f'Rounds where {n} of 4 players were right', PCT, stat.get('pct')))
    for stat in data.get('turn_performance', []):
        rows.append(('Turn order', f'Correct rate acting {_ordinal(stat["turn"])}', PCT, stat.get('pct')))
    for podium in range(1, 5):
        adv = _find(data.get('advancement_stats'), 'podium', podium)
        rows += [
            ('Podiums', f'Podium {podium}: reached the Fast Line', PCT, adv.get('advanced_pct')),
            ('Podiums', f'Podium {podium}: won the game', PCT, adv.get('won_pct')),
            ('Podiums', f'Podium {podium}: average rounds 1-4 score', MONEY, adv.get('avg_score')),
        ]
    rows += [
        ('Fast Line', 'Average Fast Line score', MONEY, summary.get('avg_fast_line_score')),
        ('Fast Line', 'Average right answers', NUMBER, _get(data, 'avg_stats', 'avg_correct')),
        ('Fast Line', 'Average wrong answers', NUMBER, _get(data, 'avg_stats', 'avg_incorrect')),
    ]
    for stat in data.get('final_round_stats', []):
        n = stat['correct_count']
        if n == 4:
            continue  # the statistics page doesn't show 4 of 5 either
        rows.append(('Final round', f'Finalists with {n} of 5 right', PCT, stat.get('pct')))
    return rows


def _ordinal(n):
    return {1: '1st', 2: '2nd', 3: '3rd'}.get(n, f'{n}th')


def compare_seasons(data_a, data_b):
    """Build the comparison context from two seasons' cached statistics."""
    rows_a = {(s, l): (k, v) for s, l, k, v in _metric_rows(data_a)}
    sections = []
    biggest = []
    for section, label, kind, b in _metric_rows(data_b):
        _, a = rows_a.get((section, label), (kind, None))
        row = {'label': label, 'kind': kind, 'a': a, 'b': b, 'diff': None, 'score': 0, 'big': False}
        if a is not None and b is not None:
            diff = b - a
            row['diff'] = diff
            if kind == PCT:
                row['score'] = abs(diff) / BIG_POINTS
            elif a:
                row['score'] = abs(diff / a) / BIG_RELATIVE
                row['rel'] = diff / a * 100
            row['big'] = row['score'] >= 1
        if not sections or sections[-1]['name'] != section:
            sections.append({'name': section, 'rows': []})
        sections[-1]['rows'].append(row)
        if row['big']:
            biggest.append(row)
    biggest.sort(key=lambda r: r['score'], reverse=True)
    games_b = _get(data_b, 'summary', 'games', default=0)
    return {
        'sections': sections,
        'biggest': biggest[:8],
        'games_a': _get(data_a, 'summary', 'games', default=0),
        'games_b': games_b,
        'small_sample': games_b < SMALL_SAMPLE_GAMES,
        'big_points': BIG_POINTS,
        'big_relative_pct': BIG_RELATIVE * 100,
    }
