"""SKY CRYSTAL: 浮島を跳び渡り、クリスタルを集めてゴールを目指す 3D アクションゲーム。

矢印キー: 移動  スペースキー: ジャンプ・決定  A・D キー: カメラの回転  P キー: 一時停止
"""

import json
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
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
COYOTE_FRAMES = 6  # 足場を離れた後もジャンプできる猶予
BUFFER_FRAMES = 6  # 着地前に押したジャンプを覚えておく長さ
JUMP_CUT = 0.5  # ジャンプキーを早く離したときに上昇の速さへ掛ける倍率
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

MAX_LIVES = 3

FLAT = Mat4.from_euler(Vec3(-90, 0, 0))  # XY 平面の図形を水平に寝かせる回転


class Se(Enum):
    """効果音の番号。"""

    JUMP = 0
    CRYSTAL = 1
    STOMP = 2
    DAMAGE = 3
    PAD = 4
    CHECKPOINT = 5
    OPEN = 6
    CLEAR = 7
    GAME_OVER = 8


SE_MML = {
    Se.JUMP: "T240 Q100 @1 V60 @GLI1{-900,18} O5 C16",
    Se.CRYSTAL: "T240 Q100 @2 V80 O6 E32 B32 @ENV1{90,24,0} >E8",
    Se.STOMP: "T240 Q100 @3 V100 O4 C32 @1 @GLI1{700,20} O4 C16",
    Se.DAMAGE: "T240 Q100 @1 V90 @GLI1{1200,40} O3 C8",
    Se.PAD: "T240 Q100 @2 V90 @GLI1{-1900,36} O6 C8",
    Se.CHECKPOINT: "T200 Q90 @2 V80 O5 L32 C G >C8",
    Se.OPEN: "T180 Q90 @2 V90 O5 L32 C E G >C E G8",
    Se.CLEAR: "T150 Q90 @2 V100 O5 L16 G G G >C8 <A# >C8 D4",
    Se.GAME_OVER: "T120 Q90 @0 V110 O4 L8 G F# F E4.",
}
SE_CHANNEL = 3

# BGM: 旋律・伴奏・低音の 3 チャンネルをそれぞれ繰り返す
BGM_FIRST_SOUND = 16
BGM_MML = (
    "T132 Q85 @2 V44 O5 L8 E G >C< G A4 G4 F A >C< A G4 E4 D F A F E G >C< G D4 F4 E4 R4",
    "T132 Q50 @1 V22 O4 L8 [C E G E]2 [F A >C< A]1 [C E G E]1 [D F A F]1 [C E G E]1 <[B >D G D<]1 >[C E G E]1",
    "T132 Q90 @0 V80 O2 L4 C G C G F >C< C G D A C G <G> D C G",
)


def setup_sounds() -> None:
    """効果音と BGM を Pyxel のサウンドに登録する。"""
    for se, mml in SE_MML.items():
        pyxel.sounds[se.value].mml(mml)
    for i, mml in enumerate(BGM_MML):
        pyxel.sounds[BGM_FIRST_SOUND + i].mml(mml)


def play_se(se: Se) -> None:
    pyxel.play(SE_CHANNEL, se.value)


def play_bgm() -> None:
    for i in range(len(BGM_MML)):
        pyxel.play(i, BGM_FIRST_SOUND + i, loop=True)


def stop_bgm() -> None:
    for i in range(len(BGM_MML)):
        pyxel.stop(i)


class Controls(NamedTuple):
    """1 フレーム分の操作。"""

    right: int = 0  # 右が 1、左が -1
    forward: int = 0  # 奥が 1、手前が -1
    jump: bool = False  # ジャンプキーを押した瞬間だけ True
    jump_held: bool = False  # ジャンプキーを押している間 True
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
        jump_held=any_btn(pyxel.KEY_SPACE, pyxel.GAMEPAD1_BUTTON_A),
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


Pos = tuple[float, float, float]


class FloorKind(Enum):
    """床の種類。"""

    FIXED = auto()
    MOVING = auto()
    CRUMBLE = auto()
    PAD = auto()


