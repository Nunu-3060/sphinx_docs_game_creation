"""自動操作で、すべてのステージを最後まで進めるか確かめる。"""

import pytest
from pyxel.cube import Vec3

import sky_crystal as game
from sky_crystal import Controls, FloorKind, World

TIME_LIMIT = 120 * game.FPS

# 床の中心を順にたどるだけでは進めない所で、追加で通る点 (床の番号ごと)
DETOURS: dict[tuple[int, int], tuple[Vec3, ...]] = {
    (2, 5): (Vec3(22, 80, -335), Vec3(-22, 80, -335), Vec3(-22, 80, -305)),
}


class AutoPlayer:
    """床を進む順にたどり、足場が途切れる所でジャンプする。"""

    def __init__(self, world: World, stage_index: int) -> None:
        self.world = world
        self.stage_index = stage_index
        self.index = 0
        self.detours: list[Vec3] = []

    def controls(self) -> Controls:
        player = self.world.player
        pos = player.transform.pos
        self.update_index(pos)
        floor = self.world.floors[self.index]
        if self.detours:
            aim = self.detours[0]
        elif self.index == len(self.world.floors) - 1 and player.ride is floor:
            aim = self.world.goal.transform.pos
        else:
            aim = floor.transform.pos
        right = self.sign(aim.x - pos.x)
        forward = self.sign(pos.z - aim.z)
        if not player.on_floor:
            return Controls(right=right, forward=forward, jump_held=True)
        if self.enemy_is_near(pos):
            return Controls(right=right, forward=forward, jump=True, jump_held=True)
        ahead = pos + Vec3(right, 0, -forward).normalize() * 10
        if self.world.raycast(ahead, Vec3.DOWN, 20, tags={"ground"}) is not None:
            return Controls(right=right, forward=forward)
        if self.can_reach(pos):
            return Controls(right=right, forward=forward, jump=True, jump_held=True)
        return Controls()  # 動く床が近づくのを待つ

    def update_index(self, pos: Vec3) -> None:
        if self.detours and self.flat_distance(pos, self.detours[0]) < 5:
            self.detours.pop(0)
        floors = self.world.floors
        target = floors[self.index]
        if isinstance(target, game.JumpPad) and self.world.player.body.velocity.y > game.JUMP_SPEED:
            self.index += 1  # ジャンプ台で跳ね上がった
            return
        ride = self.world.player.ride
        if ride is None or ride not in floors or self.detours:
            return
        landed = floors.index(ride)
        if landed >= self.index and landed + 1 < len(floors):
            if landed == self.index:
                self.detours = list(DETOURS.get((self.stage_index, landed), ()))
            self.index = landed + 1

    def can_reach(self, pos: Vec3) -> bool:
        """次の床の縁までの距離と高さが、ジャンプで届く範囲か。"""
        floor = self.world.floors[self.index]
        center = floor.transform.pos
        gap_x = max(abs(center.x - pos.x) - floor.size.x / 2, 0)
        gap_z = max(abs(center.z - pos.z) - floor.size.z / 2, 0)
        rise = center.y + floor.size.y / 2 - (pos.y - game.PLAYER_RADIUS)
        return Vec3(gap_x, 0, gap_z).length() < 48 and rise < 30 and self.index > 0

    def enemy_is_near(self, pos: Vec3) -> bool:
        return any(
            isinstance(node, game.Enemy) and node.active and node.transform.pos.distance_to(pos) < 26
            for node in self.world.children
        )

    @staticmethod
    def sign(value: float) -> int:
        return 0 if abs(value) < 2 else (1 if value > 0 else -1)

    @staticmethod
    def flat_distance(a: Vec3, b: Vec3) -> float:
        return Vec3(a.x - b.x, 0, a.z - b.z).length()


@pytest.mark.parametrize("stage_index", range(len(game.STAGES)))
def test_stage_can_be_finished(stage_index: int) -> None:
    world = World(game.STAGES[stage_index])
    world.goal.opened = True  # ここでは道のりだけを調べる
    player = AutoPlayer(world, stage_index)
    for _ in range(TIME_LIMIT):
        world.step(player.controls())
        if world.cleared or world.lives == 0:
            break
    print(f"stage {stage_index + 1}: crystal {world.crystals}/{world.need}, lives {world.lives}")
    assert world.cleared, f"floor {player.index}, pos {world.player.transform.pos}, lives {world.lives}"


def test_moving_floors_have_destination() -> None:
    for stage in game.STAGES:
        for floor in stage.floors:
            assert (floor.kind is FloorKind.MOVING) == (floor.to is not None)
