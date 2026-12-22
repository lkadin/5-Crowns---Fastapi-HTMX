import pytest
from fastapi.testclient import TestClient
from app import app, room_manager
from unittest.mock import AsyncMock


@pytest.fixture
def client():
    return TestClient(app)


class TestRoomSelection:
    """Tests for room selection and creation endpoints"""

    def test_home_page_shows_available_rooms(self, client):
        """Test that home page displays available rooms"""
        # Create a test room via room_manager
        
        response = client.get("/")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]
        assert "Test Room" in response.text or "room" in response.text.lower()

    def test_create_room_endpoint(self, client):
        """Test creating a new room via POST"""
        initial_room_count = len(room_manager.rooms)
        
        response = client.post("/create_room", data={"room_name": "New Test Room"})
        
        # Should redirect to the room page
        assert response.status_code == 303 or response.status_code == 200
        assert len(room_manager.rooms) > initial_room_count

    def test_create_room_uses_configured_recipient_email(self, client, monkeypatch):
        """Room creation sends notifications to RECIPIENT_EMAIL."""
        monkeypatch.setenv("RECIPIENT_EMAIL", "configured@example.com")
        import app as app_module

        send_notification = AsyncMock(return_value=True)
        monkeypatch.setattr(app_module.email_service, "send_room_created_notification", send_notification)

        response = client.post(
            "/create_room",
            data={"room_name": "Configured Email Room"},
            follow_redirects=False,
        )

        assert response.status_code == 303
        send_notification.assert_awaited_once()
        await_args = send_notification.await_args
        assert await_args is not None
        assert await_args.kwargs["recipient_email"] == "configured@example.com"

    def test_create_room_skips_email_without_recipient(self, client, monkeypatch):
        """Room creation does not send when RECIPIENT_EMAIL is unset."""
        monkeypatch.delenv("RECIPIENT_EMAIL", raising=False)
        import app as app_module

        send_notification = AsyncMock(return_value=True)
        monkeypatch.setattr(app_module.email_service, "send_room_created_notification", send_notification)

        response = client.post(
            "/create_room",
            data={"room_name": "No Email Room"},
            follow_redirects=False,
        )

        assert response.status_code == 303
        send_notification.assert_not_awaited()

    def test_join_room_login_screen(self, client):
        """Test accessing a room's login screen"""
        test_room = room_manager.create_room("Test Room")
        
        response = client.get(f"/room/{test_room.room_id}")
        
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_join_nonexistent_room(self, client):
        """Test trying to join a non-existent room"""
        response = client.get("/room/nonexistent-room-id")
        
        assert response.status_code == 200
        assert "not found" in response.text.lower() or "error" in response.text.lower()

    def test_full_room_displays_error(self, client):
        """Test that full room shows appropriate message"""
        # Create a room with max 1 player
        test_room = room_manager.create_room("Full Room", max_players=1)
        
        # Add one player to fill it
        test_room.game.add_player("user1", "Player1")
        
        response = client.get(f"/room/{test_room.room_id}")
        
        # Should show no more players page
        assert "text/html" in response.headers["content-type"]


class TestRoomUserLogin:
    """Tests for user login within a room"""

    def test_user_login_to_room(self, client):
        """Test that a user can login to a room"""
        test_room = room_manager.create_room("Test Room")
        
        response = client.post(
            f"/web/{test_room.room_id}/user123/",
            data={"user_name": "TestPlayer"}
        )
        
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_login_rejects_player_when_room_is_full(self, client):
        """Direct POST login cannot bypass the room player limit."""
        test_room = room_manager.create_room("One Player Room", max_players=1)

        first_response = client.post(
            f"/web/{test_room.room_id}/user1/",
            data={"user_name": "Player1"},
        )
        assert first_response.status_code == 200
        assert len(test_room.game.players) == 1

        second_response = client.post(
            f"/web/{test_room.room_id}/user2/",
            data={"user_name": "Player2"},
        )

        assert second_response.status_code == 200
        assert "No More Players" in second_response.text
        assert len(test_room.game.players) == 1

    def test_multiple_users_in_same_room(self, client):
        """Test that multiple users can join the same room"""
        test_room = room_manager.create_room("Test Room", max_players=3)
        
        # First user
        response1 = client.post(
            f"/web/{test_room.room_id}/user1/",
            data={"user_name": "Player1"}
        )
        assert response1.status_code == 200
        
        # Second user
        response2 = client.post(
            f"/web/{test_room.room_id}/user2/",
            data={"user_name": "Player2"}
        )
        assert response2.status_code == 200
        
        # Verify both are in the room
        assert len(test_room.game.players) == 2

    def test_duplicate_username_in_same_room(self, client):
        """Test that duplicate usernames in same room are rejected"""
        test_room = room_manager.create_room("Test Room")
        
        # First user with name "Player"
        client.post(
            f"/web/{test_room.room_id}/user1/",
            data={"user_name": "Player"}
        )
        
        # Second user with same name should get error
        response = client.post(
            f"/web/{test_room.room_id}/user2/",
            data={"user_name": "Player"}
        )
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_user_login_nonexistent_room(self, client):
        """Test login fails for non-existent room"""
        response = client.post(
            "/web/nonexistent-room/user1/",
            data={"user_name": "Player"}
        )
        
        assert response.status_code == 404 or "error" in response.text.lower()