class FloorData(NamedTuple):
    """床 1 つ分のデータ。top は上面の中心、to は動く床の行き先。"""

    top: Pos
    size: Pos
    kind: FloorKind = FloorKind.FIXED
    to: Pos | None = None


@dataclass(frozen=True)
class StageData:
    """1 ステージ分のデータ。floors は進む順に並べる。"""

    name: str
    need: int  # ゴールを開くのに必要なクリスタルの数
    sky: tuple[int, int]  # 空の色 (上、下)
    grass: int  # 島の上面の色
    soil: int  # 島の側面の色
    floors: tuple[FloorData, ...]
    crystals: tuple[Pos, ...]
    goal: Pos
    walls: tuple[FloorData, ...] = ()
    checkpoints: tuple[Pos, ...] = ()
    patrols: tuple[tuple[Pos, Pos], ...] = ()
    chasers: tuple[tuple[Pos, float], ...] = ()  # (持ち場の中心、動ける半径)


STAGES = (
    StageData(
        name="FIRST STEPS",
        need=5,
        sky=(12, 6),
        grass=11,
        soil=4,
        floors=(
            FloorData((0, 0, 0), (80, 20, 80)),
            FloorData((0, 0, -105), (70, 20, 70)),
            FloorData((0, 12, -195), (50, 20, 50)),
            FloorData((80, 24, -195), (50, 20, 50)),
            FloorData((175, 24, -195), (80, 20, 60)),
            FloorData((175, 36, -285), (60, 20, 60)),
            FloorData((90, 48, -285), (50, 20, 50)),
            FloorData((90, 48, -385), (90, 20, 90)),
        ),
        walls=(FloorData((-30, 24, -105), (10, 24, 50)),),
        crystals=(
            (0, 12, -105),
            (20, 12, -120),
            (0, 36, -150),
            (0, 24, -195),
            (80, 36, -195),
            (175, 36, -195),
            (175, 48, -285),
            (90, 72, -335),
        ),
        checkpoints=((175, 24, -215),),
        patrols=(((145, 24, -195), (205, 24, -195)),),
        goal=(90, 48, -400),
    ),
    StageData(
        name="MOVING SKY",
        need=7,
        sky=(2, 14),
        grass=10,
        soil=9,
        floors=(
            FloorData((0, 0, 0), (70, 20, 70)),
            FloorData((0, 0, -75), (36, 8, 36), FloorKind.MOVING, (0, 0, -165)),
            FloorData((0, 0, -235), (70, 20, 60)),
            FloorData((70, 10, -235), (28, 8, 28), FloorKind.CRUMBLE),
            FloorData((120, 20, -235), (28, 8, 28), FloorKind.CRUMBLE),
            FloorData((170, 30, -235), (28, 8, 28), FloorKind.CRUMBLE),
            FloorData((240, 30, -235), (70, 20, 70)),
            FloorData((240, 31, -290), (24, 8, 24), FloorKind.PAD),
            FloorData((240, 90, -360), (70, 20, 70)),
            FloorData((165, 90, -360), (36, 8, 36), FloorKind.MOVING, (85, 110, -360)),
            FloorData((10, 110, -360), (80, 20, 80)),
        ),
        crystals=(
            (0, 12, -25),
            (0, 20, -120),
            (0, 12, -235),
            (70, 24, -235),
            (120, 34, -235),
            (170, 44, -235),
            (240, 42, -235),
            (240, 90, -310),
            (240, 102, -375),
            (125, 120, -360),
        ),
        checkpoints=((0, 0, -220), (240, 90, -345)),
        patrols=(((240, 30, -210), (240, 30, -260)),),
        chasers=(((0, 110, -360), 34),),
        goal=(-10, 110, -360),
    ),
    StageData(
        name="CRYSTAL TOWER",
        need=9,
        sky=(1, 5),
        grass=3,
        soil=13,
        floors=(
            FloorData((0, 0, 0), (70, 20, 70)),
            FloorData((0, 10, -85), (40, 12, 40)),
            FloorData((75, 20, -95), (36, 8, 36), FloorKind.MOVING, (75, 20, -175)),
            FloorData((75, 20, -250), (80, 20, 80)),
            FloorData((75, 21, -305), (24, 8, 24), FloorKind.PAD),
            FloorData((0, 80, -305), (60, 12, 90)),
            FloorData((-60, 92, -305), (28, 8, 28), FloorKind.CRUMBLE),
            FloorData((-60, 104, -250), (28, 8, 28), FloorKind.CRUMBLE),
            FloorData((-60, 116, -195), (28, 8, 28), FloorKind.CRUMBLE),
            FloorData((0, 124, -195), (50, 12, 50)),
            FloorData((0, 125, -240), (24, 8, 24), FloorKind.PAD),
            FloorData((0, 184, -305), (90, 14, 90)),
        ),
        walls=(FloorData((0, 170, -305), (30, 240, 30)),),
        crystals=(
            (0, 22, -85),
            (75, 32, -135),
            (55, 32, -250),
            (95, 32, -250),
            (75, 80, -305),
            (-22, 92, -335),
            (-60, 104, -305),
            (-60, 116, -250),
            (-60, 128, -195),
            (0, 136, -195),
            (0, 185, -250),
            (30, 196, -305),
        ),
        checkpoints=((75, 20, -230), (15, 124, -195)),
        patrols=(((-22, 80, -272), (22, 80, -272)),),
        chasers=(((75, 20, -255), 32), ((0, 184, -305), 38)),
        goal=(0, 184, -330),
    ),
)


