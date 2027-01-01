"""ステップ 2: 当たり判定を入れて、島から島へ跳び渡る。

矢印キー: 移動  スペースキー: ジャンプ
"""

from typing import NamedTuple

import pyxel
from pyxel.cube import Camera, Collider, Contact, Mat4, Node, Shading, Vec3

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
GROUND_NORMAL_Y = 0.5  # 法線の y 成分がこれより大きい面を床とみなす
FALL_LIMIT = -150.0  # これより下に落ちたら復帰する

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


class Block(Node):
    """乗ったりぶつかったりできる箱。位置は上面の中心で指定する。"""

    def __init__(self, top: Vec3, size: Vec3, color: int = 11) -> None:
        super().__init__()
        self.size = size
        self.color = color
        self.transform = Mat4.from_translation(top - Vec3(0, size.y / 2, 0))
        self.collider = Collider(size=size, mass=0)
        self.tags = {"ground"}

    def on_draw(self) -> None:
        self.box(Mat4.IDENTITY, self.size, self.color)


class Player(Node):
    """プレイヤー。"""

    def __init__(self, world: "World", start: Vec3) -> None:
        super().__init__()
        self.world = world
        # 重力と減衰は自分で計算するので 0 にする
        self.body = Collider(radius=PLAYER_RADIUS, mass=1, gravity=0, linear_damp=0, angular_damp=0)
        self.collider = self.body
        self.respawn(start)

    def respawn(self, floor: Vec3) -> None:
        """足元が floor になる位置で、止まった状態から始める。"""
        self.transform = Mat4.from_translation(floor + Vec3(0, PLAYER_RADIUS, 0))
        self.body.velocity = Vec3.ZERO
        self.on_floor = False
        self.pushed = Vec3.ZERO  # このフレームで押し戻した量
        self.heading = 0.0

    def on_update(self) -> None:
        self.run()
        self.jump_and_fall()

        # 接地の情報は、この後の on_collide で改めて設定する
        self.on_floor = False
        self.pushed = Vec3.ZERO

    def run(self) -> None:
        """入力の向きへ水平に加速する。"""
        controls = self.world.controls
        direction = (Vec3.RIGHT * controls.right + Vec3.FORWARD * controls.forward).normalize()

        vertical = Vec3(0, self.body.velocity.y, 0)
        horizontal = self.body.velocity - vertical
        accel = GROUND_ACCEL if self.on_floor else AIR_ACCEL
        self.body.velocity = approach(horizontal, direction * MOVE_SPEED, accel) + vertical

        if direction.length() > 0:
            self.heading = turn_toward(self.heading, heading_of(direction), TURN_RATE)

    def jump_and_fall(self) -> None:
        """重力とジャンプで縦の速度を変える。"""
        velocity = self.body.velocity
        vy = max(velocity.y - GRAVITY, -MAX_FALL_SPEED)
        if self.world.controls.jump and self.on_floor:
            vy = JUMP_SPEED
        self.body.velocity = Vec3(velocity.x, vy, velocity.z)

    def on_collide(self, other: Node, contact: Contact) -> None:
        normal = contact.normal
        # 別の面への押し戻しで、すでに動いた分を差し引く
        depth = max(contact.depth - self.pushed.dot(normal), 0)
        velocity = self.body.velocity
        if normal.y > GROUND_NORMAL_Y and velocity.y <= 0:
            # 床: 真上へ押し戻し、縦の速度を 0 にする
            self.push(Vec3.UP * (depth / normal.y))
            self.body.velocity = Vec3(velocity.x, 0, velocity.z)
            self.on_floor = True
        else:
            # 壁や天井: 面に垂直な向きへ押し戻し、面へ向かう速度だけを消す
            self.push(normal * depth)
            self.body.velocity = velocity - normal * min(velocity.dot(normal), 0)

    def push(self, shift: Vec3) -> None:
        """重なりを解消するために動かす。"""
        self.transform = Mat4.from_translation(self.transform.pos + shift)
        self.pushed += shift

    def on_draw(self) -> None:
        self.sphere(Vec3.ZERO, PLAYER_RADIUS, 8)
        facing = Mat4.from_euler(Vec3(0, self.heading, 0))
        self.box(facing * Mat4.from_translation(Vec3(0, 1, -PLAYER_RADIUS)), Vec3(3, 3, 3), 7)

        # 真下の面に丸い影を落とす
        self.shaded(False)
        self.decal(120)
        self.dither(0.5)
        self.elli(FLAT, 11, 11, 0)


class World(Node):
    """ゲーム内の世界。ノードの木の根になる。"""

    def __init__(self) -> None:
        super().__init__()
        self.controls = Controls()
        self.light = Shading(list(pyxel.colors))
        self.light.direction = Vec3(-0.4, -1.0, -0.6)
        self.shading = self.light
        self.start = Vec3.ZERO

        self.player = Player(self, self.start)
        self.build()
        self.add_child(self.player)
        self.eye = Camera()
        self.eye.clear_color = 6
        self.camera = self.eye
        self.follow()

    def build(self) -> None:
        """島と壁を置く。"""
        for top, size in (
            (Vec3(0, 0, 0), Vec3(80, 20, 80)),
            (Vec3(0, 0, -110), Vec3(70, 20, 70)),
            (Vec3(0, 15, -200), Vec3(50, 20, 50)),
            (Vec3(80, 30, -200), Vec3(50, 20, 50)),
            (Vec3(160, 30, -200), Vec3(50, 20, 50)),
        ):
            self.add_child(Block(top, size))
        self.add_child(Block(Vec3(-25, 30, -110), Vec3(10, 30, 50), 4))

    def step(self, controls: Controls) -> None:
        """世界を 1 フレーム進める。"""
        self.controls = controls
        self.update()
        if self.player.transform.pos.y < FALL_LIMIT:
            self.player.respawn(self.start)
        self.follow()

    def follow(self) -> None:
        """プレイヤーとの位置関係を保ってカメラを動かす。"""
        focus = self.player.transform.pos
        self.eye.transform = Mat4.look_at(focus + Vec3(0, 65, 95), focus)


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
