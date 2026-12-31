import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from profiles.models import PlayerCharacter


@pytest.mark.django_db(transaction=True)
def test_signup_migration_preserves_details_and_rejects_conflicts(game_session_factory, profile_factory):
    game = game_session_factory()
    player = profile_factory()
    character = PlayerCharacter.objects.create(owner=player, name="Test Character")
    executor = MigrationExecutor(connection)
    targets = executor.loader.graph.leaf_nodes()
    state = executor.migrate([("games", "0016_alter_gamesessionplayersignup_reported")])
    signups = state.apps.get_model("games", "GameSessionPlayerSignUp").objects
    pair = {"game_id": game.pk, "player_id": player.pk}
    try:
        first = signups.create(**pair, reported=False)
        later = signups.create(**pair, character_id=character.pk, reported=True)
        with pytest.raises(RuntimeError, match="conflicting reported"):
            MigrationExecutor(connection).migrate(targets)
        assert signups.filter(**pair).count() == 2

        signups.filter(pk=later.pk).update(reported=None)
        MigrationExecutor(connection).migrate(targets)
        merged = signups.get(**pair)
        assert merged.pk == first.pk
        assert merged.character_id == character.pk
        assert merged.reported is False
    finally:
        signups.filter(**pair).delete()
        MigrationExecutor(connection).migrate(targets)