class Block(Node):
    """乗ったりぶつかったりできる箱。位置は上面の中心で指定する。"""

    def __init__(self, top: Vec3, size: Vec3, color: int = 11, soil: int | None = None) -> None:
        super().__init__()
        self.size = size
        self.color = color
        self.soil = soil  # None なら全体を color で塗る
        self.transform = Mat4.from_translation(top - Vec3(0, size.y / 2, 0))
        self.collider = Collider(size=size, mass=0)
        self.tags = {"ground"}
        self.delta = Vec3.ZERO  # このフレームで動いた量

    def on_draw(self) -> None:
        if self.soil is None:
            self.box(Mat4.IDENTITY, self.size, self.color)
            return
        # 草の層、土の層、下へ向かって細くなる岩を重ねて浮島に見せる
        w, h, d = self.size
        grass = 5.0
        self.box(Mat4.from_translation(Vec3(0, (h - grass) / 2, 0)), Vec3(w, grass, d), self.color)
        self.box(Mat4.from_translation(Vec3(0, -grass / 2, 0)), Vec3(w - 3, h - grass, d - 3), self.soil)
        for i, scale in enumerate((0.7, 0.4)):
            center = Vec3(0, -h / 2 - 6 - i * 12, 0)
            self.box(Mat4.from_translation(center), Vec3(w * scale, 12, d * scale), self.soil)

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
        play_se(Se.PAD)
        player.world.particles.burst(player.transform.pos, 14, 10)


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
        player.world.particles.burst(self.transform.pos, 10, 12)

    def on_draw(self) -> None:
        tilt = Mat4.from_euler(Vec3(45, 0, 45))
        spin = Mat4.from_euler(Vec3(0, pyxel.frame_count * 3, 0))
        self.box(spin * tilt, Vec3(6, 6, 6), 10)


