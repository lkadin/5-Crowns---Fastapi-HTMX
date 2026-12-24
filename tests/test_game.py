from five_crowns import Player
from five_crowns import Action
from five_crowns import GameStatus, ActionStatus


class TestGame:
    def test_initialization(self, game):
        assert game.players == {}
        assert game.game_status == GameStatus.NOT_STARTED
        assert game.actions == []

    def test_next_turn(self, game_ready):
        game_ready.start_game()
        turn = game_ready.whose_turn()
        game_ready.next_turn()
        assert game_ready.whose_turn() != turn

    def test_whose_turn_name(self, game_ready):
        assert (
            game_ready.whose_turn_name()
            == game_ready.players[
                game_ready.player_id_from_index(game_ready.whose_turn())
            ].name
        )

    def test_whose_turn(self, game_ready):
        assert isinstance(game_ready.whose_turn(), int)

    def test_add_all_actions(self, game_ready):
        game_ready.set_game_status(None)
        game_ready.add_all_actions()
        assert len(game_ready.actions) == 7

        game_ready.set_game_status(GameStatus.WAITING)
        game_ready.add_all_actions()
        assert len(game_ready.actions) == 7

        game_ready.set_game_status(GameStatus.IN_PROGRESS)
        game_ready.add_all_actions()
        assert len(game_ready.actions) == 7

    def test_enable_all_actions(self, game_ready):
        for action in game_ready.actions:
            if action.name not in (
                "Start",
                "Restart",
                "Pick_from_discard",
                "Pick_from_deck",
                "Next_round",
                "Go_out",
            ):
                assert action.action_status == ActionStatus.ENABLED

    def test_wait(self, game):
        game.wait()
        assert game.game_status == GameStatus.WAITING

    def test_start(self, game_ready):
        game_ready.start_game()
        assert game_ready.deck is not None
        assert len(game_ready.deck.cards) == 109
        assert len(game_ready.actions) > 0

    def test_your_turn(self, game_ready):
        assert isinstance(game_ready.your_turn(), bool)

    def test_player(self, game_ready, ids):
        assert isinstance(game_ready.player("1"), Player)

    def test_deal(self, game_ready, ids):
        for player in game_ready.players.values():
            assert len(player.hand) == 3

    def test_action_from_action_name(self, game_ready):
        for action in game_ready.actions:
            assert isinstance(game_ready.action_from_action_name(action.name), Action)
        assert game_ready.action_from_action_name(None).name == "No_action"
        assert game_ready.action_from_action_name("FRED").name == "No_action"
        assert isinstance(game_ready.action_from_action_name("Assassinate"), Action)

    def test_process_action(self, game_ready):
        for action in game_ready.actions:
            assert game_ready.process_action(action, game_ready.user_id) is None

    def test_process_action_start(self, game_ready):
        action = Action(
            "Start",
            ActionStatus.ENABLED,
        )
        user_id = game_ready.user_id
        game_ready.set_game_status(GameStatus.WAITING)
        game_ready.process_action(action, user_id)
        assert game_ready.game_status == GameStatus.IN_PROGRESS

    def test_non_turn_player_cannot_restart(self, game_ready):
        restart = Action("Restart", ActionStatus.ENABLED)
        turn_player_id = game_ready.player_id_from_index(
            game_ready.current_player_index
        )
        non_turn_player_id = next(
            player_id
            for player_id in game_ready.players
            if player_id != turn_player_id
        )

        round_before = game_ready.round_number
        status_before = game_ready.game_status
        turn_before = game_ready.current_player_index

        game_ready.process_action(restart, non_turn_player_id)

        assert game_ready.round_number == round_before
        assert game_ready.game_status == status_before
        assert game_ready.current_player_index == turn_before

    def test_player_id(self, game_ready, ids):
        assert game_ready.player_id("Lee") == "1"

    def test_set_current_action(self, game_ready):
        game_ready.set_current_action("Start", "1")
        assert game_ready.get_current_action().name == "Start"

    def test_set_game_status(self, game_ready):
        assert game_ready.get_game_status() == GameStatus.IN_PROGRESS
        game_ready.set_game_status(GameStatus.WAITING)
        assert game_ready.get_game_status() == GameStatus.WAITING

    def test_next_round(self, game_ready):
        assert len(game_ready.deck.cards) == 109
        game_ready.player("1").draw(game_ready.deck)
        assert len(game_ready.deck.cards) == 108
        starting_player = game_ready.whose_turn()
        current_round = game_ready.round_number
        game_ready.start_round()
        assert game_ready.round_number == current_round + 1
        assert game_ready.whose_turn() == (starting_player + 1) % len(game_ready.players)
        # expected deck size after new round: full deck minus cards dealt and one discard
        full_deck_size = len(__import__("five_crowns").Deck().cards)
        expected = (
            full_deck_size - (game_ready.round_number * len(game_ready.players)) - 1
        )
        assert len(game_ready.deck.cards) == expected

    def test_next_round_rotates_from_original_round_starter(self, game_ready):
        game_ready.round_number = 3
        game_ready.round_start_player_index = 0
        game_ready.current_player_index = 1

        game_ready.start_round()

        assert game_ready.whose_turn() == 1

    def test_next_round_rotation_wraps_to_first_player(self, game_ready):
        game_ready.round_number = 3
        game_ready.round_start_player_index = len(game_ready.players) - 1
        game_ready.current_player_index = 0

        game_ready.start_round()

        assert game_ready.whose_turn() == 0

    def test_sort(self, game_ready):
        user_id = "1"
        player = game_ready.player(user_id)
        original_cards = player.hand.copy()
        old_index = 2
        new_index = 0

        game_ready.sort_cards(user_id, old_index, new_index)
        expected_order = [original_cards[2], original_cards[0], original_cards[1]]
        assert (
            player.hand == expected_order
        ), "Complete hand order doesn't match expected"

    def test_sort_rejects_invalid_indices_without_changing_hand(self, game_ready):
        user_id = "1"
        player = game_ready.player(user_id)
        original_cards = player.hand.copy()

        assert game_ready.sort_cards(user_id, -1, 0) is False
        assert player.hand == original_cards

        assert game_ready.sort_cards(user_id, 0, len(player.hand)) is False
        assert player.hand == original_cards

        assert game_ready.sort_cards(user_id, True, 0) is False
        assert player.hand == original_cards

    def test_round_wild(self, game_ready):
        game_ready.round_number = 3
        assert game_ready.round_wild() == "3's are wild"

        game_ready.round_number = 10
        assert game_ready.round_wild() == "10's are wild"

        game_ready.round_number = 11
        assert game_ready.round_wild() == "Jack's are wild"

        game_ready.round_number = 12
        assert game_ready.round_wild() == "Queen's are wild"

        game_ready.round_number = 13
        assert game_ready.round_wild() == "King's are wild"

    def test_total_score_card_ignores_unplayed_rounds(self, game_ready):
        game_ready.score_card = {3: [10, 20]}

        assert game_ready.total_score_card() == [10, 20]

