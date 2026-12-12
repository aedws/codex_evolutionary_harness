"""Restore the last successful move, or search without changing the stack."""
from collections import deque

EDITION = 2
EMPTY_NOTICE = "연료가 떨어졌습니다. Z로 한 수 되돌리거나 R로 재시작하세요."


class Rescue:
    def __init__(self):
        self.history = []

    def remember(self, game):
        self.history.append((game.pos, game.buoys, game.fuel))

    def apply(self, game, key):
        if game.phase == "safe":
            return "입항을 마친 항로입니다."
        if key == "Z":
            if not self.history:
                return "되돌릴 이동이 없습니다."
            game.pos, game.buoys, game.fuel = self.history.pop()
            game.phase = "sail"
            return "배 위치와 부표, 연료를 직전 이동 전으로 복원했습니다."
        if game.phase == "empty":
            return EMPTY_NOTICE
        queue = deque([(game.pos, game.buoys, "")])
        seen = {(game.pos, game.buoys)}
        while queue:
            pos, buoys, path = queue.popleft()
            if len(path) >= game.fuel:
                continue
            for direction in "WASD":
                nxt, left = game.slide(pos, buoys, direction)
                route = path + direction
                if not left and nxt == game.dock:
                    return f"추천 {route[0]} · 입항까지 최소 {len(route)}회 이동"
                if (nxt, left) not in seen:
                    seen.add((nxt, left))
                    queue.append((nxt, left, route))
        return "연료가 부족합니다. Z로 되돌리거나 R로 재시작하세요."