class Checkpoint(Touchable):
    """落ちたときの復帰地点を更新する旗。"""

    def __init__(self, pos: Vec3) -> None:
        super().__init__(pos + Vec3(0, 8, 0), Collider(size=Vec3(16, 16, 16), mass=0, trigger=True))

    def touch(self, player: "Player", contact: Contact) -> None:
        if player.world.checkpoint is not self:
            player.world.checkpoint = self
            play_se(Se.CHECKPOINT)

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
            play_se(Se.STOMP)
            player.world.freeze = 4
            player.world.particles.burst(self.transform.pos, self.color, 14)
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
        # 左右の足を交互に前へ出す
        step = pyxel.sin(pyxel.frame_count * 12) * 2
        for x, z in ((-3, step), (3, -step)):
            self.box(body * Mat4.from_translation(Vec3(x, 1, z)), Vec3(4, 2, 6), 0)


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
        self.view = PlayerView(self)
        self.add_child(self.view)
        self.respawn(start)

    def respawn(self, floor: Vec3) -> None:
        """足元が floor になる位置で、止まった状態から始める。"""
        self.transform = Mat4.from_translation(floor + Vec3(0, PLAYER_RADIUS, 0))
        self.body.velocity = Vec3.ZERO
        self.on_floor = False
        self.pushed = Vec3.ZERO  # このフレームで押し戻した量
        self.heading = 0.0
        self.ride: Block | None = None  # 乗っている床
        self.coyote = 0
        self.buffer = 0
        self.rising = False  # 自分のジャンプで上昇中か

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
        controls = self.world.controls
        self.coyote = COYOTE_FRAMES if self.on_floor else max(self.coyote - 1, 0)
        self.buffer = BUFFER_FRAMES if controls.jump else max(self.buffer - 1, 0)

        velocity = self.body.velocity
        vy = max(velocity.y - GRAVITY, -MAX_FALL_SPEED)
        if self.buffer > 0 and self.coyote > 0 and self.stun == 0:
            vy = JUMP_SPEED
            self.buffer = 0
            self.coyote = 0
            self.rising = True
            play_se(Se.JUMP)
        elif self.rising and not controls.jump_held:
            # キーを早く離したら低いジャンプにする
            vy *= JUMP_CUT
            self.rising = False
        if vy <= 0:
            self.rising = False
        self.body.velocity = Vec3(velocity.x, vy, velocity.z)

    def launch(self, speed: float) -> None:
        """上向きの速度を与えて床から離す。"""
        velocity = self.body.velocity
        self.body.velocity = Vec3(velocity.x, speed, velocity.z)
        self.on_floor = False
        self.ride = None
        self.coyote = 0
        self.rising = False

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
        self.world.lose_life()
        self.world.shake = 4.0
        play_se(Se.DAMAGE)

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
            if velocity.y < -2.5:
                self.world.particles.burst(self.transform.pos - Vec3(0, 5, 0), 7, 6)
                self.view.squash = 1.0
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
        # 真下の面に丸い影を落とす
        self.shaded(False)
        self.decal(120)
        self.dither(0.5)
        self.elli(FLAT, 11, 11, 0)


class PlayerView(Node):
    """プレイヤーの見た目。動きの計算には影響しない。"""

    def __init__(self, player: Player) -> None:
        super().__init__()
        self.player = player
        self.phase = 0.0  # 足を振る周期の中の位置 (度)
        self.squash = 0.0  # 着地のつぶれ具合 (0 から 1)
        self.outline = 1

    def on_update(self) -> None:
        velocity = self.player.body.velocity
        speed = Vec3(velocity.x, 0, velocity.z).length()
        self.phase += speed * 10
        self.squash *= 0.85

        # 上昇・下降中は縦に伸ばし、着地したら横に広げる
        stretch = min(abs(velocity.y) * 0.05, 0.2) - self.squash * 0.35
        scale = Mat4.from_scale(Vec3(1 - stretch / 2, 1 + stretch, 1 - stretch / 2))
        foot = Mat4.from_translation(Vec3(0, -PLAYER_RADIUS, 0))
        self.transform = foot * scale * Mat4.from_euler(Vec3(0, self.player.heading, 0))

    def on_draw(self) -> None:
        swing = pyxel.sin(self.phase) * 3
        self.sphere(Vec3(0, 5, 0), 4, 8)  # 胴体
        self.sphere(Vec3(0, 11, 0), 4.5, 15)  # 頭
        self.box(Mat4.from_translation(Vec3(0, 14, 0)), Vec3(8, 3, 8), 8)  # 帽子
        for x in (-1.8, 1.8):
            self.box(Mat4.from_translation(Vec3(x, 11.5, -4.3)), Vec3(1.2, 2.4, 0.8), 0)  # 目
        for x, z in ((-2.2, swing), (2.2, -swing)):
            self.box(Mat4.from_translation(Vec3(x, 1, z)), Vec3(3, 2, 5), 1)  # 足
            self.sphere(Vec3(x * 2.3, 5.5, -z * 0.7), 1.5, 15)  # 手


