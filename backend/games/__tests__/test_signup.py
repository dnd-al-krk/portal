from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import IntegrityError, connections, transaction

from games.models import GameSessionPlayerSignUp


@pytest.mark.django_db
def test_signup_is_unique_only_for_the_same_game_and_player(game_session_factory, profile_factory):
    game, other_game = game_session_factory.create_batch(2)
    player, other_player = profile_factory.create_batch(2)
    signups = GameSessionPlayerSignUp.objects
    signups.create(game=game, player=player)
    signups.create(game=other_game, player=player)
    signups.create(game=game, player=other_player)

    with pytest.raises(IntegrityError), transaction.atomic():
        signups.create(game=game, player=player)

    assert game.players.count() == 2


@pytest.mark.django_db(transaction=True)
def test_concurrent_signup_inserts_only_one_row(game_session_factory, profile_factory):
    game = game_session_factory()
    player = profile_factory()
    start = Barrier(2, timeout=10)

    def insert():
        try:
            start.wait()
            GameSessionPlayerSignUp.objects.create(game_id=game.pk, player_id=player.pk)
            return True
        except IntegrityError:
            return False
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        attempts = [pool.submit(insert) for _ in range(2)]
        assert sorted(attempt.result() for attempt in attempts) == [False, True]

    assert GameSessionPlayerSignUp.objects.filter(game=game, player=player).count() == 1
