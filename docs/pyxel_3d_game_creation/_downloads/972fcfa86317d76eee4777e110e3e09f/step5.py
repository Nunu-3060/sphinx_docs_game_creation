"""ステップ 5: 巡回する敵と追跡する敵を加える。

矢印キー: 移動  スペースキー: ジャンプ  A・D キー: カメラの回転
"""

from enum import Enum, auto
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
STOMP_SPEED = 2.8
KNOCKBACK_SPEED = 2.0
INVINCIBLE_FRAMES = 90
STUN_FRAMES = 20

# カメラ
CAMERA_DISTANCE = 95.0
CAMERA_HEIGHT = 65.0
CAMERA_MIN_DISTANCE = 30.0
CAMERA_FOLLOW = 0.12
CAMERA_TURN_SPEED = 2.0

# 仕掛け
CRUMBLE_FRAMES = 45
CRUMBLE_RETURN_FRAMES = 180
PAD_SPEED = 5.4

# 敵
PATROL_SPEED = 0.5
CHASE_SPEED = 1.0
SIGHT_DISTANCE = 75.0
SIGHT_COS = 0.5  # 視野の半分の角度 (60 度) の余弦
DEFEAT_FRAMES = 30

FLAT = Mat4.from_euler(Vec3(-90, 0, 0))  # XY 平面の図形を水平に寝かせる回転