class CameraRig:
    """プレイヤーを後ろから追うカメラ。"""

    def __init__(self, focus: Vec3) -> None:
        self.camera = Camera()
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
        shake = Vec3(pyxel.rndf(-1, 1), pyxel.rndf(-1, 1), 0) * world.shake
        self.camera.transform = Mat4.look_at(eye + shake, self.target + shake)

    def free_ratio(self, world: "World", offset: Vec3) -> float:
        """target から offset の方向へ、遮られずに離れられる割合を返す。"""
        length = offset.length()
        hit = world.raycast(self.target, offset, length, tags={"ground"})
        if hit is None:
            return 1.0
        return max(hit.distance - 4, CAMERA_MIN_DISTANCE) / length


@dataclass
class Particle:
    """粒 1 つ分の状態。"""

    pos: Vec3
    velocity: Vec3
    color: int
    life: int


class Particles(Node):
    """飛び散る粒をまとめて動かし、描く。"""

    def __init__(self) -> None:
        super().__init__()
        self.items: list[Particle] = []

    def burst(self, pos: Vec3, color: int, count: int) -> None:
        """pos から count 個の粒を四方へ飛ばす。"""
        for _ in range(count):
            angle = pyxel.rndf(0, 360)
            speed = pyxel.rndf(0.3, 1.2)
            velocity = Vec3(pyxel.cos(angle) * speed, pyxel.rndf(0.5, 2.0), pyxel.sin(angle) * speed)
            self.items.append(Particle(pos, velocity, color, pyxel.rndi(15, 35)))

    def on_update(self) -> None:
        for item in self.items:
            item.pos += item.velocity
            item.velocity -= Vec3(0, 0.08, 0)
            item.life -= 1
        self.items = [item for item in self.items if item.life > 0]

    def on_draw(self) -> None:
        self.shaded(False)
        for item in self.items:
            size = 0.5 + item.life * 0.06
            self.box(Mat4.from_translation(item.pos), Vec3(size, size, size), item.color)


class World(Node):
    """ゲーム内の世界。ノードの木の根になる。"""

    def __init__(self, stage: StageData, lives: int = MAX_LIVES) -> None:
        super().__init__()
        self.stage = stage
        self.controls = Controls()
        self.light = Shading(list(pyxel.colors))
        self.light.direction = Vec3(-0.4, -1.0, -0.6)
        self.shading = self.light
        self.start = Vec3(*stage.floors[0].top)
        self.lives = lives
        self.crystals = 0
        self.need = stage.need
        self.cleared = False
        self.checkpoint: Checkpoint | None = None
        self.freeze = 0  # 世界を止める残りフレーム数
        self.shake = 0.0  # 画面の揺れの大きさ
        self.particles = Particles()

        self.player = Player(self, self.start)
        self.floors: list[Block] = []
        self.build()
        self.add_child(self.player)
        self.add_child(self.particles)
        self.rig = CameraRig(self.player.transform.pos)
        self.camera = self.rig.camera
        self.rig.update(self)

    def build(self) -> None:
        """ステージのデータから、床、アイテム、敵を作る。"""
        stage = self.stage
        for data in stage.floors:
            floor = self.make_floor(data)
            self.floors.append(floor)
            self.add_child(floor)
        for data in stage.walls:
            self.add_child(Block(Vec3(*data.top), Vec3(*data.size), 13))

        for pos in stage.crystals:
            self.add_child(Crystal(Vec3(*pos)))
        for pos in stage.checkpoints:
            self.add_child(Checkpoint(Vec3(*pos)))
        self.goal = Goal(Vec3(*stage.goal))
        self.add_child(self.goal)

        for a, b in stage.patrols:
            self.add_child(PatrolEnemy(Vec3(*a), Vec3(*b)))
        for home, area in stage.chasers:
            self.add_child(ChaserEnemy(Vec3(*home), area, self.player))

    def make_floor(self, data: FloorData) -> Block:
        top = Vec3(*data.top)
        size = Vec3(*data.size)
        if data.kind is FloorKind.MOVING and data.to is not None:
            return MovingBlock(top, size, Vec3(*data.to))
        if data.kind is FloorKind.CRUMBLE:
            return CrumbleBlock(top, size)
        if data.kind is FloorKind.PAD:
            return JumpPad(top, size)
        return Block(top, size, self.stage.grass, self.stage.soil)

    def step(self, controls: Controls) -> None:
        """世界を 1 フレーム進める。"""
        self.controls = controls
        self.shake *= 0.85
        if self.freeze > 0:
            self.freeze -= 1
        else:
            self.update()
            if self.player.transform.pos.y < FALL_LIMIT:
                self.lose_life()
                self.return_to_checkpoint()
                play_se(Se.DAMAGE)
        self.rig.update(self)

    def lose_life(self) -> None:
        self.lives = max(self.lives - 1, 0)

    def return_to_checkpoint(self) -> None:
        if self.checkpoint is None:
            self.player.respawn(self.start)
        else:
            self.player.respawn(self.checkpoint.transform.pos - Vec3(0, 8, 0))

    def add_crystal(self) -> None:
        self.crystals += 1
        play_se(Se.CRYSTAL)
        if self.crystals >= self.need and not self.goal.opened:
            self.goal.opened = True
            play_se(Se.OPEN)


