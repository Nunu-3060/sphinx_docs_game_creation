"""SKY CRYSTAL の部品ごとのテスト。"""

import pytest
from pyxel.cube import Vec3

import sky_crystal as game
from sky_crystal import Controls, EnemyState, FloorData, FloorKind, StageData, World


def make_world(*floors: FloorData, **options: object) -> World:
    """テスト用の小さなステージを作る。"""
    values: dict[str, object] = {
        "name": "TEST",
        "need": 1,
        "sky": (12, 6),
        "grass": 11,
        "soil": 4,
        "floors": floors or (FloorData((0, 0, 0), (200, 20, 200)),),
        "crystals": (),
        "goal": (0, 0, 90),
    }
    world = World(StageData(**(values | options)))  # type: ignore[arg-type]
    advance(world, 10)  # 床に落ち着くまで待つ
    return world


def advance(world: World, frames: int, controls: Controls = Controls()) -> None:
    for _ in range(frames):
        world.step(controls)


def place(world: World, pos: Vec3, velocity: Vec3 = Vec3.ZERO) -> None:
    """プレイヤーの足元を pos に移す。"""
    world.player.respawn(pos)
    world.player.body.velocity = velocity


@pytest.fixture
def world() -> World:
    return make_world()


def test_player_stands_on_floor(world: World) -> None:
    assert world.player.on_floor
    assert world.player.transform.pos.y == pytest.approx(game.PLAYER_RADIUS, abs=0.01)


def test_run_speed_is_limited(world: World) -> None:
    advance(world, 60, Controls(right=1, forward=1))
    velocity = world.player.body.velocity
    assert Vec3(velocity.x, 0, velocity.z).length() == pytest.approx(game.MOVE_SPEED, abs=0.01)


def test_jump_height(world: World) -> None:
    world.step(Controls(jump=True, jump_held=True))
    highest = 0.0
    for _ in range(60):
        world.step(Controls(jump_held=True))
        highest = max(highest, world.player.transform.pos.y - game.PLAYER_RADIUS)
    assert highest == pytest.approx(game.JUMP_SPEED**2 / (2 * game.GRAVITY), rel=0.1)


def test_short_press_makes_low_jump(world: World) -> None:
    world.step(Controls(jump=True, jump_held=True))
    highest = 0.0
    for _ in range(60):
        world.step(Controls())
        highest = max(highest, world.player.transform.pos.y - game.PLAYER_RADIUS)
    assert 5 < highest < 20


def test_jump_just_after_leaving_floor() -> None:
    world = make_world(FloorData((0, 0, 0), (40, 20, 40)))
    while world.player.on_floor:
        world.step(Controls(right=1))
    advance(world, 3)
    world.step(Controls(jump=True, jump_held=True))
    assert world.player.body.velocity.y == pytest.approx(game.JUMP_SPEED)


def test_wall_stops_player() -> None:
    world = make_world(walls=(FloorData((40, 40, 0), (10, 40, 200)),))
    advance(world, 90, Controls(right=1))
    assert world.player.transform.pos.x == pytest.approx(35 - game.PLAYER_RADIUS, abs=0.1)


def test_moving_floor_carries_player() -> None:
    world = make_world(FloorData((0, 0, 0), (40, 8, 40), FloorKind.MOVING, (100, 30, 0)))
    advance(world, 100)
    floor = world.floors[0].transform.pos
    player = world.player.transform.pos
    assert floor.x > 50
    assert player.x == pytest.approx(floor.x, abs=0.5)
    assert world.player.on_floor


def test_crumbling_floor_disappears_and_returns() -> None:
    world = make_world(FloorData((0, 0, 0), (40, 8, 40), FloorKind.CRUMBLE))
    floor = world.floors[0]
    advance(world, game.CRUMBLE_FRAMES)
    assert floor.collider is None
    advance(world, game.CRUMBLE_RETURN_FRAMES)
    assert floor.collider is not None


def test_jump_pad_launches_higher_than_jump() -> None:
    world = make_world(FloorData((0, 0, 0), (200, 20, 200)), FloorData((60, 1, 0), (24, 8, 24), FloorKind.PAD))
    place(world, Vec3(60, 3, 0))
    highest = 0.0
    for _ in range(60):
        world.step(Controls())
        highest = max(highest, world.player.transform.pos.y)
    assert highest > 80


def test_crystal_opens_goal_and_goal_clears_stage() -> None:
    world = make_world(crystals=((50, 10, 0),))
    place(world, Vec3(0, 0, 90))
    advance(world, 5)
    assert not world.cleared
    place(world, Vec3(50, 0, 0))
    advance(world, 5)
    assert world.crystals == 1
    assert world.goal.opened
    place(world, Vec3(0, 0, 90))
    advance(world, 5)
    assert world.cleared


def test_falling_costs_life_and_returns_to_checkpoint() -> None:
    world = make_world(checkpoints=((50, 0, 50),))
    place(world, Vec3(50, 0, 50))
    advance(world, 5)
    place(world, Vec3(500, 0, 0))
    advance(world, 120)
    assert world.lives == game.MAX_LIVES - 1
    assert world.player.transform.pos.distance_to(Vec3(50, 6, 50)) < 1


def test_touching_enemy_from_side_hurts_once() -> None:
    world = make_world(patrols=(((50, 0, 0), (50, 0, 1)),))
    place(world, Vec3(42, 0, 0))
    advance(world, 30)
    assert world.lives == game.MAX_LIVES - 1


def test_stomping_enemy_defeats_it() -> None:
    world = make_world(patrols=(((50, 0, 0), (50, 0, 1)),))
    enemy = next(node for node in world.children if isinstance(node, game.PatrolEnemy))
    place(world, Vec3(50, 30, 0))
    advance(world, 40)
    assert enemy.state is EnemyState.DEFEATED
    assert world.lives == game.MAX_LIVES


def test_chaser_finds_player_and_gives_up() -> None:
    world = make_world(FloorData((0, 0, 0), (300, 20, 300)), chasers=(((100, 0, 0), 40),))
    enemy = next(node for node in world.children if isinstance(node, game.ChaserEnemy))
    place(world, Vec3(100, 0, -35))
    advance(world, 3)
    states = [enemy.state]
    place(world, Vec3(0, 0, 0))
    advance(world, 300)
    states.append(enemy.state)
    assert states == [EnemyState.CHASE, EnemyState.WALK]


def test_camera_moves_closer_when_blocked() -> None:
    world = make_world(walls=(FloorData((0, 100, 40), (200, 100, 4)),))
    advance(world, 30)
    eye = world.rig.camera.transform.pos
    assert eye.distance_to(world.player.transform.pos) < 60


def test_all_stages_have_enough_crystals() -> None:
    for stage in game.STAGES:
        assert stage.need <= len(stage.crystals)


@pytest.mark.parametrize(("frames", "text"), [(0, "0:00.00"), (90, "0:01.50"), (3661, "1:01.01")])
def test_format_time(frames: int, text: str) -> None:
    assert game.format_time(frames) == text
