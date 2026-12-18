from open_raccoon.domain.services.stack import bottom_position, position_between, top_position


def test_positions_keep_the_order_they_describe():
    positions = [1024.0, 2048.0]
    assert bottom_position(positions) > 2048.0
    assert top_position(positions) < 1024.0
    assert 1024.0 < position_between(1024.0, 2048.0) < 2048.0
    assert bottom_position([]) > top_position([])
