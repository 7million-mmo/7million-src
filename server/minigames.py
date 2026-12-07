"""Minigame state, lifecycle state machine, and per-game logic for the
dev game server.

Lifecycle state machine
-----------------------

    CHOOSING ──► INFO_SCREEN ──► INITIALIZING ──► PLAYING ──► FINISHED
        │            │                │              │ ▲
        │            │                │              ▼ │
        │            │                │           PAUSED  (e.g. lifesaver)
        └────────────┴────────────────┴────────►  ABORTED

Transitions are driven by client acks (``miniGameInfoScreenAckMsg``,
``miniGameInitAckMsg``, ``miniGameStageAckMsg``) and by server timers /
move handlers. See :class:`GameState` and :func:`_transition`.

Win condition: any minigame ending with ``score >= victory_score`` is a
``GR_Victory``; running the timer down with less score is ``GR_Defeat``;
``miniGameAbortMsg`` is ``GR_Cancel``.
"""

from __future__ import annotations

import asyncio
import enum
import logging
import random
import time
from dataclasses import dataclass, field
from typing import Awaitable, Callable, Optional

from client.libs.network import Protocol as P
from client.libs.network.ProtocolDatatypes import (
    Array,
    ArrayVL,
    Boolean as _B,
    Byte as _Byte,
    Float as _F,
    Int as _Int,
    Long,
    MD5,
    Short as _Short,
    SignedByte as _SByte,
)


# ---------------------------------------------------------------------------
# Lifecycle state machine
# ---------------------------------------------------------------------------

class GameState(enum.IntEnum):
    """Lifecycle states for a server-side minigame session."""

    CHOOSING      = 0   # /command_example or chooseMinigameRequestMsg seen
    INFO_SCREEN   = 1   # *InfoScreenMsg sent, waiting for InfoScreenAckMsg
    INITIALIZING  = 2   # *InitMsg sent, waiting for InitAckMsg
    PLAYING       = 3   # timer ticking, accepting moves
    PAUSED        = 4   # life-saver / story interrupt
    FINISHED      = 5   # miniGameResultMsg sent
    ABORTED       = 6   # client miniGameAbortMsg


# Allowed transitions. Anything not listed raises a warning (and is dropped).
_ALLOWED_TRANSITIONS: dict[GameState, set[GameState]] = {
    GameState.CHOOSING:     {GameState.INFO_SCREEN, GameState.ABORTED},
    GameState.INFO_SCREEN:  {GameState.INITIALIZING, GameState.ABORTED},
    GameState.INITIALIZING: {GameState.PLAYING, GameState.ABORTED},
    # PLAYING -> INITIALIZING is the multi-stage path (server regenerates
    # the board and re-sends *InitMsg* after a stage-complete ack).
    GameState.PLAYING:      {GameState.INITIALIZING, GameState.PAUSED,
                             GameState.FINISHED, GameState.ABORTED},
    GameState.PAUSED:       {GameState.PLAYING, GameState.FINISHED, GameState.ABORTED},
    GameState.FINISHED:     set(),
    GameState.ABORTED:      set(),
}


# ---------------------------------------------------------------------------
# Per-game tunables
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class _GameTuning:
    duration_s:     int = 60
    width:          int = 6
    height:         int = 6
    num_types:      int = 5
    blocker_id:     int = 9
    skill:          int = 1
    victory_score:  int = 1000        # GR_Victory threshold
    score_per_tile: int = 10          # CodeCracker per-cleared-tile reward
    chain_bonus:    int = 25          # extra per cascade beyond the first
    move_score:     int = 30          # generic per-move reward
    alarm_per_move: float = 0.02      # +2% alarm per move (caps at 1.0)
    # Per-game InfoScreen fields (see client *MsgHandler signatures).
    num_digits:     int = 3           # CodeCracker: number of code digits/stages
    score_per_digit:int = 200         # CodeCracker: reward per digit cleared
    has_blockers:   bool = False      # CodeCracker: hasBlockingStones flag
    num_pins:       int = 4           # LockCracker
    num_locks:      int = 1           # LockCracker
    cells_for_remove: int = 3         # LockCracker: numCellsNeededForRemove
    board_type:     int = 1           # SecurityHacker: which board layout (1..6)
    num_security_layers: int = 3      # SecurityHacker: numStages
    num_stages:     int = 3           # InterfaceHacker / Electricity
    score_per_stage:int = 200         # InterfaceHacker
    flow_start_time:int = 0           # Electricity (Byte: ticks before flow starts)
    pause_duration: int = 1000        # Electricity (Short, ms)
    flow_duration:  int = 5000        # Electricity (Short, ms)
    num_fuses:      int = 0           # Electricity


_TUNING: dict[int, _GameTuning] = {
    # CodeCracker: 8x8 board, 5 stone types, 3 stages.
    P.MC_CodeCracker:     _GameTuning(width=8, height=8, num_types=5,
                                      num_digits=3, score_per_digit=200),
    # LockCracker: client config defines a 15x10 board (LockCrackerCell defaults).
    P.MC_LockCracker:     _GameTuning(width=15, height=10, num_types=4,
                                      num_pins=4, num_locks=1,
                                      cells_for_remove=3, victory_score=600),
    # SecurityHacker: layout determined by board_type. Type 2 = 6x6 with
    # 2x3 groups (matches the width/height/num_types tuning below).
    P.MC_SecurityHacker:  _GameTuning(width=6, height=6, num_types=6,
                                      board_type=2, num_security_layers=3,
                                      victory_score=800),
    P.MC_InterfaceHacker: _GameTuning(width=8, height=6, num_types=6,
                                      num_stages=3, score_per_stage=200,
                                      victory_score=900),
    P.MC_Electricity:     _GameTuning(width=6, height=6, num_types=4,
                                      num_stages=3, flow_start_time=0,
                                      pause_duration=1000, flow_duration=5000,
                                      num_fuses=0,
                                      duration_s=90, victory_score=700),
}


def _tuning_for(game_type: int) -> _GameTuning:
    return _TUNING.get(int(game_type), _GameTuning())


# ---------------------------------------------------------------------------
# Active game record
# ---------------------------------------------------------------------------

@dataclass
class ActiveGame:
    avatar_oid:    int
    game_type:     int
    tuning:        _GameTuning = field(default_factory=_GameTuning)
    state:         GameState = GameState.CHOOSING
    duration_s:    int = 60
    time_left_s:   int = 60
    started_at:    float = field(default_factory=time.time)
    score:         int = 0
    alarm:         float = 0.0
    stage:         int = 0
    timer_task:    Optional[asyncio.Task] = None
    board:         list = field(default_factory=list)        # row-major ints
    pending_stage_ack: bool = False                          # await client stage ack

    # --- LockCracker state ---
    lc_pins:          list = field(default_factory=list)     # regular pin cell indices
    lc_security_pins: list = field(default_factory=list)     # penalty pin cell indices

    # --- SecurityHacker state ---
    sh_solution:      list = field(default_factory=list)     # complete solved board
    sh_chooser:       list = field(default_factory=list)     # remaining stones (counts per type)

    # --- InterfaceHacker state ---
    ih_groups:        dict = field(default_factory=dict)     # groupID -> list[cell_idx]
    ih_next_group:    int = 1
    ih_current_type:  int = 1                                # color of current falling piece
    ih_next_type:     int = 1
    ih_start_x:       int = 0

    # --- Electricity state ---
    el_cells:         list = field(default_factory=list)     # live cellCodes
    el_start_idx:     int = 0
    el_end_idx:       int = 0
    el_flow_pulse:    int = 0                                # bumps each new flow walk

    # --- match context (server/agreements.py duels) ---
    match_type:       int = 0                                # P.MT_Normal / P.MT_Duel (info screen)
    duel:             Optional[object] = None                # agreements.Agreement when duelling
    delta_skill:      int = 0                                # skill points granted by finish()

    # Backwards-compatible properties for code that reads the legacy flags.
    @property
    def info_acked(self) -> bool: return self.state.value >= GameState.INITIALIZING
    @property
    def init_acked(self) -> bool: return self.state.value >= GameState.PLAYING

    # The legacy ack handlers in game_server.py also assign to these; absorb
    # the assignment without breaking the new state machine.
    @info_acked.setter
    def info_acked(self, _v: bool) -> None: pass
    @init_acked.setter
    def init_acked(self, _v: bool) -> None: pass


ACTIVE_GAMES: dict[int, ActiveGame] = {}


def get_active(avatar_oid: int | None) -> Optional[ActiveGame]:
    if avatar_oid is None:
        return None
    return ACTIVE_GAMES.get(int(avatar_oid))


def _md5_of_board(board: list[int], width: int = 0, height: int = 0) -> MD5:
    """Hash the board exactly the way the client's ``Grid.getMd5`` does — by
    concatenating ``chr(stoneType)`` for every cell in storage order.

    Server boards are stored in the same orientation as the client's grid
    (see ``_cc_to_wire`` for the wire-side rotation), so a flat byte hash
    suffices. ``width``/``height`` are accepted for backwards compatibility
    but are unused.
    """
    return MD5(bytes(b & 0xFF for b in board))


# ---------------------------------------------------------------------------
# LockCracker helpers
# ---------------------------------------------------------------------------

def _md5_of_lockcracker(board: list[int],
                        pins: list[int],
                        security_pins: list[int]) -> MD5:
    """Match ``LockCracker.getMd5``::

        array  = ''.join(chr(0 if c is None else c.stoneType) for c in grid)
        pins   = ''.join(chr(p.cellIndex) for p in regularPins)
        sec    = ''.join(chr(p.cellIndex) for p in securityPins)
        MD5(array + pins + sec)

    Pin order matches the order the client iterates ``self.boardPins``
    which is grid storage order. We sort to guarantee the same.
    """
    grid_bytes = bytes(b & 0xFF for b in board)
    pin_bytes = bytes(i & 0xFF for i in sorted(pins))
    sec_bytes = bytes(i & 0xFF for i in sorted(security_pins))
    return MD5(grid_bytes + pin_bytes + sec_bytes)


