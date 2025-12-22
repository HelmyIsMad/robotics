import cv2
import numpy as np
import os


def _classify_cell_color(bgr: np.ndarray) -> int:
    """
    Classify a single pixel (BGR) into:
      0 -> path (white)
      1 -> wall (grey)
      2 -> goal (orange)
    Uses HSV approximation, not exact color matching.
    """
    hsv = cv2.cvtColor(bgr.reshape(1, 1, 3), cv2.COLOR_BGR2HSV).reshape(3)
    h, s, v = hsv.astype(float)

    # Orange: hue around 5..30 (OpenCV hue [0,180]), sufficiently saturated and bright
    if (5 <= h <= 30) and (s >= 60) and (v >= 80):
        return 2

    # Distinguish white vs grey primarily by value (brightness) with low saturation
    if s <= 40 and v >= 200:
        return 0  # white path

    if s <= 70 and 80 <= v < 200:
        return 1  # grey wall

    # Fallbacks: if it's very bright -> path, if mid/dark and low sat -> wall, else choose closest
    if v >= 200:
        return 0
    return 1


essential_min_cells = 9  # at least a 3x3 maze


def imageToGrid(path: str, save_debug: bool = False, debug_path: str | None = None) -> list:
    """
    Detect an N x N maze from the image and return a 2D list of ints with:
      0 = path (white), 1 = wall (grey), 2 = goal (orange)

    Approach:
    - Use contour hierarchy to find the large contour that contains many inner contours (the maze area).
    - Within that area, take its child contours corresponding to cells.
    - For each cell contour, sample color at its centroid and classify.
    - Sort cells by rows/cols using centroid positions to produce an N x N grid.
    """
    # Load image (BGR)
    img = cv2.imread(path)
    if img is None:
        raise ValueError(f"Failed to read image at path: {path}")

    # Debug image for visualization
    debug_img = img.copy()

    h_img, w_img = img.shape[:2]

    # Preprocess to highlight black grid lines and shapes
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    gray_blur = cv2.GaussianBlur(gray, (5, 5), 0)

    # Threshold inversed so dark lines become white shapes
    _, thr = cv2.threshold(gray_blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

    # Find contours with full hierarchy
    contours, hierarchy = cv2.findContours(thr, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None or len(contours) == 0:
        raise ValueError("No contours found in image; cannot detect maze")

    hierarchy = hierarchy[0]  # shape (N, 4): [next, prev, first_child, parent]

    # Helper to count descendants of a contour index
    def count_descendants(idx: int) -> int:
        count = 0
        # DFS over children
        stack = []
        child = hierarchy[idx][2]
        if child != -1:
            stack.append(child)
        while stack:
            c = stack.pop()
            count += 1
            # push siblings
            sib = hierarchy[c][0]
            while sib != -1:
                count += 1
                # push child of sibling
                if hierarchy[sib][2] != -1:
                    stack.append(hierarchy[sib][2])
                sib = hierarchy[sib][0]
            # push child of c
            if hierarchy[c][2] != -1:
                stack.append(hierarchy[c][2])
        return count

    # Select the contour with the most descendants (the maze area)
    best_idx = -1
    best_desc = -1
    best_area = 0
    for i, cnt in enumerate(contours):
        area = cv2.contourArea(cnt)
        if area < 0.01 * (w_img * h_img):
            # Ignore small regions compared to image
            continue
        desc = count_descendants(i)
        # Prefer more descendants; tie-break by larger area
        if desc > best_desc or (desc == best_desc and area > best_area):
            best_desc = desc
            best_area = area
            best_idx = i

    if best_idx == -1 or best_desc < essential_min_cells:
        # As a fallback, choose the largest contour; but still try to proceed
        best_idx = max(range(len(contours)), key=lambda i: cv2.contourArea(contours[i]))

    maze_cnt = contours[best_idx]

    # Extract ROI of the maze by bounding rectangle. Perspective rectification could be added if needed.
    x, y, w, h = cv2.boundingRect(maze_cnt)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(w_img, x + w), min(h_img, y + h)
    roi_img = img[y0:y1, x0:x1]
    roi_thr = thr[y0:y1, x0:x1]

    # Find contours again within the ROI to isolate cell contours and use local hierarchy
    roi_contours, roi_hierarchy = cv2.findContours(roi_thr, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if roi_hierarchy is None or len(roi_contours) == 0:
        raise ValueError("Could not find contours inside maze region")
    roi_hierarchy = roi_hierarchy[0]

    # Identify which ROI contour corresponds to the maze area within the ROI (closest to bounds / many children)
    roi_best_idx = -1
    roi_best_desc = -1
    roi_best_area = 0

    def roi_count_descendants(idx: int) -> int:
        count = 0
        stack = []
        child = roi_hierarchy[idx][2]
        if child != -1:
            stack.append(child)
        while stack:
            c = stack.pop()
            count += 1
            sib = roi_hierarchy[c][0]
            while sib != -1:
                count += 1
                if roi_hierarchy[sib][2] != -1:
                    stack.append(roi_hierarchy[sib][2])
                sib = roi_hierarchy[sib][0]
            if roi_hierarchy[c][2] != -1:
                stack.append(roi_hierarchy[c][2])
        return count

    for i, cnt in enumerate(roi_contours):
        area = cv2.contourArea(cnt)
        if area < 0.2 * (roi_img.shape[0] * roi_img.shape[1]):
            # The maze area within ROI should be fairly large
            continue
        d = roi_count_descendants(i)
        if d > roi_best_desc or (d == roi_best_desc and area > roi_best_area):
            roi_best_desc = d
            roi_best_area = area
            roi_best_idx = i

    if roi_best_idx == -1:
        # Fallback to the largest in ROI
        roi_best_idx = max(range(len(roi_contours)), key=lambda i: cv2.contourArea(roi_contours[i]))

    # Collect immediate child contours of the maze area as candidate cells
    cell_indices = []
    child = roi_hierarchy[roi_best_idx][2]
    while child != -1:
        # Filter by reasonable size (exclude tiny noise and the big area itself)
        area = cv2.contourArea(roi_contours[child])
        if area > 50:  # arbitrary minimum area to skip speckles
            cell_indices.append(child)
        child = roi_hierarchy[child][0]  # next sibling

    if len(cell_indices) < essential_min_cells:
        # As another fallback, consider all contours that are inside the maze bbox and not too small
        cell_indices = [
            i for i, c in enumerate(roi_contours)
            if i != roi_best_idx and cv2.contourArea(c) > 50
        ]

    # Extract centroid and classification for each cell candidate
    cells = []  # list of tuples: (cx, cy, value)
    for idx in cell_indices:
        cnt = roi_contours[idx]
        M = cv2.moments(cnt)
        if M["m00"] == 0:
            continue
        cx = int(M["m10"] / M["m00"])
        cy = int(M["m01"] / M["m00"])

        # Sample slightly inset from centroid to avoid touching borders if centroid lies on border
        # We'll take median of a small patch around the centroid
        patch_radius = 2
        px0 = np.clip(cx - patch_radius, 0, roi_img.shape[1] - 1)
        py0 = np.clip(cy - patch_radius, 0, roi_img.shape[0] - 1)
        px1 = np.clip(cx + patch_radius, 0, roi_img.shape[1] - 1)
        py1 = np.clip(cy + patch_radius, 0, roi_img.shape[0] - 1)
        patch = roi_img[py0:py1 + 1, px0:px1 + 1]
        if patch.size == 0:
            continue
        # Median BGR color in the patch
        bgr_med = np.median(patch.reshape(-1, 3), axis=0).astype(np.uint8)
        value = _classify_cell_color(bgr_med)
        cells.append((cx, cy, value))

        # Draw a green dot at the corresponding location in the full debug image
        full_cx = x0 + cx
        full_cy = y0 + cy
        cv2.circle(debug_img, (int(full_cx), int(full_cy)), 3, (0, 255, 0), -1)

    if len(cells) == 0:
        raise ValueError("No cells detected in maze region")

    # Determine grid size N from detected cell centroid groupings (rows/cols)
    cells_by_y = sorted(cells, key=lambda t: t[1])
    ys = [c[1] for c in cells_by_y]
    if len(ys) >= 2:
        y_diffs = [abs(ys[i + 1] - ys[i]) for i in range(len(ys) - 1)]
        mean_dy = float(np.median(y_diffs)) if y_diffs else 1.0
    else:
        mean_dy = max(1.0, roi_img.shape[0] / 16.0)

    row_groups = []
    current_row = []
    for c in cells_by_y:
        if not current_row:
            current_row.append(c)
        else:
            if abs(c[1] - current_row[-1][1]) <= max(4.0, mean_dy * 0.5):
                current_row.append(c)
            else:
                row_groups.append(current_row)
                current_row = [c]
    if current_row:
        row_groups.append(current_row)

    # Column grouping
    cells_by_x = sorted(cells, key=lambda t: t[0])
    xs = [c[0] for c in cells_by_x]
    if len(xs) >= 2:
        x_diffs = [abs(xs[i + 1] - xs[i]) for i in range(len(xs) - 1)]
        mean_dx = float(np.median(x_diffs)) if x_diffs else 1.0
    else:
        mean_dx = max(1.0, roi_img.shape[1] / 16.0)

    col_groups = []
    current_col = []
    for c in cells_by_x:
        if not current_col:
            current_col.append(c)
        else:
            if abs(c[0] - current_col[-1][0]) <= max(4.0, mean_dx * 0.5):
                current_col.append(c)
            else:
                col_groups.append(current_col)
                current_col = [c]
    if current_col:
        col_groups.append(current_col)

    # Estimate N using both counts: prefer max to avoid underestimation
    row_lengths = [len(r) for r in row_groups]
    col_lengths = [len(cg) for cg in col_groups]
    est_rows = len(row_groups)
    est_cols = len(col_groups)
    est_row_len = int(round(np.median(row_lengths))) if row_lengths else est_cols
    est_col_len = int(round(np.median(col_lengths))) if col_lengths else est_rows

    N = max(est_rows, est_cols, est_row_len, est_col_len)
    N = max(N, 3)

    # Build lattice centers for rows (y) and cols (x)
    row_centers_detected = sorted([float(np.median([p[1] for p in row])) for row in row_groups if row])
    if len(row_centers_detected) >= 2:
        y_min, y_max = row_centers_detected[0], row_centers_detected[-1]
    else:
        y_min, y_max = 0.0, float(roi_img.shape[0] - 1)
    if len(row_centers_detected) >= N:
        idxs = np.linspace(0, len(row_centers_detected) - 1, N)
        y_centers = [row_centers_detected[int(round(i))] for i in idxs]
    else:
        y_centers = list(np.linspace(y_min, y_max, N))

    col_centers_detected = sorted([float(np.median([p[0] for p in col])) for col in col_groups if col])
    if len(col_centers_detected) >= 2:
        x_min, x_max = col_centers_detected[0], col_centers_detected[-1]
    else:
        x_min, x_max = 0.0, float(roi_img.shape[1] - 1)
    if len(col_centers_detected) >= N:
        idxs = np.linspace(0, len(col_centers_detected) - 1, N)
        x_centers = [col_centers_detected[int(round(i))] for i in idxs]
    else:
        x_centers = list(np.linspace(x_min, x_max, N))

    # Build the NxN grid by sampling at lattice centers
    grid = [[1 for _ in range(N)] for _ in range(N)]
    patch_radius = 2
    for r, cy in enumerate(y_centers):
        for c, cx in enumerate(x_centers):
            cx_i = int(round(cx))
            cy_i = int(round(cy))
            px0 = int(np.clip(cx_i - patch_radius, 0, roi_img.shape[1] - 1))
            py0 = int(np.clip(cy_i - patch_radius, 0, roi_img.shape[0] - 1))
            px1 = int(np.clip(cx_i + patch_radius, 0, roi_img.shape[1] - 1))
            py1 = int(np.clip(cy_i + patch_radius, 0, roi_img.shape[0] - 1))
            patch = roi_img[py0:py1 + 1, px0:px1 + 1]
            if patch.size == 0:
                val = 1
            else:
                bgr_med = np.median(patch.reshape(-1, 3), axis=0).astype(np.uint8)
                val = _classify_cell_color(bgr_med)
            grid[r][c] = int(val)

            # Draw a dot at each lattice center
            full_cx = x0 + cx_i
            full_cy = y0 + cy_i
            cv2.circle(debug_img, (int(full_cx), int(full_cy)), 3, (0, 255, 0), -1)

    # Also draw a dot at the center of every grid cell (not just detected contours)
    try:
        # Estimate y centers from row groups
        row_y_centers = []
        for row in row_groups:
            if row:
                row_y_centers.append(float(np.median([p[1] for p in row])))
        row_y_centers = sorted(row_y_centers)
        if len(row_y_centers) >= 2:
            y_min, y_max = row_y_centers[0], row_y_centers[-1]
        else:
            y_min, y_max = 0.0, float(roi_img.shape[0] - 1)
        if len(row_y_centers) == N:
            y_centers = row_y_centers
        elif len(row_y_centers) > N and N > 1:
            idxs = np.linspace(0, len(row_y_centers) - 1, N)
            y_centers = [row_y_centers[int(round(i))] for i in idxs]
        else:
            # interpolate
            y_centers = list(np.linspace(y_min, y_max, N))

        # Estimate x centers from the row with max length
        if row_groups:
            row_with_max = max(row_groups, key=lambda r: len(r))
            xs = sorted([float(p[0]) for p in row_with_max]) if row_with_max else []
        else:
            xs = []
        if len(xs) >= 2:
            x_min, x_max = xs[0], xs[-1]
        else:
            x_min, x_max = 0.0, float(roi_img.shape[1] - 1)
        if len(xs) == N:
            x_centers = xs
        elif len(xs) > N and N > 1:
            idxs = np.linspace(0, len(xs) - 1, N)
            x_centers = [xs[int(round(i))] for i in idxs]
        else:
            x_centers = list(np.linspace(x_min, x_max, N))

        for cy in y_centers:
            for cx in x_centers:
                full_cx = x0 + int(round(cx))
                full_cy = y0 + int(round(cy))
                cv2.circle(debug_img, (full_cx, full_cy), 3, (0, 255, 0), -1)
    except Exception:
        pass

    # Save debug image if requested
    if save_debug:
        if debug_path is None:
            base, ext = os.path.splitext(path)
            debug_path = f"{base}_cells{ext if ext.lower() in ['.png', '.jpg', '.jpeg'] else '.png'}"
        cv2.imwrite(debug_path, debug_img)

    return grid

if __name__ == "__main__":
    import os
    import subprocess
    path = os.path.abspath(__file__)
    dir_path = os.path.dirname(os.path.dirname(path))
    
    subprocess.run(["python", os.path.join(dir_path, "main.py")])