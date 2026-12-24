from five_crowns import Card, SUIT
from pathlib import Path


def test_mobile_voice_and_ding_templates_include_ios_fallbacks():
    template_dir = Path(__file__).resolve().parents[1] / "templates"

    voice_template = (template_dir / "htmx_user_generic.html").read_text(encoding="utf-8")
    ding_template = (template_dir / "ding.html").read_text(encoding="utf-8")

    assert "primeVoice" in voice_template
    assert "primeAudio" in voice_template
    assert "function isIOS()" in voice_template
    assert "!isIOS()" in voice_template
    assert "MutationObserver" in voice_template
    assert "announcePlayerWentOut" in voice_template
    assert "data-out-player-name" in (template_dir / "out_cards.html").read_text(encoding="utf-8")
    assert "Enable turn voice &amp; sound" not in voice_template
    assert "Enable turn voice & sound" in voice_template
    assert 'id="enable-notifications"' in voice_template
    assert "window.dingAudio" in voice_template
    assert "window.dingAudio" in ding_template
    assert "speechSynthesis.resume()" in voice_template
    assert "getPreferredVoice" in voice_template
    assert 'iPad|iPhone|iPod' in ding_template
    assert 'audio.play().catch' in ding_template


def test_show_hand(content, game_ready):
    player = game_ready.player("1")
    game_ready.current_player_index = 0
    game_ready.exchange_in_progress = True
    game_ready.disable_one_action("Sort_cards")
    hand = content.show_hand(player)
    assert len(hand) >= 100
    assert 'class="sort-cards-action"' in hand
    assert 'class="action-button">Sort Cards</button>' in hand
    assert "<button hidden" not in hand
    assert hand.index('class="sort-cards-action"') < hand.index('id="listForSorting"')
    assert """<div class=""" in hand
    assert 'class="long-press-card"' in hand
    assert 'hx-trigger="discard-long-press"' in hand
    assert 'holdDuration = 700' in hand
    assert "Long press a card to discard" in hand
    player = game_ready.player("2")
    game_ready.exchange_in_progress = True
    assert len(content.show_hand(player)) >= 100
    assert """<div class=""" in content.show_hand(player)


def test_sort_button_hidden_when_disabled_outside_discarding_mode(content, game_ready):
    game_ready.disable_one_action("Sort_cards")

    hand = content.show_hand(game_ready.player("1"))

    assert "<button hidden" in hand


def test_show_hand_highlights_round_wilds_but_not_jokers(content, game_ready):
    game_ready.round_number = 11
    player = game_ready.player("1")
    player.hand = [
        Card(SUIT.HEART, 11),
        Card(SUIT.JOKER, 99),
        Card(SUIT.CLUB, 13),
    ]

    hand = content.show_hand(player)

    assert 'class="card wild-card"\n    data-card="heart-11"' in hand
    assert 'class="card"\n    data-card="joker-99"' in hand
    assert 'class="card"\n    data-card="club-13"' in hand


def test_show_table(content):
    table = content.show_table()
    assert len(table) >= 100
    assert """<div hx-swap-oob="innerHTML:#table">""" in table
    assert table.index('id="listForSorting"') < table.index('id="scores"')
    assert table.index('id="scores"') < table.index("Room:")


def test_show_turn(content, game_ready):
    game_ready.current_player_index = 0
    rendered = content.show_turn()
    assert """<div id="turn""" in rendered
    assert 'data-turn-name="Lee"' in rendered


def test_show_ding_only_for_player_whose_turn_it_is(content, game_ready):
    game_ready.current_player_index = 0
    game_ready.ding = True

    assert "<audio" in content.show_ding()
    assert "<audio" not in content.show_turn()

    content.user_id = "2"
    assert "<audio" not in content.show_ding()
    assert "<audio" not in content.show_turn()


def test_show_alert(content):
    assert len(content.show_game_alert()) > 10


def test_show_actions(content):
    actions = content.show_actions()
    assert len(actions) > 10
    assert 'id="Sort_cards"' not in actions


def test_show_discard(content):
    assert len(content.show_discard()) > 10


def test_show_out_cards(content):
    assert len(content.show_out_cards()) > 10


def test_show_out_cards_sorts_winning_hand_without_reordering_it(content, game_ready):
    player = game_ready.player("1")
    original_hand = [
        Card(SUIT.HEART, 6),
        Card(SUIT.CLUB, 9),
        Card(SUIT.HEART, 4),
        Card(SUIT.HEART, 5),
    ]
    player.hand = original_hand.copy()
    game_ready.out_cards = player.hand
    game_ready.out_cards_player_id = player.id

    rendered = content.show_out_cards()

    assert rendered.index('data-card="heart-4"') < rendered.index('data-card="heart-5"')
    assert rendered.index('data-card="heart-5"') < rendered.index('data-card="heart-6"')
    assert rendered.index('data-card="heart-6"') < rendered.index('data-card="club-9"')
    assert player.hand == original_hand


def test_show_score_card(content):
    assert len(content.show_score_card()) > 10


def test_show_player_alert(content):
    assert len(content.show_player_alert("1")) > 10
    assert len(content.show_player_alert("92")) > 10