def draw_text(y: int, text: str, color: int = 7) -> None:
    """縁取りした文字を画面の中央に描く。"""
    x = (WIDTH - len(text) * 4) // 2
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        pyxel.text(x + dx, y + dy, text, 1)
    pyxel.text(x, y, text, color)


def format_time(frames: int) -> str:
    """フレーム数を「分:秒.1/100 秒」の形にする。"""
    seconds, rest = divmod(frames, FPS)
    return f"{seconds // 60}:{seconds % 60:02}.{rest * 100 // FPS:02}"


def record_path() -> Path:
    return Path(pyxel.user_data_dir("sky_crystal", "sky_crystal")) / "record.json"


def load_record() -> int | None:
    """最短記録 (フレーム数) を読む。なければ None を返す。"""
    try:
        frames = json.loads(record_path().read_text(encoding="utf-8"))["best"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return frames if isinstance(frames, int) else None


def save_record(frames: int) -> None:
    try:
        record_path().write_text(json.dumps({"best": frames}), encoding="utf-8")
    except OSError:
        pass  # 保存できなくてもゲームは続ける


def decided() -> bool:
    """決定の操作をしたか。"""
    return any_btnp(pyxel.KEY_SPACE, pyxel.KEY_RETURN, pyxel.GAMEPAD1_BUTTON_A)


def draw_sky(top: int, bottom: int, yaw: float) -> None:
    """2 色の空と、カメラの向きに合わせて流れる雲を描く。"""
    pyxel.cls(top)
    bands = 8
    for i in range(bands):
        pyxel.dither((i + 1) / bands)
        pyxel.rect(0, 40 + i * 12, WIDTH, 12, bottom)
    pyxel.dither(1)
    pyxel.rect(0, 40 + bands * 12, WIDTH, HEIGHT, bottom)

    span = WIDTH + 80
    for i in range(6):
        x = (i * 67 + yaw * 3) % span - 40
        y = 24 + i * 29 % 70
        pyxel.dither(0.5)
        for dx, r in ((-12, 6), (0, 9), (12, 7)):
            pyxel.circ(x + dx, y, r, 7)
    pyxel.dither(1)


class Scene:
    """場面の基底クラス。update は次のフレームの場面を返す。"""

    def update(self) -> "Scene":
        return self

    def draw(self) -> None:
        """場面を描く。"""


class TitleScene(Scene):
    """タイトル画面。"""

    def __init__(self) -> None:
        self.world = World(STAGES[0])
        self.best = load_record()
        stop_bgm()

    def update(self) -> Scene:
        if decided():
            return PlayScene()
        # 背景として、操作なしの世界をゆっくり回して見せる
        self.world.rig.yaw += 0.3
        self.world.step(Controls())
        return self

    def draw(self) -> None:
        draw_sky(*self.world.stage.sky, self.world.rig.yaw)
        self.world.draw(0, 0, WIDTH, HEIGHT)
        draw_text(50, "S K Y   C R Y S T A L", 10)
        if self.best is not None:
            draw_text(66, f"BEST {format_time(self.best)}")
        if pyxel.frame_count % 60 < 40:
            draw_text(130, "PRESS SPACE TO START")
        draw_text(150, "ARROWS: MOVE  SPACE: JUMP")
        draw_text(160, "A/D: CAMERA  P: PAUSE")


class PlayScene(Scene):
    """ゲーム本編。"""

    def __init__(self, stage_index: int = 0, lives: int = MAX_LIVES, frames: int = 0) -> None:
        self.stage_index = stage_index
        self.world = World(STAGES[stage_index], lives)
        self.stage_start = frames
        self.frames = frames
        self.paused = False
        play_bgm()

    def update(self) -> Scene:
        if any_btnp(pyxel.KEY_P, pyxel.GAMEPAD1_BUTTON_START):
            self.paused = not self.paused
        if self.paused:
            return self
        self.frames += 1
        self.world.step(read_controls())
        if self.world.cleared:
            if self.stage_index + 1 < len(STAGES):
                return StageClearScene(self)
            return ClearScene(self.frames)
        if self.world.lives == 0:
            return GameOverScene(self)
        return self

    def draw(self) -> None:
        draw_sky(*self.world.stage.sky, self.world.rig.yaw)
        self.world.draw(0, 0, WIDTH, HEIGHT)
        pyxel.rect(0, 0, WIDTH, 11, 1)
        pyxel.text(4, 3, "LIFE", 7)
        for i in range(self.world.lives):
            pyxel.rect(24 + i * 7, 3, 5, 5, 8)
        color = 10 if self.world.goal.opened else 7
        pyxel.text(100, 3, f"CRYSTAL {self.world.crystals}/{self.world.need}", color)
        pyxel.text(220, 3, format_time(self.frames), 7)
        if self.frames - self.stage_start < FPS * 2:
            draw_text(60, f"STAGE {self.stage_index + 1}  {self.world.stage.name}")
        if self.paused:
            draw_text(90, "PAUSE")


class StageClearScene(Scene):
    """ステージの合間の画面。ライフを 1 つ回復して次へ進む。"""

    def __init__(self, play: PlayScene) -> None:
        self.play = play
        stop_bgm()
        play_se(Se.CLEAR)

    def update(self) -> Scene:
        if decided():
            lives = min(self.play.world.lives + 1, MAX_LIVES)
            return PlayScene(self.play.stage_index + 1, lives, self.play.frames)
        return self

    def draw(self) -> None:
        self.play.draw()
        draw_text(80, "STAGE CLEAR!", 10)
        draw_text(100, "PRESS SPACE FOR NEXT STAGE")


class GameOverScene(Scene):
    """ゲームオーバー画面。"""

    def __init__(self, play: PlayScene) -> None:
        self.play = play
        self.wait = 30  # 直前のジャンプ操作で飛ばさないための待ち時間
        stop_bgm()
        play_se(Se.GAME_OVER)

    def update(self) -> Scene:
        self.wait = max(self.wait - 1, 0)
        if self.wait == 0 and decided():
            return TitleScene()
        return self

    def draw(self) -> None:
        self.play.draw()
        draw_text(80, "GAME OVER", 8)
        draw_text(100, "PRESS SPACE")


class ClearScene(Scene):
    """全ステージを終えた画面。最短記録なら保存する。"""

    def __init__(self, frames: int) -> None:
        best = load_record()
        self.frames = frames
        self.new_record = best is None or frames < best
        if self.new_record:
            save_record(frames)
        stop_bgm()
        play_se(Se.CLEAR)

    def update(self) -> Scene:
        return TitleScene() if decided() else self

    def draw(self) -> None:
        pyxel.cls(1)
        draw_text(60, "CONGRATULATIONS!", 10)
        draw_text(85, f"TIME {format_time(self.frames)}")
        if self.new_record:
            draw_text(97, "NEW RECORD!", 14)
        draw_text(130, "PRESS SPACE")


class App:
    def __init__(self) -> None:
        pyxel.init(WIDTH, HEIGHT, title="SKY CRYSTAL", fps=FPS)
        setup_sounds()
        self.scene: Scene = TitleScene()
        pyxel.run(self.update, self.draw)

    def update(self) -> None:
        self.scene = self.scene.update()

    def draw(self) -> None:
        self.scene.draw()


if __name__ == "__main__":
    App()