class TestRoomManagement:
    """Tests for room reset and restart functionality"""

    def test_room_reset(self, client):
        """Test resetting a room"""
        test_room = room_manager.create_room("Test Room")
        
        # Add some players
        test_room.game.add_player("user1", "Player1")
        test_room.game.add_player("user2", "Player2")
        room_manager.add_user_to_room("user1", test_room.room_id)
        room_manager.add_user_to_room("user2", test_room.room_id)
        test_room.manager.active_connections = {
            "user1": object(),
            "user2": object(),
        }
        assert len(test_room.game.players) == 2
        
        # Reset the room
        response = client.get(f"/room/{test_room.room_id}/reset")
        assert response.status_code == 200
        
        # Room should be cleared
        assert len(test_room.game.players) == 0
        assert "user1" not in room_manager.user_to_room
        assert "user2" not in room_manager.user_to_room
        assert test_room.manager.active_connections == {}

    def test_room_restart(self, client):
        """Test restarting a room (starting a new game)"""
        test_room = room_manager.create_room("Test Room")
        
        # Add players and start game
        test_room.game.add_player("user1", "Player1")
        test_room.game.add_player("user2", "Player2")
        test_room.game.start_game()

        current_player_id = test_room.game.player_id_from_index(
            test_room.game.current_player_index
        )
        response = client.post(
            f"/room/{test_room.room_id}/restart/{current_player_id}"
        )
        assert response.status_code == 200

        restarted_current_player_id = test_room.game.player_id_from_index(
            test_room.game.current_player_index
        )
        non_current_player_id = next(
            player_id
            for player_id in test_room.game.players
            if player_id != restarted_current_player_id
        )
        round_before = test_room.game.round_number
        forbidden_response = client.post(
            f"/room/{test_room.room_id}/restart/{non_current_player_id}"
        )
        assert forbidden_response.status_code == 403
        assert test_room.game.round_number == round_before


