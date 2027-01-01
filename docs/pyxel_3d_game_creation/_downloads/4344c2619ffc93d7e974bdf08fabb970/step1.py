"""ステップ 1: 平らな地面の上でプレイヤーを動かす。

矢印キー: 移動  スペースキー: ジャンプ
"""

from typing import NamedTuple

import pyxel
from pyxel.cube import Camera, Mat4, Node, Shading, Vec3

WIDTH = 256
HEIGHT = 192
FPS = 60

# プレイヤーの動き (長さの単位は 3D 空間の 1、時間の単位は 1 フレーム)
PLAYER_RADIUS = 6.0
MOVE_SPEED = 1.5
GROUND_ACCEL = 0.15
AIR_ACCEL = 0.08
GRAVITY = 0.15
JUMP_SPEED = 3.6
MAX_FALL_SPEED = 5.0
TURN_RATE = 0.25

FLAT = Mat4.from_euler(Vec3(-90, 0, 0))  # XY 平面の図形を水平に寝かせる回転


class Controls(NamedTuple):
    """1 フレーム分の操作。"""

    right: int = 0  # 右が 1、左が -1
    forward: int = 0  # 奥が 1、手前が -1
    jump: bool = False  # ジャンプキーを押した瞬間だけ True


def any_btn(*keys: int) -> bool:
    return any(pyxel.btn(key) for key in keys)


def any_btnp(*keys: int) -> bool:
    return any(pyxel.btnp(key) for key in keys)


def read_controls() -> Controls:
    """キーボードとゲームパッドの状態を Controls にまとめる。"""
    right = any_btn(pyxel.KEY_RIGHT, pyxel.GAMEPAD1_BUTTON_DPAD_RIGHT)
    left = any_btn(pyxel.KEY_LEFT, pyxel.GAMEPAD1_BUTTON_DPAD_LEFT)
    up = any_btn(pyxel.KEY_UP, pyxel.GAMEPAD1_BUTTON_DPAD_UP)
    down = any_btn(pyxel.KEY_DOWN, pyxel.GAMEPAD1_BUTTON_DPAD_DOWN)
    return Controls(
        right=right - left,
        forward=up - down,
        jump=any_btnp(pyxel.KEY_SPACE, pyxel.GAMEPAD1_BUTTON_A),
    )


def approach(current: Vec3, target: Vec3, step: float) -> Vec3:
    """current を target へ、長さ step を超えない範囲で近づける。"""
    return current + (target - current).clamp_length(step)


def turn_toward(angle: float, target: float, rate: float) -> float:
    """角度 angle を target へ、近い方の向きに差の rate 倍だけ回す。"""
    diff = (target - angle + 180) % 360 - 180
    return angle + diff * rate


def heading_of(direction: Vec3) -> float:
    """水平な向きを、正面 (-Z) を 0 度とする Y 軸まわりの角度に直す。"""
    return pyxel.atan2(-direction.x, -direction.z)


class Ground(Node):
    """市松模様の平らな地面。"""

    def on_draw(self) -> None:
        for i in range(-3, 3):
            for j in range(-3, 3):
                center = Vec3(i * 40 + 20, 0, j * 40 + 20)
                color = 3 if (i + j) % 2 == 0 else 11
                self.rect(Mat4.from_translation(center) * FLAT, 40, 40, color)


class Player(Node):
    """プレイヤー。"""

    def __init__(self, world: "World", start: Vec3) -> None:
        super().__init__()
        self.world = world
        self.transform = Mat4.from_translation(start + Vec3(0, PLAYER_RADIUS, 0))
        self.velocity = Vec3.ZERO
        self.on_floor = True
        self.heading = 0.0

    def on_update(self) -> None:
        self.run()
        self.jump_and_fall()

        pos = self.transform.pos + self.velocity
        self.on_floor = pos.y <= PLAYER_RADIUS
        if self.on_floor:
            pos = Vec3(pos.x, PLAYER_RADIUS, pos.z)
            self.velocity = Vec3(self.velocity.x, 0, self.velocity.z)
        pos = Vec3(pyxel.clamp(pos.x, -114, 114), pos.y, pyxel.clamp(pos.z, -114, 114))
        self.transform = Mat4.from_translation(pos)

    def run(self) -> None:
        """入力の向きへ水平に加速する。"""
        controls = self.world.controls
        direction = (Vec3.RIGHT * controls.right + Vec3.FORWARD * controls.forward).normalize()

        vertical = Vec3(0, self.velocity.y, 0)
        horizontal = self.velocity - vertical
        accel = GROUND_ACCEL if self.on_floor else AIR_ACCEL
        self.velocity = approach(horizontal, direction * MOVE_SPEED, accel) + vertical

        if direction.length() > 0:
            self.heading = turn_toward(self.heading, heading_of(direction), TURN_RATE)

    def jump_and_fall(self) -> None:
        """重力とジャンプで縦の速度を変える。"""
        vy = max(self.velocity.y - GRAVITY, -MAX_FALL_SPEED)
        if self.world.controls.jump and self.on_floor:
            vy = JUMP_SPEED
        self.velocity = Vec3(self.velocity.x, vy, self.velocity.z)

    def on_draw(self) -> None:
        self.sphere(Vec3.ZERO, PLAYER_RADIUS, 8)
        facing = Mat4.from_euler(Vec3(0, self.heading, 0))
        self.box(facing * Mat4.from_translation(Vec3(0, 1, -PLAYER_RADIUS)), Vec3(3, 3, 3), 7)


class World(Node):
    """ゲーム内の世界。ノードの木の根になる。"""

    def __init__(self) -> None:
        super().__init__()
        self.controls = Controls()
        self.light = Shading(list(pyxel.colors))
        self.light.direction = Vec3(-0.4, -1.0, -0.6)
        self.shading = self.light
        eye = Camera()
        eye.clear_color = 6
        eye.transform = Mat4.look_at(Vec3(0, 110, 190), Vec3(0, 0, 20))
        self.camera = eye

        self.add_child(Ground())
        self.player = Player(self, Vec3.ZERO)
        self.add_child(self.player)

    def step(self, controls: Controls) -> None:
        """世界を 1 フレーム進める。"""
        self.controls = controls
        self.update()


class App:
    def __init__(self) -> None:
        pyxel.init(WIDTH, HEIGHT, title="SKY CRYSTAL", fps=FPS)
        self.world = World()
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        self.world.step(read_controls())

    def draw(self) -> None:
        self.world.draw(0, 0, WIDTH, HEIGHT)
        pyxel.text(4, 4, "ARROWS: MOVE  SPACE: JUMP", 1)


if __name__ == "__main__":
    App()