class Controls(NamedTuple):
    """1 フレーム分の操作。"""

    right: int = 0  # 右が 1、左が -1
    forward: int = 0  # 奥が 1、手前が -1
    jump: bool = False  # ジャンプキーを押した瞬間だけ True
    turn: int = 0  # カメラを右へ回すとき 1、左へ回すとき -1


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
    turn_right = any_btn(pyxel.KEY_D, pyxel.GAMEPAD1_BUTTON_Y)
    turn_left = any_btn(pyxel.KEY_A, pyxel.GAMEPAD1_BUTTON_X)
    return Controls(
        right=right - left,
        forward=up - down,
        jump=any_btnp(pyxel.KEY_SPACE, pyxel.GAMEPAD1_BUTTON_A),
        turn=turn_right - turn_left,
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
        self.delta = Vec3.ZERO  # このフレームで動いた量

    def on_draw(self) -> None:
        self.box(Mat4.IDENTITY, self.size, self.color)

    def on_step(self, player: "Player") -> None:
        """プレイヤーが上に乗っている間、毎フレーム呼ばれる。"""


class MovingBlock(Block):
    """2 点の間を往復する床。"""

    def __init__(self, top: Vec3, size: Vec3, to: Vec3) -> None:
        super().__init__(top, size, 12)
        self.start = self.transform.pos
        self.end = self.start + (to - top)
        self.frame = 0

    def on_update(self) -> None:
        self.frame += 1
        t = (1 - pyxel.cos(self.frame * 1.2)) / 2
        pos = self.start.lerp(self.end, t)
        self.delta = pos - self.transform.pos
        self.transform = Mat4.from_translation(pos)


class CrumbleBlock(Block):
    """乗ってからしばらくすると消え、時間がたつと戻る床。"""

    def __init__(self, top: Vec3, size: Vec3) -> None:
        super().__init__(top, size, 15)
        self.solid = self.collider
        self.timer = 0  # 0 なら待機中

    def on_step(self, player: "Player") -> None:
        if self.timer == 0:
            self.timer = 1

    def on_update(self) -> None:
        if self.timer == 0:
            return
        self.timer += 1
        if self.timer == CRUMBLE_FRAMES:
            self.visible = False
            self.collider = None
        elif self.timer >= CRUMBLE_FRAMES + CRUMBLE_RETURN_FRAMES:
            self.timer = 0
            self.visible = True
            self.collider = self.solid

    def on_draw(self) -> None:
        shake = pyxel.sin(self.timer * 90) * 0.8
        self.box(Mat4.from_translation(Vec3(shake, 0, 0)), self.size, self.color)


class JumpPad(Block):
    """乗ると高く跳ね上げる台。"""

    def __init__(self, top: Vec3, size: Vec3) -> None:
        super().__init__(top, size, 14)

    def on_step(self, player: "Player") -> None:
        player.launch(PAD_SPEED)


class Touchable(Node):
    """プレイヤーが触れると touch が呼ばれるもの。"""

    def __init__(self, pos: Vec3, collider: Collider) -> None:
        super().__init__()
        self.transform = Mat4.from_translation(pos)
        self.collider = collider

    def touch(self, player: "Player", contact: Contact) -> None:
        """触れている間、毎フレーム呼ばれる。"""


class Crystal(Touchable):
    """集めるアイテム。"""

    def __init__(self, pos: Vec3) -> None:
        super().__init__(pos, Collider(radius=6, mass=0, trigger=True))

    def touch(self, player: "Player", contact: Contact) -> None:
        self.active = False
        self.visible = False
        player.world.add_crystal()

    def on_draw(self) -> None:
        tilt = Mat4.from_euler(Vec3(45, 0, 45))
        spin = Mat4.from_euler(Vec3(0, pyxel.frame_count * 3, 0))
        self.box(spin * tilt, Vec3(6, 6, 6), 10)


class Checkpoint(Touchable):
    """落ちたときの復帰地点を更新する旗。"""

    def __init__(self, pos: Vec3) -> None:
        super().__init__(pos + Vec3(0, 8, 0), Collider(size=Vec3(16, 16, 16), mass=0, trigger=True))

    def touch(self, player: "Player", contact: Contact) -> None:
        player.world.checkpoint = self

    def on_draw(self) -> None:
        world = self.parent
        reached = isinstance(world, World) and world.checkpoint is self
        self.box(Mat4.from_translation(Vec3(0, 2, 0)), Vec3(1.5, 20, 1.5), 7)
        self.box(Mat4.from_translation(Vec3(5, 9, 0)), Vec3(9, 6, 1), 8 if reached else 13)


class Goal(Touchable):
    """クリスタルを必要な数だけ集めると開く門。"""

    def __init__(self, pos: Vec3) -> None:
        super().__init__(pos + Vec3(0, 12, 0), Collider(size=Vec3(18, 24, 8), mass=0, trigger=True))
        self.opened = False

    def touch(self, player: "Player", contact: Contact) -> None:
        if self.opened:
            player.world.cleared = True

    def on_draw(self) -> None:
        color = 10 if self.opened else 13
        for x in (-12, 12):
            self.box(Mat4.from_translation(Vec3(x, 0, 0)), Vec3(4, 24, 4), color)
        self.box(Mat4.from_translation(Vec3(0, 14, 0)), Vec3(28, 4, 4), color)
        if self.opened:
            self.shaded(False)
            self.dither(0.5)
            self.box(Mat4.IDENTITY, Vec3(20, 24, 1), 7 if pyxel.frame_count % 16 < 8 else 10)


class EnemyState(Enum):
    """敵の状態。"""

    WALK = auto()
    CHASE = auto()
    RETURN = auto()
    DEFEATED = auto()


class Enemy(Touchable):
    """敵に共通する処理。位置は足元の中心で指定する。"""

    def __init__(self, pos: Vec3, color: int) -> None:
        super().__init__(pos + Vec3(0, 6, 0), Collider(radius=6, mass=0, trigger=True))
        self.color = color
        self.state = EnemyState.WALK
        self.heading = 0.0
        self.timer = 0

    def touch(self, player: "Player", contact: Contact) -> None:
        if self.state is EnemyState.DEFEATED:
            return
        falling = player.body.velocity.y < 0
        if falling and contact.normal.y > GROUND_NORMAL_Y:
            self.state = EnemyState.DEFEATED
            player.launch(STOMP_SPEED)
        else:
            player.damage(self.transform.pos)

    def on_update(self) -> None:
        if self.state is EnemyState.DEFEATED:
            self.timer += 1
            if self.timer >= DEFEAT_FRAMES:
                self.active = False
                self.visible = False
        else:
            self.think()

    def think(self) -> None:
        """状態に応じて動く。種類ごとに上書きする。"""

    def move_to(self, target: Vec3, speed: float) -> bool:
        """target へ水平に近づく。着いたら True を返す。"""
        pos = self.transform.pos
        diff = Vec3(target.x - pos.x, 0, target.z - pos.z)
        if diff.length() <= speed:
            return True
        self.heading = turn_toward(self.heading, heading_of(diff), 0.15)
        self.transform = Mat4.from_translation(pos + diff.normalize() * speed)
        return False

    def on_draw(self) -> None:
        # 倒されたら平らにつぶす
        height = 0.25 if self.state is EnemyState.DEFEATED else 1.0
        base = Mat4.from_translation(Vec3(0, -6, 0)) * Mat4.from_scale(Vec3(1, height, 1))
        body = base * Mat4.from_euler(Vec3(0, self.heading, 0))
        self.box(body * Mat4.from_translation(Vec3(0, 6, 0)), Vec3(11, 10, 11), self.color)
        for x in (-3, 3):
            self.box(body * Mat4.from_translation(Vec3(x, 8, -5.5)), Vec3(2, 3, 1), 7)


class PatrolEnemy(Enemy):
    """2 点の間を往復する敵。"""

    def __init__(self, a: Vec3, b: Vec3) -> None:
        super().__init__(a, 2)
        self.target = b
        self.next_target = a

    def think(self) -> None:
        if self.move_to(self.target, PATROL_SPEED):
            self.target, self.next_target = self.next_target, self.target


class ChaserEnemy(Enemy):
    """プレイヤーを見つけると追いかけ、見失うと持ち場へ戻る敵。"""

    def __init__(self, home: Vec3, area: float, player: "Player") -> None:
        super().__init__(home, 9)
        self.home = home
        self.area = area
        self.player = player

    def think(self) -> None:
        if self.state is EnemyState.WALK:
            self.heading += 1.5
            if self.can_see_player():
                self.state = EnemyState.CHASE
        elif self.state is EnemyState.CHASE:
            if self.player_in_area():
                self.move_to(self.player.transform.pos, CHASE_SPEED)
            else:
                self.state = EnemyState.RETURN
        elif self.state is EnemyState.RETURN:
            if self.can_see_player():
                self.state = EnemyState.CHASE
            elif self.move_to(self.home, PATROL_SPEED):
                self.state = EnemyState.WALK

    def player_in_area(self) -> bool:
        """プレイヤーが持ち場の中にいるか。高さが違いすぎるときも外とみなす。"""
        diff = self.player.transform.pos - self.home
        return Vec3(diff.x, 0, diff.z).length() <= self.area and abs(diff.y) < 45

    def can_see_player(self) -> bool:
        """距離、向き、遮蔽物の順に調べる。"""
        diff = self.player.transform.pos - self.transform.pos
        if not self.player_in_area() or diff.length() > SIGHT_DISTANCE:
            return False
        front = Vec3(-pyxel.sin(self.heading), 0, -pyxel.cos(self.heading))
        if front.dot(diff.normalize()) < SIGHT_COS:
            return False
        world = self.parent
        return world is None or world.raycast(self.transform.pos, diff, diff.length(), tags={"ground"}) is None


class Player(Node):
    """プレイヤー。"""

    def __init__(self, world: "World", start: Vec3) -> None:
        super().__init__()
        self.world = world
        # 重力と減衰は自分で計算するので 0 にする
        self.body = Collider(radius=PLAYER_RADIUS, mass=1, gravity=0, linear_damp=0, angular_damp=0)
        self.collider = self.body
        self.invincible = 0  # 残りの無敵時間
        self.stun = 0  # 操作を受け付けない残り時間
        self.respawn(start)

    def respawn(self, floor: Vec3) -> None:
        """足元が floor になる位置で、止まった状態から始める。"""
        self.transform = Mat4.from_translation(floor + Vec3(0, PLAYER_RADIUS, 0))
        self.body.velocity = Vec3.ZERO
        self.on_floor = False
        self.pushed = Vec3.ZERO  # このフレームで押し戻した量
        self.heading = 0.0
        self.ride: Block | None = None  # 乗っている床

    def on_update(self) -> None:
        if self.ride is not None:
            # 乗っている床が動いた分だけ一緒に動く
            self.transform = Mat4.from_translation(self.transform.pos + self.ride.delta)
        self.invincible = max(self.invincible - 1, 0)
        self.stun = max(self.stun - 1, 0)
        self.visible = self.invincible % 8 < 4
        self.run()
        self.jump_and_fall()

        # 接地の情報は、この後の on_collide で改めて設定する
        self.on_floor = False
        self.pushed = Vec3.ZERO
        self.ride = None

    def run(self) -> None:
        """入力の向きへ水平に加速する。"""
        if self.stun > 0:
            return
        controls = self.world.controls
        rig = self.world.rig
        direction = (rig.right * controls.right + rig.forward * controls.forward).normalize()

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

    def launch(self, speed: float) -> None:
        """上向きの速度を与えて床から離す。"""
        velocity = self.body.velocity
        self.body.velocity = Vec3(velocity.x, speed, velocity.z)
        self.on_floor = False
        self.ride = None

    def damage(self, source: Vec3) -> None:
        """source から遠ざかる向きに飛ばされる。無敵時間中は何も起きない。"""
        if self.invincible > 0:
            return
        away = self.transform.pos - source
        direction = Vec3(away.x, 0, away.z).normalize()
        self.body.velocity = direction * KNOCKBACK_SPEED
        self.launch(KNOCKBACK_SPEED)
        self.invincible = INVINCIBLE_FRAMES
        self.stun = STUN_FRAMES

    def on_collide(self, other: Node, contact: Contact) -> None:
        if isinstance(other, Touchable):
            if other.active:
                other.touch(self, contact)
            return
        normal = contact.normal
        # 別の面への押し戻しで、すでに動いた分を差し引く
        depth = max(contact.depth - self.pushed.dot(normal), 0)
        velocity = self.body.velocity
        if normal.y > GROUND_NORMAL_Y and velocity.y <= 0 and isinstance(other, Block):
            # 床: 真上へ押し戻し、縦の速度を 0 にする
            self.push(Vec3.UP * (depth / normal.y))
            self.body.velocity = Vec3(velocity.x, 0, velocity.z)
            self.on_floor = True
            self.ride = other
            other.on_step(self)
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


class CameraRig:
    """プレイヤーを後ろから追うカメラ。"""

    def __init__(self, focus: Vec3) -> None:
        self.camera = Camera()
        self.camera.clear_color = 6
        self.camera.near = 2
        self.camera.far = 2000
        self.yaw = 0.0
        self.target = focus
        self.distance = 1.0  # 遮蔽物がないときの距離に対する割合

    @property
    def right(self) -> Vec3:
        """画面の右に当たる水平な向き。"""
        return Vec3(pyxel.cos(self.yaw), 0, -pyxel.sin(self.yaw))

    @property
    def forward(self) -> Vec3:
        """画面の奥に当たる水平な向き。"""
        return Vec3(-pyxel.sin(self.yaw), 0, -pyxel.cos(self.yaw))

    def update(self, world: "World") -> None:
        focus = world.player.transform.pos
        self.yaw -= world.controls.turn * CAMERA_TURN_SPEED
        self.target += (focus - self.target) * CAMERA_FOLLOW

        offset = Vec3.UP * CAMERA_HEIGHT - self.forward * CAMERA_DISTANCE
        limit = self.free_ratio(world, offset)
        # 遮られたらすぐ近づき、開けたらゆっくり離れる
        self.distance = min(limit, self.distance + 0.02)
        eye = self.target + offset * self.distance
        self.camera.transform = Mat4.look_at(eye, self.target)

    def free_ratio(self, world: "World", offset: Vec3) -> float:
        """target から offset の方向へ、遮られずに離れられる割合を返す。"""
        length = offset.length()
        hit = world.raycast(self.target, offset, length, tags={"ground"})
        if hit is None:
            return 1.0
        return max(hit.distance - 4, CAMERA_MIN_DISTANCE) / length


class World(Node):
    """ゲーム内の世界。ノードの木の根になる。"""

    def __init__(self) -> None:
        super().__init__()
        self.controls = Controls()
        self.light = Shading(list(pyxel.colors))
        self.light.direction = Vec3(-0.4, -1.0, -0.6)
        self.shading = self.light
        self.start = Vec3.ZERO
        self.crystals = 0
        self.need = 4
        self.cleared = False
        self.checkpoint: Checkpoint | None = None

        self.player = Player(self, self.start)
        self.build()
        self.add_child(self.player)
        self.rig = CameraRig(self.player.transform.pos)
        self.camera = self.rig.camera
        self.rig.update(self)

    def build(self) -> None:
        """島、仕掛け、アイテムを置く。"""
        self.add_child(Block(Vec3(0, 0, 0), Vec3(80, 20, 80)))
        self.add_child(MovingBlock(Vec3(0, 0, -75), Vec3(36, 8, 36), Vec3(0, 0, -165)))
        self.add_child(Block(Vec3(0, 0, -235), Vec3(80, 20, 70)))
        self.add_child(CrumbleBlock(Vec3(75, 10, -235), Vec3(28, 8, 28)))
        self.add_child(CrumbleBlock(Vec3(125, 20, -235), Vec3(28, 8, 28)))
        self.add_child(Block(Vec3(195, 20, -235), Vec3(70, 20, 70)))
        self.add_child(JumpPad(Vec3(195, 21, -290), Vec3(24, 8, 24)))
        self.add_child(Block(Vec3(195, 80, -365), Vec3(90, 20, 90)))

        for pos in (
            Vec3(0, 20, -120),
            Vec3(20, 12, -235),
            Vec3(75, 24, -235),
            Vec3(125, 34, -235),
            Vec3(195, 90, -310),
        ):
            self.add_child(Crystal(pos))
        self.add_child(Checkpoint(Vec3(0, 0, -215)))
        self.add_child(Checkpoint(Vec3(195, 20, -215)))
        self.goal = Goal(Vec3(195, 80, -385))
        self.add_child(self.goal)
        self.add_child(PatrolEnemy(Vec3(-25, 0, -250), Vec3(25, 0, -250)))
        self.add_child(ChaserEnemy(Vec3(195, 80, -365), 38, self.player))

    def step(self, controls: Controls) -> None:
        """世界を 1 フレーム進める。"""
        self.controls = controls
        self.update()
        if self.player.transform.pos.y < FALL_LIMIT:
            self.return_to_checkpoint()
        self.rig.update(self)

    def return_to_checkpoint(self) -> None:
        if self.checkpoint is None:
            self.player.respawn(self.start)
        else:
            self.player.respawn(self.checkpoint.transform.pos - Vec3(0, 8, 0))

    def add_crystal(self) -> None:
        self.crystals += 1
        if self.crystals >= self.need:
            self.goal.opened = True


class App:
    def __init__(self) -> None:
        pyxel.init(WIDTH, HEIGHT, title="SKY CRYSTAL", fps=FPS)
        self.world = World()
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        self.world.step(read_controls())

    def draw(self) -> None:
        self.world.draw(0, 0, WIDTH, HEIGHT)
        pyxel.text(4, 4, f"CRYSTAL {self.world.crystals}/{self.world.need}", 1)
        if self.world.cleared:
            pyxel.text(WIDTH // 2 - 12, 40, "CLEAR!", 1)


if __name__ == "__main__":
    App()