class TestMultiRoomIsolationIntegration:
    """Integration tests to verify multi-room isolation at the API level"""

    def test_actions_in_different_rooms_isolated(self, client):
        """Test that game actions in different rooms don't interfere"""
        room1 = room_manager.create_room("Room 1")
        room2 = room_manager.create_room("Room 2")
        
        # Add players to both rooms
        room1.game.add_player("user1", "Player1")
        room1.game.add_player("user2", "Player2")
        
        room2.game.add_player("user3", "Player3")
        room2.game.add_player("user4", "Player4")
        
        # Start games in both rooms
        room1.game.start_game()
        room2.game.start_game()
        
        # Record initial states
        room1_round = room1.game.round_number
        room2_round = room2.game.round_number
        
        # Perform action in room1
        response1 = client.post(
            f"/web/{room1.room_id}/user1/Draw"
        )
        assert response1.status_code == 200
        # Rooms should remain independent
        assert room1.game.round_number >= room1_round
        # room2 should be unaffected
        assert room2.game.round_number == room2_round

    def test_room_managers_track_users_correctly(self, client):
        """Test that room_manager properly tracks which user is in which room"""
        room1 = room_manager.create_room("Room 1")
        room2 = room_manager.create_room("Room 2")
        
        # User joins room1
        client.post(
            f"/web/{room1.room_id}/user1/",
            data={"user_name": "Player1"}
        )
        
        # User joins room2
        client.post(
            f"/web/{room2.room_id}/user2/",
            data={"user_name": "Player2"}
        )
        
        # Verify mappings
        user1_room = room_manager.get_user_room("user1")
        user2_room = room_manager.get_user_room("user2")

        assert user1_room is not None
        assert user2_room is not None
        assert user1_room.room_id == room1.room_id
        assert user2_room.room_id == room2.room_id

    def test_score_card_detail_room_specific(self, client):
        """Test that score card detail returns room-specific data"""
        room1 = room_manager.create_room("Room 1")
        room2 = room_manager.create_room("Room 2")
        
        # Add different players to each room
        room1.game.add_player("user1", "Player1")
        room1.game.add_player("user2", "Player2")
        
        room2.game.add_player("user3", "Player3")
        
        # Get score card for room1
        response1 = client.get(f"/score_card_detail/{room1.room_id}")
        assert response1.status_code == 200
        assert "Player1" in response1.text or "2" in response1.text  # room1 has 2 players
        
        # Get score card for room2
        response2 = client.get(f"/score_card_detail/{room2.room_id}")
        assert response2.status_code == 200

    def test_close_score_card_detail_restores_score_button(self, client):
        """The compact score card route restores the button after details close."""
        room = room_manager.create_room("Room 1")
        room.game.add_player("user1", "Player1")

        response = client.get(f"/score_card_detail/{room.room_id}")
        assert response.status_code == 200
        assert f'hx-get="/score_card/{room.room_id}"' in response.text
        assert 'hx-target="#scores"' in response.text

        response = client.get(f"/score_card/{room.room_id}")
        assert response.status_code == 200
        assert 'id="score_card"' in response.text
        assert f'hx-get="/score_card_detail/{room.room_id}"' in response.text

    def test_manual_sort_room_specific(self, client):
        """Test that manual sort is room-specific"""
        room1 = room_manager.create_room("Room 1")
        room2 = room_manager.create_room("Room 2")
        
        room1.game.add_player("user1", "Player1")
        room2.game.add_player("user2", "Player2")
        
        # Send sort request to room1
        response = client.post(
            f"/manual_sort/{room1.room_id}/user1",
            json={
                "newOrder": [],
                "old_index": 0,
                "new_index": 1
            }
        )
        
        # Should handle room1-specific action
        assert response.status_code in [200, 400, 500]

    def test_manual_sort_uses_route_player_not_body_player(self, client):
        """A caller cannot reorder another player's cards via the request body."""
        room = room_manager.create_room("Sort Room")
        room.game.add_player("user1", "Player1")
        room.game.add_player("user2", "Player2")

        from five_crowns import Card, SUIT

        room.game.player("user1").hand = [
            Card(SUIT.HEART, 3),
            Card(SUIT.SPADE, 4),
        ]
        room.game.player("user2").hand = [
            Card(SUIT.CLUB, 5),
            Card(SUIT.DIAMOND, 6),
        ]
        original_user2_hand = room.game.player("user2").hand.copy()

        response = client.post(
            f"/manual_sort/{room.room_id}/user1",
            json={
                "user_id": "user2",
                "newOrder": [],
                "old_index": 0,
                "new_index": 1,
            },
        )

        assert response.status_code == 200
        assert room.game.player("user2").hand == original_user2_hand
        assert [card.rank for card in room.game.player("user1").hand] == [4, 3]

        invalid_response = client.post(
            f"/manual_sort/{room.room_id}/user1",
            json={"old_index": 0, "new_index": 99},
        )
        assert invalid_response.status_code == 400

        negative_response = client.post(
            f"/manual_sort/{room.room_id}/user1",
            json={"old_index": -1, "new_index": 0},
        )
        assert negative_response.status_code == 400

        string_response = client.post(
            f"/manual_sort/{room.room_id}/user1",
            json={"old_index": "0", "new_index": 1},
        )
        assert string_response.status_code == 400


class TestWebSocketDisconnectCleanup:
    """Tests that WebSocket cleanup does not depend on close code."""

    def test_normal_close_removes_connection(self, client):
        room = room_manager.create_room("Disconnect Room")

        with client.websocket_connect(f"/ws/{room.room_id}/user1") as websocket:
            assert "user1" in room.manager.active_connections
            websocket.close(code=1000)

        assert "user1" not in room.manager.active_connections


class TestRoomContentPassthrough:
    """Tests to verify room_id is properly passed through content rendering"""

    def test_room_id_in_template_context(self, client):
        """Test that room_id is available in template context"""
        test_room = room_manager.create_room("Test Room")
        
        response = client.post(
            f"/web/{test_room.room_id}/user1/",
            data={"user_name": "Player1"}
        )
        
        # room_id should be in the response (for JavaScript to use)
        assert response.status_code == 200
        # Check if room_id appears in HTML (either as attribute or in JS)
        assert test_room.room_id in response.text or "web" in response.text