def _lc_make_board(width: int, height: int, num_types: int) -> list[int]:
    """Random LockCracker board — every cell filled with a random colour."""
    return [random.randint(1, num_types) for _ in range(width * height)]


def _lc_initial_pins(width: int, height: int, num_pins: int) -> list[int]:
    """Place ``num_pins`` pins on the bottom row, evenly spaced."""
    if num_pins <= 0:
        return []
    out: list[int] = []
    bottom = (height - 1) * width
    if num_pins >= width:
        for x in range(width):
            out.append(bottom + x)
    else:
        step = max(1, width // num_pins)
        for i in range(num_pins):
            x = min(width - 1, i * step)
            out.append(bottom + x)
    return out


def _lc_flood_fill(board: list[int], width: int, height: int, start: int) -> list[int]:
    """Return all cells 4-connected to ``start`` with the same stoneType.
    Stops at empty cells (stoneType == 0)."""
    if not (0 <= start < width * height):
        return []
    target = board[start]
    if target == 0:
        return []
    seen = {start}
    stack = [start]
    out: list[int] = []
    while stack:
        idx = stack.pop()
        out.append(idx)
        x, y = idx % width, idx // width
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < width and 0 <= ny < height:
                n = ny * width + nx
                if n not in seen and board[n] == target:
                    seen.add(n)
                    stack.append(n)
    return out


def _lc_apply_gravity(board: list[int], width: int, height: int,
                      pins: list[int], security_pins: list[int]
                      ) -> tuple[list[int], list[int]]:
    """Drop stones in each column to fill empties at the bottom.

    Pins do NOT fall with stones — each pin stays at its cell index but
    becomes "free" (and is removed) if no stone supports it from below.
    Returns ``(freed_regular_pins, freed_security_pins)`` (lists of
    cell indices that were removed).
    """
    for x in range(width):
        col = [board[y * width + x] for y in range(height) if board[y * width + x] != 0]
        new_count = height - len(col)
        merged = [0] * new_count + col
        for y in range(height):
            board[y * width + x] = merged[y]

    freed_regular: list[int] = []
    freed_security: list[int] = []
    # A pin is "free" if its cell is now empty.
    for idx in list(pins):
        if board[idx] == 0:
            freed_regular.append(idx)
            pins.remove(idx)
    for idx in list(security_pins):
        if board[idx] == 0:
            freed_security.append(idx)
            security_pins.remove(idx)
    return freed_regular, freed_security


# ---------------------------------------------------------------------------
# SecurityHacker helpers
# ---------------------------------------------------------------------------

# Group geometry for each ``boardType`` (see ``SecurityHackerGrid.py``).
# Tuple = (width, height, group_w, group_h).
_SH_LAYOUTS: dict[int, tuple[int, int, int, int]] = {
    0: (4, 4, 2, 2),   # 4x4 with 2x2 groups (default placeholder; matches type 1)
    1: (4, 4, 2, 2),
    2: (6, 6, 2, 3),
    3: (6, 6, 3, 2),
    4: (8, 8, 2, 4),
    5: (8, 8, 4, 2),
    6: (9, 9, 3, 3),
}


def _sh_layout(board_type: int) -> tuple[int, int, int, int]:
    return _SH_LAYOUTS.get(int(board_type), _SH_LAYOUTS[0])


def _sh_solve(width: int, height: int, group_w: int, group_h: int,
              num_types: int) -> list[int]:
    """Generate a valid Sudoku-like solution: every row, column, and
    rectangular ``group_w x group_h`` block contains 1..num_types with no
    repeats. We use the canonical block-shifted Latin-square pattern that
    Sudoku-style puzzles use.
    """
    n = num_types
    # Standard block-shuffle: cell(r,c) = ((r % gh) * gw + r // gh + c) % n + 1
    sol = [0] * (width * height)
    for r in range(height):
        for c in range(width):
            sol[r * width + c] = ((r % group_h) * group_w + r // group_h + c) % n + 1
    return sol


def _sh_make_puzzle(solution: list[int], reveal_fraction: float = 0.45
                    ) -> list[int]:
    """Reveal a fraction of the cells from ``solution``; others are 0."""
    out = [0] * len(solution)
    n = len(solution)
    keep = max(1, int(n * reveal_fraction))
    for idx in random.sample(range(n), keep):
        out[idx] = solution[idx]
    return out


def _sh_is_valid_placement(board: list[int], width: int, height: int,
                           group_w: int, group_h: int,
                           idx: int, stone_type: int) -> bool:
    """Return True if placing ``stone_type`` at ``idx`` doesn't violate
    row/column/group uniqueness against the *current* board state."""
    if stone_type == 0:
        return True
    r, c = idx // width, idx % width
    # Row check.
    for cc in range(width):
        if cc == c:
            continue
        if board[r * width + cc] == stone_type:
            return False
    # Column check.
    for rr in range(height):
        if rr == r:
            continue
        if board[rr * width + c] == stone_type:
            return False
    # Group check.
    g_r0 = (r // group_h) * group_h
    g_c0 = (c // group_w) * group_w
    for rr in range(g_r0, g_r0 + group_h):
        for cc in range(g_c0, g_c0 + group_w):
            if rr == r and cc == c:
                continue
            if board[rr * width + cc] == stone_type:
                return False
    return True


# ---------------------------------------------------------------------------
# InterfaceHacker helpers
# ---------------------------------------------------------------------------

def _ih_find_group(board: list[int], width: int, height: int, start: int
                   ) -> list[int]:
    """4-connected flood fill of same stoneType starting from ``start``."""
    if not (0 <= start < width * height) or board[start] == 0:
        return []
    target = board[start]
    seen = {start}
    stack = [start]
    out: list[int] = []
    while stack:
        idx = stack.pop()
        out.append(idx)
        x, y = idx % width, idx // width
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < width and 0 <= ny < height:
                n = ny * width + nx
                if n not in seen and board[n] == target:
                    seen.add(n)
                    stack.append(n)
    return out


def _ih_apply_gravity(board: list[int], width: int, height: int
                      ) -> list[int]:
    """Pull stones down within each column. Returns flat ``fallList`` of
    interleaved ``(fromIdx, toIdx)`` pairs in column/top-to-bottom order."""
    fall: list[int] = []
    for x in range(width):
        # Walk bottom-up. For each empty cell, find the next non-empty cell
        # above and move it down.
        for y in range(height - 1, -1, -1):
            if board[y * width + x] != 0:
                continue
            # Find a stone above to drop.
            for src_y in range(y - 1, -1, -1):
                if board[src_y * width + x] != 0:
                    src = src_y * width + x
                    dst = y * width + x
                    board[dst] = board[src]
                    board[src] = 0
                    fall.extend((src, dst))
                    break
    return fall


# ---------------------------------------------------------------------------
# Electricity helpers
# ---------------------------------------------------------------------------

# stonePins bitmask (matches client ElectricityCell rotation + getNextFlowCell):
#   bit 1 = T (top),  bit 2 = R (right), bit 4 = B (bottom), bit 8 = L (left)
# pin index (used in electricityChipCurrentMsg) per client direction table
# [-w, +1, +w, -1]: 0 = T, 1 = R, 2 = B, 3 = L.
_EL_PIN_BIT = (1, 2, 4, 8)            # pin index -> bitmask (T,R,B,L)
_EL_PIN_OPP = (2, 3, 0, 1)            # T<->B, R<->L
_EL_PIN_DXY = ((0, -1), (1, 0), (0, 1), (-1, 0))  # pin index -> (dx, dy)


def _el_unpack(cell: int) -> tuple[int, int, int]:
    """Return ``(group_id, pins_bitmask, flown_bit)``."""
    return (cell >> 4) & 0x07, cell & 0x0F, (cell >> 7) & 0x01


def _el_pack(group: int, pins: int, flown: int = 0) -> int:
    return ((flown & 1) << 7) | ((group & 0x07) << 4) | (pins & 0x0F)


def _el_neighbour_idx(idx: int, width: int, height: int, pin_idx: int
                      ) -> Optional[int]:
    x, y = idx % width, idx // width
    dx, dy = _EL_PIN_DXY[pin_idx]
    nx, ny = x + dx, y + dy
    if 0 <= nx < width and 0 <= ny < height:
        return ny * width + nx
    return None


def _el_walk_path(cells: list[int], width: int, height: int,
                  start_idx: int) -> tuple[list[tuple[int, int, int]], bool]:
    """Walk the current path from the start cell. Returns
    ``(steps, reached_end)`` where each step is ``(cell_idx, start_pin,
    end_pin)`` matching the chipCurrentMsg ``pins`` byte layout.

    The start cell has a single outgoing pin. We follow it to the
    neighbour: if that neighbour shares the corresponding incoming pin,
    we enter through that pin and exit through the cell's *other* pin
    (chips/fuses always have exactly 2 pins). If the neighbour is the End
    cell with the matching pin, we stop successfully.
    """
    steps: list[tuple[int, int, int]] = []
    if not (0 <= start_idx < len(cells)):
        return steps, False
    s_group, s_pins, _ = _el_unpack(cells[start_idx])
    if s_group != _EL_GROUP_START:
        return steps, False
    # Start cell's outgoing pin index.
    out_pin = -1
    for pi in range(4):
        if s_pins & _EL_PIN_BIT[pi]:
            out_pin = pi
            break
    if out_pin < 0:
        return steps, False
    # The start cell itself emits with start_pin = end_pin (single pin).
    # Use start_pin = the outgoing pin so the client orientation is
    # consistent with the start-cell rotation logic.
    steps.append((start_idx, out_pin, out_pin))

    cur_idx = start_idx
    cur_out = out_pin
    visited = {start_idx}
    while True:
        n = _el_neighbour_idx(cur_idx, width, height, cur_out)
        if n is None or n in visited:
            return steps, False
        visited.add(n)
        n_group, n_pins, _ = _el_unpack(cells[n])
        in_pin = _EL_PIN_OPP[cur_out]    # the neighbour-side pin we entered through
        if not (n_pins & _EL_PIN_BIT[in_pin]):
            return steps, False           # neighbour has no matching pin
        if n_group == _EL_GROUP_END:
            steps.append((n, in_pin, in_pin))
            return steps, True
        if n_group not in (_EL_GROUP_CHIP, 2):  # 2 = fuse
            return steps, False
        # Find the chip/fuse's *other* pin to exit through.
        out_next = -1
        for pi in range(4):
            if pi != in_pin and (n_pins & _EL_PIN_BIT[pi]):
                out_next = pi
                break
        if out_next < 0:
            return steps, False
        steps.append((n, in_pin, out_next))
        cur_idx, cur_out = n, out_next


def _el_make_solvable_layout(width: int, height: int) -> tuple[list[int], int, int]:
    """Build a top-row pipeline: start(R) -> chip(L+R) * (width-2) -> end(L).

    Returns ``(cells, start_idx, end_idx)``. Then we shuffle the chips
    among the top row to make the puzzle non-trivial.
    """
    cells = [0] * (width * height)
    if width < 2:
        return cells, 0, 0
    start_idx = 0
    end_idx = width - 1
    cells[start_idx] = _el_pack(_EL_GROUP_START, _EL_PIN_R)
    cells[end_idx] = _el_pack(_EL_GROUP_END, _EL_PIN_L)
    chip = _el_pack(_EL_GROUP_CHIP, _EL_PIN_L | _EL_PIN_R)
    for x in range(1, width - 1):
        cells[x] = chip
    # Shuffle: swap a chip with an empty second-row cell to create a hole.
    if width >= 3 and height >= 2:
        chip_x = random.randrange(1, width - 1)
        below = width + chip_x
        cells[below] = cells[chip_x]
        cells[chip_x] = 0
    return cells, start_idx, end_idx


def _cc_to_wire(board: list[int], width: int, height: int) -> list[int]:
    """Serialize a CodeCracker board for the wire.

    The client's ``Bejeweled.buildBoard`` un-rotates the wire data via::

        rotated[width - x - 1 + y * width] = unpacked[y + x * width]

    and then feeds ``rotated`` into ``__processFallingCells`` as the
    replacement-stone list. Gravity pops replacements outer-x then
    inner-y from ``height-1`` down to ``0``, so the cell that ends up
    at client grid ``(x, y)`` is ``rotated[x*height + (height-1-y)]``.

    Composing the two transforms shows that for any square board the
    final ``grid[i]`` equals ``unpacked[i]`` — i.e. the wire data must
    be the flat board itself, with no rotation. Sending a rotated wire
    breaks ``Grid.checkMd5`` after the very first delta because the
    server's ``g.board`` and the client's grid disagree on every cell.
    """
    return list(board)


def _cc_swap_byte_to_index(byte: int, width: int) -> int:
    """Decode a CodeCracker swap byte (``y + x*16``) into a flat
    server-board index (which equals the client grid index)."""
    gx = (int(byte) >> 4) & 0x0F
    gy = int(byte) & 0x0F
    return gx + gy * width


# stonePins bitmask: 1=T, 2=R, 4=B, 8=L. groupID: 1=chip,2=fuse,3=start,4=end.
_EL_PIN_T, _EL_PIN_R, _EL_PIN_B, _EL_PIN_L = 1, 2, 4, 8
_EL_GROUP_CHIP, _EL_GROUP_START, _EL_GROUP_END = 1, 3, 4

def _el_cell(group: int, pins: int) -> int:
    return ((group & 0x07) << 4) | (pins & 0x0F)

def _build_electricity_layout(width: int, height: int) -> list[int]:
    """Build a simple straight horizontal pipeline on the top row.

    Cell asset names embed stonePins as a 2-digit bitmask
    (e.g. ``chip05`` = L|B). Only specific combos exist as assets:
        start/end: 01, 02, 04, 08   (single pin)
        chip/fuse: 03, 05, 06, 09, 10, 12  (two pin combos)
    The returned list has ``width * height`` cellCodes; non-pipeline
    cells are 0 (empty).
    """
    cells = [0] * (width * height)
    if width >= 2:
        # Top row: start(R) chip(L+R) chip(L+R) ... end(L)
        cells[0]         = _el_cell(_EL_GROUP_START, _EL_PIN_R)
        cells[width - 1] = _el_cell(_EL_GROUP_END,   _EL_PIN_L)
        for x in range(1, width - 1):
            cells[x] = _el_cell(_EL_GROUP_CHIP, _EL_PIN_L | _EL_PIN_R)
    return cells


def _nibble_pack(board: list[int]) -> list[int]:
    """Pack a flat board (1 stone per cell) into the wire format the
    client's ``minigames/core/utilities.unpack`` expects: two 4-bit stone
    types per byte (low nibble first, high nibble second). The tail is
    padded with 0 when the cell count is odd.
    """
    src = list(board)
    if len(src) % 2 == 1:
        src.append(0)
    return [(a & 0x0F) | ((b & 0x0F) << 4)
            for a, b in zip(src[0::2], src[1::2])]


def _transition(g: ActiveGame, new_state: GameState) -> bool:
    """Try to transition ``g`` to ``new_state``. Returns False if illegal."""
    if new_state == g.state:
        return True
    allowed = _ALLOWED_TRANSITIONS.get(g.state, set())
    if new_state not in allowed:
        logging.warning("[mg] illegal transition oid=%d %s -> %s",
                        g.avatar_oid, g.state.name, new_state.name)
        return False
    logging.debug("[mg] oid=%d %s -> %s", g.avatar_oid, g.state.name, new_state.name)
    g.state = new_state
    return True


# ---------------------------------------------------------------------------
# CodeCracker board: match-3 logic
# ---------------------------------------------------------------------------

def _cc_make_board(width: int, height: int, num_types: int) -> list[int]:
    """Generate a fresh board with no pre-existing 3-in-a-row matches."""
    board = [0] * (width * height)
    for y in range(height):
        for x in range(width):
            forbidden = set()
            if x >= 2 and board[y * width + x - 1] == board[y * width + x - 2]:
                forbidden.add(board[y * width + x - 1])
            if y >= 2 and board[(y - 1) * width + x] == board[(y - 2) * width + x]:
                forbidden.add(board[(y - 1) * width + x])
            choices = [t for t in range(1, num_types + 1) if t not in forbidden]
            board[y * width + x] = random.choice(choices)
    return board


def _cc_find_matches(board: list[int], w: int, h: int) -> set[int]:
    """Return indices in any horizontal/vertical run of 3+."""
    matched: set[int] = set()
    for y in range(h):
        run_start = 0
        for x in range(1, w + 1):
            prev = board[y * w + x - 1]
            cur = board[y * w + x] if x < w else -1
            if x == w or cur != prev or prev == 0:
                if x - run_start >= 3 and prev != 0:
                    for k in range(run_start, x):
                        matched.add(y * w + k)
                run_start = x
    for x in range(w):
        run_start = 0
        for y in range(1, h + 1):
            prev = board[(y - 1) * w + x]
            cur = board[y * w + x] if y < h else -1
            if y == h or cur != prev or prev == 0:
                if y - run_start >= 3 and prev != 0:
                    for k in range(run_start, y):
                        matched.add(k * w + x)
                run_start = y
    return matched


def _cc_collapse(board: list[int], w: int, h: int, num_types: int,
                 matched: set[int]) -> list[int]:
    """Remove matched tiles, apply gravity, refill from the top in-place.

    Gravity acts within client-grid columns (constant ``gx``, varying
    ``gy=0..h-1``, with ``gy=0`` at the top). Returns the *replacement*
    stones in the order the client expects them: outer loop ``gx``, inner
    top-to-bottom of the new holes (mirrors ``Bejeweled.__processFallingCells``).
    """
    for idx in matched:
        board[idx] = 0
    replacements: list[int] = []
    for x in range(w):
        col = [board[y * w + x] for y in range(h) if board[y * w + x] != 0]
        new_count = h - len(col)
        new_stones = [random.randint(1, num_types) for _ in range(new_count)]
        merged = new_stones + col           # new stones at the top
        for y in range(h):
            board[y * w + x] = merged[y]
        # Client's ``__processFallingCells`` walks each column from
        # ``y=h-1`` (bottom) upward, filling the deepest new-stone slot
        # first. Emit replacements in that order so the client and server
        # boards stay in sync (otherwise ``Grid.checkMd5`` fails because
        # the same stone types end up in swapped rows).
        replacements.extend(reversed(new_stones))
    return replacements


def _cc_resolve(board: list[int], w: int, h: int, num_types: int) -> tuple[int, int]:
    """Resolve all cascading matches. Returns ``(total_cleared, chain_length)``."""
    total = 0
    chains = 0
    while True:
        matched = _cc_find_matches(board, w, h)
        if not matched:
            return total, chains
        total += len(matched)
        chains += 1
        _cc_collapse(board, w, h, num_types, matched)


def _cc_resolve_deltas(board: list[int], w: int, h: int, num_types: int
                       ) -> list[tuple[list[int], list[int]]]:
    """Cascade-resolve ``board`` and return a per-cascade delta list.

    Each entry is ``(deleted_indices, replacement_stones)`` where
    ``deleted_indices`` are flat client-grid indices and
    ``replacement_stones`` is the column-major top-to-bottom list of new
    stones the client should pop from in ``__processFallingCells``.
    """
    deltas: list[tuple[list[int], list[int]]] = []
    while True:
        matched = _cc_find_matches(board, w, h)
        if not matched:
            return deltas
        deleted = sorted(matched)
        replacements = _cc_collapse(board, w, h, num_types, matched)
        deltas.append((deleted, replacements))


def _cc_are_adjacent(a: int, b: int, w: int, h: int) -> bool:
    if not (0 <= a < w * h and 0 <= b < w * h):
        return False
    ax, ay = a % w, a // w
    bx, by = b % w, b // w
    return abs(ax - bx) + abs(ay - by) == 1


def _cc_random_valid_swap(board: list[int], w: int, h: int) -> Optional[tuple[int, int]]:
    candidates = []
    for y in range(h):
        for x in range(w):
            i = y * w + x
            for dx, dy in ((1, 0), (0, 1)):
                nx, ny = x + dx, y + dy
                if nx >= w or ny >= h:
                    continue
                j = ny * w + nx
                board[i], board[j] = board[j], board[i]
                ok = bool(_cc_find_matches(board, w, h))
                board[i], board[j] = board[j], board[i]
                if ok:
                    candidates.append((i, j))
    return random.choice(candidates) if candidates else None


# ---------------------------------------------------------------------------
# Lifecycle helpers
# ---------------------------------------------------------------------------

SendPacket = Callable[..., Awaitable[None]]


async def _send_score(send_packet: SendPacket, session, g: ActiveGame) -> None:
    await send_packet(session, P.miniGameScoreMsg, _Int(g.score))


async def _send_time_left(send_packet: SendPacket, session, g: ActiveGame) -> None:
    await send_packet(session, P.miniGameTimeLeftMsg, _Short(max(g.time_left_s, 0)))


def _common_info_screen_fields(g: ActiveGame) -> tuple:
    """``infoscreenCommon = [Boolean, Short, Byte, Byte, Int]``."""
    return (_B(False), _Short(g.duration_s), _Byte(g.tuning.skill),
            _Byte(int(g.match_type or P.MT_Normal)), _Int(0))


# --- per-game starters -----------------------------------------------------

async def start_codecracker(send_packet: SendPacket, session,
                            duration_s: Optional[int] = None,
                            num_types: Optional[int] = None,
                            width: Optional[int] = None,
                            height: Optional[int] = None) -> Optional[ActiveGame]:
    return await _start_generic(send_packet, session, P.MC_CodeCracker,
                                duration_s=duration_s, num_types=num_types,
                                width=width, height=height)


async def start_lockcracker(send_packet: SendPacket, session,
                            **kwargs) -> Optional[ActiveGame]:
    return await _start_generic(send_packet, session, P.MC_LockCracker, **kwargs)


async def start_securityhacker(send_packet: SendPacket, session,
                               **kwargs) -> Optional[ActiveGame]:
    return await _start_generic(send_packet, session, P.MC_SecurityHacker, **kwargs)


async def start_interfacehacker(send_packet: SendPacket, session,
                                **kwargs) -> Optional[ActiveGame]:
    return await _start_generic(send_packet, session, P.MC_InterfaceHacker, **kwargs)


async def start_electricity(send_packet: SendPacket, session,
                            **kwargs) -> Optional[ActiveGame]:
    return await _start_generic(send_packet, session, P.MC_Electricity, **kwargs)


_STARTERS: dict[int, Callable[..., Awaitable[Optional[ActiveGame]]]] = {
    P.MC_CodeCracker:     start_codecracker,
    P.MC_LockCracker:     start_lockcracker,
    P.MC_SecurityHacker:  start_securityhacker,
    P.MC_InterfaceHacker: start_interfacehacker,
    P.MC_Electricity:     start_electricity,
}


async def start(send_packet: SendPacket, session, game_type: int,
                **kwargs) -> Optional[ActiveGame]:
    """Generic dispatch — pick the right per-game starter by ``game_type``."""
    starter = _STARTERS.get(int(game_type))
    if starter is None:
        return None
    return await starter(send_packet, session, **kwargs)


async def _start_generic(send_packet: SendPacket, session, game_type: int,
                         duration_s: Optional[int] = None,
                         num_types: Optional[int] = None,
                         width: Optional[int] = None,
                         height: Optional[int] = None) -> Optional[ActiveGame]:
    if session.avatar_oid is None or session.avatar_oid in ACTIVE_GAMES:
        return None
    base = _tuning_for(game_type)
    # Preserve every per-game field the base tuning provides; only override
    # the dimensions / num_types / duration when the caller supplied them.
    overrides: dict = {}
    if duration_s is not None:
        overrides["duration_s"] = max(5, min(int(duration_s), 600))
    if width is not None:
        overrides["width"] = max(2, min(int(width), 16))
    if height is not None:
        overrides["height"] = max(2, min(int(height), 16))
    if num_types is not None:
        overrides["num_types"] = max(2, min(int(num_types), 9))
    from dataclasses import replace as _dc_replace
    t = _dc_replace(base, **overrides)
    if game_type == P.MC_CodeCracker:
        board = _cc_make_board(t.width, t.height, t.num_types)
    elif game_type == P.MC_LockCracker:
        board = _lc_make_board(t.width, t.height, t.num_types)
    elif game_type == P.MC_SecurityHacker:
        sw, sh, gw, gh = _sh_layout(t.board_type)
        # Override width/height to match the layout; keep original num_types
        # bounded by sw (max distinct values per row).
        t = _dc_replace(t, width=sw, height=sh, num_types=min(t.num_types, sw))
        board = []  # filled below
    elif game_type == P.MC_InterfaceHacker:
        board = [0] * (t.width * t.height)
    elif game_type == P.MC_Electricity:
        board = []  # built in send_init via _regen_board
    else:
        board = [random.randint(1, t.num_types) for _ in range(t.width * t.height)]
    g = ActiveGame(
        avatar_oid  = int(session.avatar_oid),
        game_type   = int(game_type),
        tuning      = t,
        duration_s  = t.duration_s,
        time_left_s = t.duration_s,
        board       = board,
    )
    # --- per-game initial state ---
    if game_type == P.MC_LockCracker:
        g.lc_pins = _lc_initial_pins(t.width, t.height, t.num_pins)
        g.lc_security_pins = []
    elif game_type == P.MC_SecurityHacker:
        sw, sh, gw, gh = _sh_layout(t.board_type)
        g.sh_solution = _sh_solve(sw, sh, gw, gh, t.num_types)
        g.board = _sh_make_puzzle(g.sh_solution, reveal_fraction=0.45)
        # Chooser counts per type (1..num_types).
        g.sh_chooser = [0] * (t.num_types + 1)
        for v in g.sh_solution:
            g.sh_chooser[v] += 1
        for v in g.board:
            if v:
                g.sh_chooser[v] -= 1
    elif game_type == P.MC_InterfaceHacker:
        g.ih_groups = {}
        g.ih_next_group = 1
        g.ih_current_type = random.randint(1, t.num_types)
        g.ih_next_type = random.randint(1, t.num_types)
        g.ih_start_x = t.width // 2
    elif game_type == P.MC_Electricity:
        cells, sidx, eidx = _el_make_solvable_layout(t.width, t.height)
        g.el_cells = cells
        g.el_start_idx = sidx
        g.el_end_idx = eidx
    # duels (server/agreements.py) set this around the start() call
    g.match_type = int(getattr(session, "extra", {}).get("mg_match_type", P.MT_Normal))
    ACTIVE_GAMES[g.avatar_oid] = g
    await _send_info_screen(send_packet, session, g)
    if not _transition(g, GameState.INFO_SCREEN):
        ACTIVE_GAMES.pop(g.avatar_oid, None)
        return None
    logging.info("[mg] start oid=%d type=%d duration=%ds board=%dx%d",
                 g.avatar_oid, g.game_type, g.duration_s, t.width, t.height)
    return g


async def _send_info_screen(send_packet: SendPacket, session, g: ActiveGame) -> None:
    common = _common_info_screen_fields(g)
    t = g.tuning
    if g.game_type == P.MC_CodeCracker:
        # codeCrackerInfoScreenMsg = infoscreenCommon + [Int, Byte, Boolean]
        # Client handler: (..., scorePerDigit, numDigits, hasBlockingStones)
        await send_packet(session, P.codeCrackerInfoScreenMsg,
                          *common,
                          _Int(t.score_per_digit),
                          _Byte(t.num_digits),
                          _B(t.has_blockers))
    elif g.game_type == P.MC_LockCracker:
        # lockCrackerInfoScreenMsg = infoscreenCommon + [Byte, Byte, Byte]
        # Client handler: (..., numPins, numLocks, numCellsNeededForRemove)
        await send_packet(session, P.lockCrackerInfoScreenMsg,
                          *common,
                          _Byte(t.num_pins),
                          _Byte(t.num_locks),
                          _Byte(t.cells_for_remove))
    elif g.game_type == P.MC_SecurityHacker:
        # securityHackerInfoScreenMsg = infoscreenCommon + [Byte, Byte, Byte]
        # Client handler: (..., boardType, numStonetypes, numSecurityLayers)
        # boardType must be a 1..6 GRIDTYPE_* index — client indexes into
        # gridFrames/backGroundImages where slot 0 is None.
        bt = max(1, min(int(t.board_type) or 1, 6))
        await send_packet(session, P.securityHackerInfoScreenMsg,
                          *common,
                          _Byte(bt),
                          _Byte(t.num_types),
                          _Byte(t.num_security_layers))
    elif g.game_type == P.MC_InterfaceHacker:
        # interfaceHackerInfoScreenMsg = infoscreenCommon + [Byte, Int]
        # Client handler: (..., numStages, scorePerStage)
        await send_packet(session, P.interfaceHackerInfoScreenMsg,
                          *common,
                          _Byte(t.num_stages),
                          _Int(t.score_per_stage))
    elif g.game_type == P.MC_Electricity:
        # electricityInfoScreenMsg = infoscreenCommon + [Byte, Byte, Short, Short, Byte]
        # Client handler: (..., numStages, flowStartTime, pauseDuration,
        #                  flowDuration, numFuses)
        await send_packet(session, P.electricityInfoScreenMsg,
                          *common,
                          _Byte(t.num_stages),
                          _Byte(t.flow_start_time),
                          _Short(t.pause_duration),
                          _Short(t.flow_duration),
                          _Byte(t.num_fuses))


async def send_init(send_packet: SendPacket, session) -> None:
    """Called from the *InfoScreenAckMsg* handler — sends the *InitMsg*."""
    g = get_active(session.avatar_oid)
    if g is None or not _transition(g, GameState.INITIALIZING):
        return
    t = g.tuning
    if g.game_type == P.MC_CodeCracker:
        # codeCrackerInitMsg = [Byte width, Byte height, Byte numStoneTypes,
        #                       Byte numDigits, Array packedData]
        # ``packedData`` is the rotated wire format (see _cc_to_wire) packed
        # into nibble pairs (utilities.unpack expects 2 stones per byte).
        wire = _cc_to_wire(g.board, t.width, t.height)
        await send_packet(session, P.codeCrackerInitMsg,
                          _Byte(t.width), _Byte(t.height),
                          _Byte(t.num_types), _Byte(t.num_digits),
                          Array(_nibble_pack(wire)))
    elif g.game_type == P.MC_LockCracker:
        # lockCrackerInitMsg = [Byte maxStoneIndex, Byte numPins,
        #                       Array pinsPlusStones]
        # pinsPlusStones = [pin0_x, pin0_y, ... pinN_x, pinN_y] +
        #                   nibble-packed stones (width*height cells).
        # Pin indices are stored on the server as flat cell indices; convert
        # back to (x, y) byte pairs for the wire format.
        pins_xy: list[int] = []
        for idx in g.lc_pins:
            pins_xy.extend((idx % t.width, idx // t.width))
        await send_packet(session, P.lockCrackerInitMsg,
                          _Byte(t.num_types),
                          _Byte(len(g.lc_pins)),
                          Array(pins_xy + _nibble_pack(g.board)))
    elif g.game_type == P.MC_SecurityHacker:
        # securityHackerInitMsg = [Byte boardType, Array stoneData]
        # stoneData is a sequence of (cellIdx, stoneType) Byte pairs for
        # every non-empty cell — one byte each, *not* nibble-packed.
        pairs: list[int] = []
        for idx, val in enumerate(g.board):
            if val:
                pairs.extend((idx & 0xFF, val & 0xFF))
        # Use boardType in [1..6] from the layout table (client expects
        # one of the named GRIDTYPE constants).
        bt = max(1, min(int(t.board_type) or 1, 6))
        await send_packet(session, P.securityHackerInitMsg,
                          _Byte(bt), Array(pairs))
    elif g.game_type == P.MC_InterfaceHacker:
        # interfaceHackerInitMsg = [Byte width, Byte height, ArrayVL initialData,
        #   Float currentFallSpeed, Byte currentStartPositionX,
        #   Byte currentWidthHeight, ArrayVL currentStoneData,
        #   Byte nextWidthHeight, ArrayVL nextStoneData]
        # ``initialData`` lists existing board cells as (cellIdx, stoneType)
        # byte pairs (or empty on a fresh board). Current/next pieces are
        # always 1x1 on this server (single-stone tetrominoes).
        initial: list[int] = []
        for idx, val in enumerate(g.board):
            if val:
                initial.extend((idx & 0xFF, val & 0xFF))
        await send_packet(session, P.interfaceHackerInitMsg,
                          _Byte(t.width), _Byte(t.height),
                          ArrayVL(initial),
                          _F(1.0), _Byte(g.ih_start_x),
                          _Byte((1 << 4) | 1),
                          ArrayVL(_nibble_pack([g.ih_current_type])),
                          _Byte((1 << 4) | 1),
                          ArrayVL(_nibble_pack([g.ih_next_type])))
    elif g.game_type == P.MC_Electricity:
        # electricityInitMsg = [Byte width, Byte height, Array initialData]
        await send_packet(session, P.electricityInitMsg,
                          _Byte(t.width), _Byte(t.height),
                          Array(list(g.el_cells)))
    logging.info("[mg] init sent oid=%d type=%d", g.avatar_oid, g.game_type)


async def start_timer(send_packet: SendPacket, session) -> None:
    """Called from the *InitAckMsg* handler — begin the playing phase."""
    g = get_active(session.avatar_oid)
    if g is None or not _transition(g, GameState.PLAYING) or g.timer_task is not None:
        return
    g.started_at = time.time()

    async def _tick() -> None:
        try:
            while g.time_left_s > 0 and g.state == GameState.PLAYING:
                await asyncio.sleep(1)
                if g.state != GameState.PLAYING:
                    continue
                g.time_left_s -= 1
                if g.time_left_s % 5 == 0 or g.time_left_s <= 10:
                    await _send_time_left(send_packet, session, g)
            if g.state == GameState.PLAYING:
                result = (P.GR_Victory if g.score >= g.tuning.victory_score
                          else P.GR_Defeat)
                await finish(send_packet, session, result)
        except asyncio.CancelledError:
            return
        except Exception:
            logging.exception("[mg] timer task crashed for oid=%s", g.avatar_oid)
            ACTIVE_GAMES.pop(g.avatar_oid, None)

    g.timer_task = asyncio.create_task(_tick())


async def finish(send_packet: SendPacket, session, result: int) -> None:
    """Send miniGameResultMsg and clear server-side state."""
    g = ACTIVE_GAMES.pop(int(session.avatar_oid or 0), None)
    if g is None:
        return
    if g.timer_task is not None:
        g.timer_task.cancel()
    new_state = GameState.ABORTED if result == P.GR_Cancel else GameState.FINISHED
    _transition(g, new_state)
    elapsed = int(time.time() - g.started_at)
    # result hooks (duels, personal bests) may change the result and fill
    # the ELO / best / duel fields of the result message.
    fields = {"elo": g.score, "delta_elo": 0, "best_time": 0, "best_level": 0,
              "duel_rank": 0, "new_rank": False, "opponent_time": 0}
    for hook in list(result_hooks):
        try:
            result = int(hook(g, int(result), fields))
        except Exception:
            logging.exception("[mg] result hook failed")
    delta_skill = max(0, g.score // 100) if result == P.GR_Victory else 0
    g.delta_skill = delta_skill
    time_bonus = max(0, g.time_left_s) if result == P.GR_Victory else 0
    # miniGameResultMsg = [SignedByte result, Short deltaSkillPoints,
    #                      Short timeBonus, Int ELOPoints, Short deltaELO,
    #                      Int time, Byte level, Int bestTime, Byte bestLevel,
    #                      Byte duelRank, Boolean isNewRankScore, Int opponentTime]
    await send_packet(
        session, P.miniGameResultMsg,
        _SByte(int(result)),
        _Short(delta_skill), _Short(time_bonus), _Int(int(fields["elo"])),
        _Short(int(fields["delta_elo"])), _Int(elapsed),
        _Byte(g.tuning.skill), _Int(int(fields["best_time"])), _Byte(int(fields["best_level"])),
        _Byte(int(fields["duel_rank"])), _B(bool(fields["new_rank"])), _Int(int(fields["opponent_time"])),
    )
    logging.info("[mg] finish oid=%d type=%d result=%d score=%d elapsed=%ds",
                 g.avatar_oid, g.game_type, result, g.score, elapsed)
    if on_finished is not None:
        try:
            await on_finished(send_packet, session, g, int(result))
        except Exception:
            logging.exception("[mg] on_finished hook failed")
    for hook in list(finished_hooks):
        try:
            await hook(send_packet, session, g, int(result))
        except Exception:
            logging.exception("[mg] finished hook failed")


# Optional ``async (send_packet, session, game, result)`` hook installed by the
# game server to tie minigame results to world objects / quest objectives.
on_finished = None
# Extra hooks (server/social_hooks.py installs progression + duel handling):
#   result_hooks:   sync  (game, result, fields: dict) -> result   (before the result msg)
#   finished_hooks: async (send_packet, session, game, result)     (after on_finished)
#   stage_hooks:    async (send_packet, session, game)             (after a stage completes)
result_hooks: list = []
finished_hooks: list = []
stage_hooks: list = []


async def abort(send_packet: SendPacket, session) -> None:
    await finish(send_packet, session, P.GR_Cancel)


# ---------------------------------------------------------------------------
# Stage progression
# ---------------------------------------------------------------------------

# Fallback thresholds when a tuning's score_per_stage is 0.
_STAGE_THRESHOLDS = (200, 500, 800)


def _stage_thresholds_for(g: ActiveGame) -> tuple[int, ...]:
    """Cumulative score thresholds for each stage end."""
    t = g.tuning
    n = max(1, int(t.num_stages))
    if g.game_type == P.MC_CodeCracker and t.score_per_digit > 0:
        return tuple(t.score_per_digit * (i + 1) for i in range(n))
    if t.score_per_stage > 0:
        return tuple(t.score_per_stage * (i + 1) for i in range(n))
    return _STAGE_THRESHOLDS[:n]


def _regen_board(g: ActiveGame) -> None:
    """Reset ``g.board`` and per-game state for a new stage."""
    t = g.tuning
    if g.game_type == P.MC_CodeCracker:
        g.board = _cc_make_board(t.width, t.height, t.num_types)
    elif g.game_type == P.MC_LockCracker:
        g.board = _lc_make_board(t.width, t.height, t.num_types)
        g.lc_pins = _lc_initial_pins(t.width, t.height, t.num_pins)
        g.lc_security_pins = []
    elif g.game_type == P.MC_SecurityHacker:
        sw, sh, gw, gh = _sh_layout(t.board_type)
        g.sh_solution = _sh_solve(sw, sh, gw, gh, t.num_types)
        g.board = _sh_make_puzzle(g.sh_solution, reveal_fraction=0.45)
        g.sh_chooser = [0] * (t.num_types + 1)
        for v in g.sh_solution:
            g.sh_chooser[v] += 1
        for v in g.board:
            if v:
                g.sh_chooser[v] -= 1
    elif g.game_type == P.MC_InterfaceHacker:
        g.board = [0] * (t.width * t.height)
        g.ih_groups = {}
        g.ih_next_group = 1
        g.ih_current_type = random.randint(1, t.num_types)
        g.ih_next_type = random.randint(1, t.num_types)
        g.ih_start_x = t.width // 2
    elif g.game_type == P.MC_Electricity:
        cells, sidx, eidx = _el_make_solvable_layout(t.width, t.height)
        g.el_cells = cells
        g.el_start_idx = sidx
        g.el_end_idx = eidx
        g.board = []


async def _maybe_advance_stage(send_packet: SendPacket, session, g: ActiveGame) -> None:
    """Send ``miniGameStageCompleteMsg`` when the player crosses a threshold.

    The client will clear its board and reply with ``miniGameStageAckMsg``;
    :func:`next_stage` then regenerates the board and re-sends *InitMsg*.
    Sets ``g.pending_stage_ack`` to suppress duplicate completes while the
    client transitions.
    """
    if getattr(g, "pending_stage_ack", False):
        return
    thresholds = _stage_thresholds_for(g)
    if g.stage < len(thresholds) and g.score >= thresholds[g.stage]:
        g.stage += 1
        g.pending_stage_ack = True
        await send_packet(session, P.miniGameStageCompleteMsg, _Byte(g.stage))
        for hook in list(stage_hooks):
            try:
                await hook(send_packet, session, g)
            except Exception:
                logging.exception("[mg] stage hook failed")
        # Reward time on stage clear.
        g.time_left_s = min(g.time_left_s + 10, g.duration_s + 30)
        await _send_time_left(send_packet, session, g)
        return
    if g.score >= g.tuning.victory_score and g.state == GameState.PLAYING:
        await finish(send_packet, session, P.GR_Victory)


async def next_stage(send_packet: SendPacket, session) -> None:
    """Handle ``miniGameStageAckMsg`` \u2014 regenerate the board and resend
    the per-game *InitMsg* so the client can rebuild for the next stage.

    If the player has already cleared the final stage, finish with victory.
    """
    g = get_active(session.avatar_oid)
    if g is None:
        return
    g.pending_stage_ack = False
    if g.stage >= int(g.tuning.num_stages):
        if g.state == GameState.PLAYING:
            await finish(send_packet, session, P.GR_Victory)
        return
    if g.state != GameState.PLAYING:
        return
    if not _transition(g, GameState.INITIALIZING):
        return
    _regen_board(g)
    # send_init expects to be called from INFO_SCREEN -> INITIALIZING; we
    # just transitioned, so call its body directly via the existing helper.
    # We can't reuse send_init() because it does its own _transition call,
    # so inline the per-game branches here. Easiest: bump state back and
    # call send_init normally.
    g.state = GameState.PLAYING
    # send_init() will transition PLAYING -> INITIALIZING (allowed) and
    # dispatch the right per-game InitMsg.
    await send_init(send_packet, session)


def _bump_alarm(g: ActiveGame, delta: float) -> None:
    g.alarm = max(0.0, min(1.0, g.alarm + delta))


# ---------------------------------------------------------------------------
# Per-game move handlers
# ---------------------------------------------------------------------------

async def codecracker_swap(send_packet: SendPacket, session,
                           idx_a: Optional[int] = None,
                           idx_b: Optional[int] = None) -> None:
    """Handle ``codeCrackerSwapRequestMsg`` (Byte coord_a, Byte coord_b, MD5).

    The wire bytes are encoded by ``Bejeweled.sendSwapRequestMsg`` as
    ``y + x*16`` (client grid coords). The server board is stored in the
    same orientation as the client grid, so decoded indices index it
    directly.

    Validates that the swap creates at least one match; otherwise rejects
    with ``codeCrackerSwapRejectMsg``.
    """
    g = get_active(session.avatar_oid)
    if g is None or g.game_type != P.MC_CodeCracker or g.state != GameState.PLAYING:
        return
    t = g.tuning
    w, h = t.width, t.height

    if idx_a is None or idx_b is None:
        # Legacy stub call — perform a guaranteed-valid random swap so the
        # cascade still happens.
        picked = _cc_random_valid_swap(g.board, w, h)
        if picked is None:
            return
        flat_a, flat_b = picked
    else:
        flat_a = _cc_swap_byte_to_index(idx_a, w)
        flat_b = _cc_swap_byte_to_index(idx_b, w)

    if not _cc_are_adjacent(flat_a, flat_b, w, h):
        await send_packet(session, P.codeCrackerSwapRejectMsg, _md5_of_board(g.board))
        return

    g.board[flat_a], g.board[flat_b] = g.board[flat_b], g.board[flat_a]
    if not _cc_find_matches(g.board, w, h):
        # Revert and reject.
        g.board[flat_a], g.board[flat_b] = g.board[flat_b], g.board[flat_a]
        await send_packet(session, P.codeCrackerSwapRejectMsg, _md5_of_board(g.board))
        return

    deltas = _cc_resolve_deltas(g.board, w, h, t.num_types)
    cleared = sum(len(d[0]) for d in deltas)
    chains = len(deltas)
    chain_extra = max(0, chains - 1) * t.chain_bonus
    g.score += cleared * t.score_per_tile + chain_extra
    await _send_score(send_packet, session, g)

    # codeCrackerBoardDeltaMsg descriptor:
    #   [[ArrayVL deleteList, ArrayVL packedReplacements,
    #     Int score, Byte eventType, Float ingameProgress], MD5]
    # eventType: 0 = normal, non-zero triggers an in-game text effect.
    # ingameProgress: 0..1 progress fraction shown by ``updateInGameProgress``.
    cumulative = g.score - sum(len(d[0]) for d in deltas) * t.score_per_tile - chain_extra
    delta_list = []
    thresholds = _stage_thresholds_for(g)
    target = max(1, thresholds[min(g.stage, len(thresholds) - 1)])
    for deleted, replacements in deltas:
        cumulative += len(deleted) * t.score_per_tile
        progress = max(0.0, min(1.0, cumulative / float(target)))
        delta_list.append((
            ArrayVL(list(deleted)),
            ArrayVL(_nibble_pack(replacements)),
            _Int(cumulative),
            _Byte(0),
            _F(progress),
        ))

    await send_packet(
        session, P.codeCrackerBoardDeltaMsg,
        delta_list,
        _md5_of_board(g.board),
    )
    await _maybe_advance_stage(send_packet, session, g)


async def lockcracker_click(send_packet: SendPacket, session,
                            click_index: int = 0) -> None:
    """Handle ``lockCrackerClickMsg`` (Byte clickIndex, MD5).

    Flood-fills connected stones of the same colour from ``click_index``.
    If the group is at least ``cells_for_remove`` cells, removes them,
    applies gravity, and frees any pins that lose their supporting stone.
    Sends ``lockCrackerBoardDeltaMsg(numStones, numPins, [removed_stone_idx...,
    removed_pin_idx...])``. The lock is opened once every regular pin is
    freed; otherwise the run is score-driven via stage thresholds.
    """
    g = get_active(session.avatar_oid)
    if g is None or g.game_type != P.MC_LockCracker or g.state != GameState.PLAYING:
        return
    t = g.tuning
    w, h = t.width, t.height
    idx = int(click_index)

    group = _lc_flood_fill(g.board, w, h, idx)
    if len(group) < t.cells_for_remove:
        # Reject: tell the client nothing changed by sending an empty delta.
        await send_packet(session, P.lockCrackerBoardDeltaMsg,
                          _Byte(0), _Byte(0), Array([]))
        return

    for cell in group:
        g.board[cell] = 0
    freed_regular, freed_security = _lc_apply_gravity(
        g.board, w, h, g.lc_pins, g.lc_security_pins)

    # Score: per-cell + bonus for big groups.
    cleared = len(group)
    g.score += cleared * t.score_per_tile
    if cleared > t.cells_for_remove:
        g.score += (cleared - t.cells_for_remove) * t.chain_bonus
    g.score += len(freed_regular) * t.move_score
    _bump_alarm(g, t.alarm_per_move)
    await _send_score(send_packet, session, g)

    removed = sorted(group)
    pins_removed = sorted(freed_regular + freed_security)
    await send_packet(session, P.lockCrackerBoardDeltaMsg,
                      _Byte(min(len(removed), 0xFF)),
                      _Byte(min(len(pins_removed), 0xFF)),
                      Array(list(removed) + list(pins_removed)))

    # Auto-victory if every regular pin has been freed (lock open).
    if not g.lc_pins and g.state == GameState.PLAYING:
        await finish(send_packet, session, P.GR_Victory)
        return
    await _maybe_advance_stage(send_packet, session, g)


async def lockcracker_move_column(send_packet: SendPacket, session,
                                  start_column: int = 0,
                                  end_column: int = 0,
                                  y_offset: int = 0) -> None:
    """Handle ``lockCrackerMoveColumnMsg`` (Byte startCol, Byte endCol,
    SignedByte yOffset, MD5).

    Rotates the affected column range by ``y_offset`` cells (negative
    shifts up). Pins are anchored to their cell index — only the stones
    rotate beneath them. After rotation, gravity may free pins whose
    supporting stone slid away. Sends an empty-or-pins-only delta.
    """
    g = get_active(session.avatar_oid)
    if g is None or g.game_type != P.MC_LockCracker or g.state != GameState.PLAYING:
        return
    t = g.tuning
    sc = max(0, min(int(start_column), t.width - 1))
    ec = max(0, min(int(end_column), t.width - 1))
    lo, hi = (sc, ec) if sc <= ec else (ec, sc)
    shift = int(y_offset) % t.height if t.height else 0
    if shift:
        for col in range(lo, hi + 1):
            stack = [g.board[r * t.width + col] for r in range(t.height)]
            stack = stack[-shift:] + stack[:-shift]
            for r in range(t.height):
                g.board[r * t.width + col] = stack[r]
    freed_regular, freed_security = _lc_apply_gravity(
        g.board, t.width, t.height, g.lc_pins, g.lc_security_pins)
    g.score += len(freed_regular) * t.move_score
    _bump_alarm(g, t.alarm_per_move)
    await _send_score(send_packet, session, g)
    pins_removed = sorted(freed_regular + freed_security)
    await send_packet(session, P.lockCrackerBoardDeltaMsg,
                      _Byte(0),
                      _Byte(min(len(pins_removed), 0xFF)),
                      Array(list(pins_removed)))
    if not g.lc_pins and g.state == GameState.PLAYING:
        await finish(send_packet, session, P.GR_Victory)
        return
    await _maybe_advance_stage(send_packet, session, g)


async def securityhacker_place(send_packet: SendPacket, session,
                               cell_index: int = 0,
                               stone_type: int = 0) -> None:
    """Handle ``securityHackerPlaceStoneMsg`` (Byte cellIndex, Byte stoneType).

    The puzzle is Sudoku-like: each row, column, and rectangular block
    must contain 1..num_types exactly once. ``stoneType == 0`` removes
    the stone at ``cellIndex`` (drag-back). Award score on every placement
    that satisfies the constraints; toggle the radar visualisation based
    on whether the current state is consistent.
    """
    g = get_active(session.avatar_oid)
    if g is None or g.game_type != P.MC_SecurityHacker or g.state != GameState.PLAYING:
        return
    t = g.tuning
    sw, sh, gw, gh = _sh_layout(t.board_type)
    idx = int(cell_index)
    val = int(stone_type) & 0xFF
    if not (0 <= idx < sw * sh):
        return

    prev = g.board[idx]
    g.board[idx] = val
    # Update chooser counts.
    if 1 <= prev <= t.num_types:
        g.sh_chooser[prev] += 1
    if 1 <= val <= t.num_types:
        g.sh_chooser[val] = max(0, g.sh_chooser[val] - 1)

    # Validate the placement against constraints.
    if val == 0:
        valid_state = True
    else:
        # Temporarily remove this cell to check uniqueness.
        g.board[idx] = 0
        valid_state = _sh_is_valid_placement(g.board, sw, sh, gw, gh, idx, val)
        g.board[idx] = val

    if val != 0 and valid_state:
        g.score += t.move_score
    _bump_alarm(g, t.alarm_per_move)
    await _send_score(send_packet, session, g)

    # Radar feedback: green if no conflicts on the whole board, red otherwise.
    has_conflict = False
    for ii, vv in enumerate(g.board):
        if vv == 0:
            continue
        g.board[ii] = 0
        ok = _sh_is_valid_placement(g.board, sw, sh, gw, gh, ii, vv)
        g.board[ii] = vv
        if not ok:
            has_conflict = True
            break
    await send_packet(session, P.securityHackerRadarStateMsg, _B(not has_conflict))

    # Win condition: board fully filled and matches the solution.
    if all(g.board[i] != 0 for i in range(sw * sh)):
        if g.board == g.sh_solution:
            # Bonus score for completing the layer; let the stage threshold
            # handle multi-stage progression.
            g.score += t.score_per_stage
            await _send_score(send_packet, session, g)
    await _maybe_advance_stage(send_packet, session, g)


async def interfacehacker_place(send_packet: SendPacket, session,
                                place_index: int = 0,
                                num_rotations: int = 0) -> None:
    """Handle ``interfaceHackerPlaceStoneMsg`` (Byte placeIndex,
    Byte numRightRotations, MD5).

    Drops the current 1x1 piece into ``placeIndex``. Then scans for any
    connected group of 4+ same-coloured cells; deletes them and runs
    gravity. Sends ``interfaceHackerDeltaMsg(deltaList, currentFallSpeed,
    currentStartPositionX, nextWidthHeight, nextStoneData, MD5)``.
    """
    g = get_active(session.avatar_oid)
    if g is None or g.game_type != P.MC_InterfaceHacker or g.state != GameState.PLAYING:
        return
    t = g.tuning
    w, h = t.width, t.height

    # Place the current piece. ``place_index`` is the landing cell.
    place = int(place_index)
    if 0 <= place < w * h:
        # Scan downward in this column for the lowest empty cell so the
        # piece "drops" naturally; this matches Tetris-like behaviour
        # better than blindly trusting ``place``.
        col = place % w
        landing = place
        for y in range(h - 1, -1, -1):
            ci = y * w + col
            if g.board[ci] == 0:
                landing = ci
                break
        if g.board[landing] == 0:
            g.board[landing] = g.ih_current_type
            g.ih_groups[g.ih_next_group] = [landing]
            g.ih_next_group += 1

    # Resolve cascades: 4+ connected same-colour groups.
    score_delta = 0
    delete_list: list[int] = []
    split_groups: list[int] = []
    while True:
        seen = set()
        match: list[int] = []
        for i in range(w * h):
            if i in seen or g.board[i] == 0:
                continue
            grp = _ih_find_group(g.board, w, h, i)
            for c in grp:
                seen.add(c)
            if len(grp) >= 4:
                match = grp
                break
        if not match:
            break
        # Determine which logical groups break.
        for grp_id, cells in list(g.ih_groups.items()):
            if any(c in match for c in cells):
                split_groups.append(grp_id)
                # Remove deleted cells from the group.
                g.ih_groups[grp_id] = [c for c in cells if c not in match]
                if not g.ih_groups[grp_id]:
                    del g.ih_groups[grp_id]
        for c in match:
            g.board[c] = 0
        delete_list.extend(match)
        score_delta += len(match) * t.score_per_tile

    # Apply gravity once after all deletions.
    fall_list = _ih_apply_gravity(g.board, w, h)
    # Re-key surviving groups to their new positions.
    if fall_list:
        moves = dict(zip(fall_list[0::2], fall_list[1::2]))
        for grp_id, cells in g.ih_groups.items():
            g.ih_groups[grp_id] = [moves.get(c, c) for c in cells]

    # Score & event.
    g.score += t.move_score + score_delta
    _bump_alarm(g, t.alarm_per_move)
    event_type = 0
    if score_delta >= 240:
        event_type = 5
    elif score_delta >= 160:
        event_type = 4
    elif score_delta >= 120:
        event_type = 3
    elif score_delta >= 80:
        event_type = 2
    elif score_delta >= 40:
        event_type = 1
    await _send_score(send_packet, session, g)

    # Advance current/next pieces.
    g.ih_current_type = g.ih_next_type
    g.ih_next_type = random.randint(1, t.num_types)
    g.ih_start_x = random.randint(0, w - 1)

    delta_list = [
        (
            ArrayVL(sorted(set(split_groups))),
            ArrayVL(sorted(delete_list)),
            ArrayVL(fall_list),
            _Int(g.score),
            _Byte(event_type),
        ),
    ]
    await send_packet(
        session, P.interfaceHackerDeltaMsg,
        delta_list,
        _F(1.0),
        _Byte(g.ih_start_x),
        _Byte((1 << 4) | 1),
        ArrayVL(_nibble_pack([g.ih_next_type])),
        _md5_of_board(g.board),
    )
    await _maybe_advance_stage(send_packet, session, g)


async def electricity_move_chip(send_packet: SendPacket, session,
                                from_idx: int = 0, to_idx: int = 0) -> None:
    """Handle ``electricityMoveChipMsg`` (Byte fromCellIdx, Byte toCellIdx).

    Validates the move (adjacent, source is a chip, target is empty), then
    swaps the two cells and re-walks the flow path from the start cell.
    Sends ``electricityChipCurrentMsg`` for each cell on the path; if the
    path doesn't reach the End cell, sends ``electricityDeadEndMsg``;
    if the move is invalid, sends ``electricityMoveChipRejectMsg`` with
    the live board state.
    """
    g = get_active(session.avatar_oid)
    if g is None or g.game_type != P.MC_Electricity or g.state != GameState.PLAYING:
        return
    t = g.tuning
    w, h = t.width, t.height
    fi, ti = int(from_idx), int(to_idx)

    def _send_reject():
        return send_packet(session, P.electricityMoveChipRejectMsg,
                           Array(list(g.el_cells)))

    if not (0 <= fi < w * h and 0 <= ti < w * h):
        await _send_reject(); return
    fx, fy = fi % w, fi // w
    tx, ty = ti % w, ti // w
    if abs(fx - tx) + abs(fy - ty) != 1:
        await _send_reject(); return
    src_grp, src_pins, _ = _el_unpack(g.el_cells[fi])
    dst_grp, dst_pins, _ = _el_unpack(g.el_cells[ti])
    if src_grp != _EL_GROUP_CHIP:           # only chips are movable
        await _send_reject(); return
    if dst_grp != 0 or dst_pins != 0:        # destination must be empty
        await _send_reject(); return

    # Apply the move.
    g.el_cells[ti] = g.el_cells[fi]
    g.el_cells[fi] = 0
    g.score += t.move_score
    _bump_alarm(g, t.alarm_per_move)
    await _send_score(send_packet, session, g)

    await electricity_start_flow(send_packet, session)
    await _maybe_advance_stage(send_packet, session, g)


async def electricity_start_flow(send_packet: SendPacket, session) -> None:
    """Walk the current from the Start cell, sending one
    ``electricityChipCurrentMsg`` per traversed cell. If the path doesn't
    reach the End cell, finishes with ``electricityDeadEndMsg``. On a
    successful end-to-end flow, marks the played fuses as flown and
    bumps the score so stage progression triggers naturally.
    """
    g = get_active(session.avatar_oid)
    if g is None or g.game_type != P.MC_Electricity:
        return
    t = g.tuning
    w, h = t.width, t.height
    g.el_flow_pulse += 1
    flow_ms = max(100, min(int(t.flow_duration), 0x7FFF))

    steps, reached_end = _el_walk_path(g.el_cells, w, h, g.el_start_idx)
    for cell_idx, start_pin, end_pin in steps:
        pins = (start_pin & 0x0F) | ((end_pin & 0x0F) << 4)
        await send_packet(session, P.electricityChipCurrentMsg,
                          _Byte(cell_idx & 0xFF),
                          _Byte(pins & 0xFF),
                          _Short(flow_ms))
    if reached_end:
        # Mark non-start/non-end cells as flown.
        for cell_idx, _, _ in steps:
            grp, pins, _ = _el_unpack(g.el_cells[cell_idx])
            g.el_cells[cell_idx] = _el_pack(grp, pins, flown=1)
        g.score += t.score_per_stage
        await _send_score(send_packet, session, g)
        await _maybe_advance_stage(send_packet, session, g)
    else:
        await send_packet(session, P.electricityDeadEndMsg)


# ---------------------------------------------------------------------------
# Tool-effect dispatch
# ---------------------------------------------------------------------------

# Each entry: (msgID, lambda(serial) -> field tuple) producing a "neutral
# success" payload. Generic tools (TimeBonus / ScoreEnhancer / AlarmLevel /
# LifeSaver) additionally update server-side state via _GENERIC_APPLY.

def _effects_for(g: ActiveGame):
    """Return ``[(msgID, build(serial)), ...]`` for the active game.

    Each ``build(serial)`` is a zero-arg callable returning the field
    tuple to send. Builders may mutate ``g`` (LockCracker effects in
    particular need to update the board, free a pin, or recolour a
    cell so the post-effect MD5 matches the client's recomputed hash).
    """
    t = g.tuning
    game_type = g.game_type

    if game_type == P.MC_CodeCracker:
        w, h = t.width, t.height
        def _scrambler(s):
            # Reshuffle the board (avoiding starting matches) and report
            # the new flat layout to the client.
            new_board = _cc_make_board(w, h, t.num_types)
            for i in range(len(g.board)):
                g.board[i] = new_board[i]
            return (s, Array(list(g.board)))
        return [
            (P.codeCrackerHintEffectAckMsg,         lambda s: (s, Array([]))),
            (P.codeCrackerScramblerEffectAckMsg,    _scrambler),
            (P.codeCrackerShortCircuitEffectAckMsg, lambda s: (s, Array([]))),
            (P.codeCrackerUnblockerEffectAckMsg,    lambda s: (s, Array([]))),
            (P.codeCrackerSwapperEffectAckMsg,      lambda s: (s, _Byte(0), _Byte(1))),
        ]

    if game_type == P.MC_LockCracker:
        w, h = t.width, t.height
        def _pin_saver(s):
            # Free one pin and replace its cell with a random new stone.
            if not g.lc_pins:
                return (s, _Byte(0), [], _md5_of_lockcracker(
                    g.board, g.lc_pins, g.lc_security_pins))
            pin_idx = g.lc_pins.pop(0)
            new_stone = random.randint(1, t.num_types)
            g.board[pin_idx] = new_stone
            return (s, _Byte(pin_idx),
                    [(_Byte(pin_idx), _Byte(new_stone))],
                    _md5_of_lockcracker(g.board, g.lc_pins, g.lc_security_pins))
        def _pin_up(s):
            # Move a pin up one row (toward the top).
            if not g.lc_pins:
                return (s, _Byte(0),
                        _md5_of_lockcracker(g.board, g.lc_pins, g.lc_security_pins))
            pin_idx = g.lc_pins[0]
            if pin_idx >= w:
                g.lc_pins[0] = pin_idx - w
            return (s, _Byte(pin_idx),
                    _md5_of_lockcracker(g.board, g.lc_pins, g.lc_security_pins))
        def _redye(s):
            # Recolour a random non-empty cell to a random stone type.
            non_empty = [i for i, v in enumerate(g.board) if v != 0]
            if not non_empty:
                return (s, _Byte(0), _Byte(0),
                        _md5_of_lockcracker(g.board, g.lc_pins, g.lc_security_pins))
            cell = random.choice(non_empty)
            new_type = random.randint(1, t.num_types)
            g.board[cell] = new_type
            return (s, _Byte(cell), _Byte(new_type),
                    _md5_of_lockcracker(g.board, g.lc_pins, g.lc_security_pins))
        return [
            (P.lockCrackerPinSaverEffectAckMsg, _pin_saver),
            (P.lockCrackerPinUpEffectAckMsg,    _pin_up),
            (P.lockCrackerReDyeEffectAckMsg,    _redye),
        ]

    if game_type == P.MC_SecurityHacker:
        sw, sh, gw, gh = _sh_layout(t.board_type)
        def _joker(s):
            # Auto-place a correct stone at a random empty cell.
            empties = [i for i, v in enumerate(g.board) if v == 0]
            if not empties:
                return (s, _Byte(0), _Byte(0), _Byte(0xFF))
            target = random.choice(empties)
            stone = g.sh_solution[target]
            g.board[target] = stone
            return (s, _Byte(target), _Byte(stone), _Byte(0xFF))
        def _clue(s):
            # Highlight all valid placement cells for a random unsolved type.
            stone = random.randint(1, t.num_types)
            valid = [i for i in range(sw * sh)
                     if g.board[i] == 0 and g.sh_solution[i] == stone]
            return (s, _Byte(stone), Array(valid))
        return [
            (P.securityHackerJokerEffectAckMsg, _joker),
            (P.securityHackerClueEffectAckMsg,  _clue),
            (P.securityHackerRadarEffectAckMsg, lambda s: (s,)),
        ]

    if game_type == P.MC_InterfaceHacker:
        def _affected(_s):
            # Choose up to 5 random non-empty cells.
            non_empty = [i for i, v in enumerate(g.board) if v != 0]
            random.shuffle(non_empty)
            return non_empty[:5]
        def _recolor(s):
            cells = _affected(s)
            for c in cells:
                g.board[c] = random.randint(1, t.num_types)
            return (s, Array(cells))
        def _scrambler(s):
            cells = _affected(s)
            vals = [g.board[c] for c in cells]
            random.shuffle(vals)
            for c, v in zip(cells, vals):
                g.board[c] = v
            return (s, Array(cells))
        def _deepscan(s):
            return (s, Array(_affected(s)))
        return [
            (P.interfaceHackerRecolorEffectAckMsg,   _recolor),
            (P.interfaceHackerScramblerEffectAckMsg, _scrambler),
            (P.interfaceHackerDeepScanEffectAckMsg,  _deepscan),
        ]

    if game_type == P.MC_Electricity:
        def _turner(s):
            # Rotate a random chip 90° CW.
            chips = [i for i, c in enumerate(g.el_cells)
                     if (c >> 4) & 0x07 == _EL_GROUP_CHIP]
            if not chips:
                return (s, _Byte(0), _Byte(0))
            cell = random.choice(chips)
            grp, pins, flown = _el_unpack(g.el_cells[cell])
            # Rotate pin bitmask 90° CW: T->R->B->L->T (bit 1->2->4->8->1).
            new_pins = ((pins << 1) | (pins >> 3)) & 0x0F
            g.el_cells[cell] = _el_pack(grp, new_pins, flown)
            return (s, _Byte(cell), _Byte(1))
        def _remove_fuse(s):
            # Convert one fuse cell to empty.
            fuses = [i for i, c in enumerate(g.el_cells)
                     if (c >> 4) & 0x07 == 2]   # 2 = fuse
            if fuses:
                g.el_cells[random.choice(fuses)] = 0
            return (s,)
        return [
            (P.electricityTurnerEffectAckMsg,     _turner),
            (P.electricityRemoveFuseEffectAckMsg, _remove_fuse),
            (P.electricitySlowdownEffectAckMsg,
                lambda s: (s, _Short(100), _Short(50), _Short(100), _Short(50))),
        ]
    return []


def _generic_effects():
    return [
        (P.miniGameTimeBonusEffectAckMsg,                   lambda s: (s, _Short(15))),
        (P.miniGameScoreEnhancerEffectAckMsg,               lambda s: (s, _Int(100))),
        (P.miniGameAlarmLevelManipulatorEffectAckMsg,       lambda s: (s, _Byte(1))),
        (P.miniGameMasterAlarmLevelManipulatorEffectAckMsg, lambda s: (s, _Byte(1))),
        (P.miniGameLifeSaverEffectAckMsg,                   lambda s: (s, _Byte(1), [])),
    ]


def _apply_time_bonus(g: ActiveGame) -> None:
    g.time_left_s = min(g.time_left_s + 15, g.duration_s + 60)


def _apply_score_enhancer(g: ActiveGame) -> None:
    g.score += 100


def _apply_alarm_down(g: ActiveGame) -> None:
    _bump_alarm(g, -0.25)


def _apply_alarm_clear(g: ActiveGame) -> None:
    g.alarm = 0.0


_GENERIC_APPLY: dict[int, Callable[[ActiveGame], None]] = {
    P.miniGameTimeBonusEffectAckMsg:                   _apply_time_bonus,
    P.miniGameScoreEnhancerEffectAckMsg:               _apply_score_enhancer,
    P.miniGameAlarmLevelManipulatorEffectAckMsg:       _apply_alarm_down,
    P.miniGameMasterAlarmLevelManipulatorEffectAckMsg: _apply_alarm_clear,
}


async def use_tool(send_packet: SendPacket, session, serial: int,
                   tool_byte: int) -> bool:
    """Resolve ``useToolbagItemMsg`` to the matching effect-ack message
    and apply its server-side effect.

    Returns True if a real effect ack was sent, False if the caller should
    fall back to ``rejectedMsg``/``acknowledgedMsg``.
    """
    g = get_active(session.avatar_oid)
    if g is None or g.state != GameState.PLAYING:
        return False
    pool = _effects_for(g) + _generic_effects()
    if not pool:
        return False
    msgid, build = pool[int(tool_byte) % len(pool)]
    from server.protocol import Serial as _Serial  # local import avoids cycle
    fields = build(_Serial(serial))
    await send_packet(session, msgid, *fields)
    apply = _GENERIC_APPLY.get(msgid)
    if apply is not None:
        apply(g)
        await _send_score(send_packet, session, g)
        await _send_time_left(send_packet, session, g)
        await _maybe_advance_stage(send_packet, session, g)
    return True
