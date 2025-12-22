import heapq

# Coordinate is represented as a tuple (row, col)


def _neighbors(r, c, rows, cols):
    nbrs = []
    if r > 0:
        nbrs.append((r - 1, c))
    if r + 1 < rows:
        nbrs.append((r + 1, c))
    if c > 0:
        nbrs.append((r, c - 1))
    if c + 1 < cols:
        nbrs.append((r, c + 1))
    return nbrs


def _reconstruct_path(came_from, current):
    path = [current]
    while current in came_from:
        current = came_from[current]
        path.append(current)
    path.reverse()
    return path


def _manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def SolveGrid(grid, start=None):
    """
    Solve the maze grid using A* and return a list of (row, col) coordinates from start to goal.

    Grid values:
      0 = path (walkable)
      1 = wall (blocked)
      2 = goal (walkable target)

    Args:
        grid: 2D list of ints
        start: optional starting coordinate; if None, defaults to (0, 0) if walkable,
               otherwise the first walkable (0) cell found in row-major order.

    Returns:
        List of (row, col) from start to goal inclusive. Empty list if no solution or no goal present.
    """
    if not grid or not grid[0]:
        return []

    rows, cols = len(grid), len(grid[0])

    # Collect all goal cells
    goals = [(r, c) for r in range(rows) for c in range(cols) if grid[r][c] == 2]
    if not goals:
        return []

    # Determine start
    if start is None:
        if grid[0][0] != 1:  # not a wall
            start = (0, 0)
        else:
            found = None
            for r in range(rows):
                for c in range(cols):
                    if grid[r][c] in (0, 2):  # walkable
                        found = (r, c)
                        break
                if found:
                    break
            if found is None:
                return []
            start = found

    if not (0 <= start[0] < rows and 0 <= start[1] < cols):
        return []
    if grid[start[0]][start[1]] == 1:
        return []

    # Heuristic: min Manhattan distance to any goal
    def h(pos):
        return min(_manhattan(pos, g) for g in goals)

    open_heap = []  # (f, node)
    heapq.heappush(open_heap, (h(start), start))

    came_from = {}
    g_score = {start: 0}

    in_open = {start}

    while open_heap:
        _, current = heapq.heappop(open_heap)
        if current in in_open:
            in_open.remove(current)

        # If current is a goal, reconstruct path
        if grid[current[0]][current[1]] == 2:
            return _reconstruct_path(came_from, current)

        for nr, nc in _neighbors(current[0], current[1], rows, cols):
            if grid[nr][nc] == 1:
                continue  # wall
            tentative_g = g_score[current] + 1
            if tentative_g < g_score.get((nr, nc), 1_000_000_000):
                came_from[(nr, nc)] = current
                g_score[(nr, nc)] = tentative_g
                f = tentative_g + h((nr, nc))
                if (nr, nc) not in in_open:
                    heapq.heappush(open_heap, (f, (nr, nc)))
                    in_open.add((nr, nc))

    # No path
    return []

if __name__ == "__main__":
    import os
    import subprocess
    path = os.path.abspath(__file__)
    dir_path = os.path.dirname(os.path.dirname(path))
    
    subprocess.run(["python", os.path.join(dir_path, "main.py")])